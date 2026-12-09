# mypy: ignore-errors
"""Fontes ao vivo de T1/T2/T3: o que o provedor lê do banco (1 s + derivativos, gravados no
formato do REST) produz o MESMO vetor da pesquisa, sem olhar para depois da decisão."""

import asyncio
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from sinais.analise.quadro import para_quadro
from sinais.core.dominio import Expiracao
from sinais.core.tempo import RelogioFixo
from sinais.corretoras.regras import EXNOVA
from sinais.dados.futuros import (
    de_funding_rest,
    de_linha_klines,
    juntar_metricas,
)
from sinais.dados.modelos import Candle, IntervaloColeta
from sinais.features.fs3 import FontesDerivativos
from sinais.persistencia.memoria import RepositorioCandlesMemoria
from sinais.persistencia.repositorio_futuros import RepositorioFuturosMemoria
from sinais.vantagem.fontes_vivas import ProvedorFontesBanco
from sinais.vantagem.janelas import MINUTO_MS, linhas_janela
from sinais.vantagem.vivo import vetor_vivo

from ..features.sinteticos_1s import passeio_1s
from .sinteticos import T0, M, fontes, spot_1m
from .test_vivo import _vetor_pesquisa

REGRA = EXNOVA.regras[Expiracao.M15]
N = 19_000  # > JANELA_AO_VIVO_1M (18 000): o aquecimento do fs-1 faz diferença
MIN_1S = 200  # só os últimos 200 min têm 1 s (a microestrutura usa 120)


def _r(x) -> str:
    return repr(float(x))


S = "ETHUSDT"


def _linha_rest(t: int, r) -> list:
    """Linha de kline como o REST devolve (tudo texto, exceto abertura e negócios)."""
    return [t, _r(r.o), _r(r.h), _r(r.l), _r(r.c), _r(r.v), t + M - 1, "0", int(r.n),
            _r(r.vb), "0", "0"]  # fmt: skip


def _gravar_como_rest(fon: FontesDerivativos) -> RepositorioFuturosMemoria:
    repo = RepositorioFuturosMemoria()

    async def go() -> None:
        for tipo, quadro in (("klines", fon.futuros), ("premio", fon.premio)):
            await repo.inserir(
                tipo, [de_linha_klines(S, _linha_rest(int(t), r)) for t, r in quadro.iterrows()]
            )
        await repo.inserir(
            "funding",
            [
                de_funding_rest(
                    {"symbol": S, "fundingTime": int(t), "fundingRate": _r(r.taxa)}, r.intervalo_h
                )
                for t, r in fon.funding.iterrows()
            ],
        )
        m = fon.metrics

        def serie(coluna: str, campo: str) -> list[dict]:
            return [{campo: _r(v), "timestamp": int(t)} for t, v in m[coluna].items()]

        oi = [
            {"sumOpenInterest": _r(r.oi), "sumOpenInterestValue": _r(r.oi_valor),
             "timestamp": int(t)} for t, r in m.iterrows()
        ]  # fmt: skip
        await repo.inserir(
            "metricas",
            juntar_metricas(
                S, oi, serie("ls_top_pos", "longShortRatio"), serie("ls_contas", "longShortRatio"),
                serie("taker_ls", "buySellRatio"), observado_em=0,
            ),
        )  # fmt: skip

    asyncio.run(go())
    return repo


def _velas_1m(spot: pd.DataFrame) -> list[Candle]:
    return [
        Candle(S, M, int(t), *(Decimal(_r(x)) for x in (r.o, r.h, r.l, r.c, r.v, r.v)),
               1, Decimal(_r(r.vb)), "teste")
        for t, r in spot.iterrows()
    ]  # fmt: skip


def _velas_motor(spot: pd.DataFrame, pos: int) -> list[Candle]:
    """O que o motor de sinais passa: só as últimas 1440 velas (JANELA_MIN)."""
    return _velas_1m(spot.iloc[max(0, pos - 1439) : pos + 1])


def _candles_1s(s1: pd.DataFrame, spot: pd.DataFrame) -> RepositorioCandlesMemoria:
    repo = RepositorioCandlesMemoria()
    asyncio.run(repo.inserir(_velas_1m(spot)))
    velas = [
        Candle(S, 1000, int(t), *(Decimal(_r(x)) for x in (r.o, r.h, r.l, r.c, r.v, r.v)),
               int(r.n), Decimal(_r(r.vb)), "teste")
        for t, r in s1.iterrows()
    ]  # fmt: skip
    asyncio.run(repo.inserir(velas))
    return repo


@pytest.fixture(scope="module")
def cenario():
    spot = spot_1m(N)
    s1 = passeio_1s(MIN_1S, t0=T0 + (N - MIN_1S) * M)
    fon = fontes(spot)
    fon = FontesDerivativos(fon.futuros, fon.premio, fon.funding, fon.metrics, None)
    decisoes = spot.index.to_numpy("int64") + MINUTO_MS
    validas = linhas_janela(decisoes, REGRA)["pos"].to_numpy()
    pos = int(validas[validas > N - 150][3])
    esperado, nomes2, nomes3 = _vetor_pesquisa(spot, s1, fon, pos)
    return (
        spot,
        s1,
        fon,
        pos,
        esperado,
        nomes2,
        nomes3,
        _candles_1s(s1, spot),
        _gravar_como_rest(fon),
    )


def _provedor(c, repo_fut=None, rel_ms=None, espera=20.0, dormir=None):
    spot, s1, fon, pos, *_, cand, fut = c
    rel = RelogioFixo(rel_ms or int(spot.index[pos]) + 2 * M)
    return ProvedorFontesBanco(
        cand, repo_fut or fut, rel, espera, dormir or (lambda s: asyncio.sleep(0))
    )


def test_vetor_com_a_janela_do_motor_igual_ao_da_pesquisa(cenario) -> None:
    """O motor só passa 1440 velas; o provedor completa o aquecimento de 18 000 min do fs-1 e o
    vetor ao vivo fica IGUAL ao da pesquisa (``montar_snapshot_em_blocos`` na série inteira)."""
    spot, s1, fon, pos, esperado, nomes2, nomes3, *_ = cenario
    velas = _velas_motor(spot, pos)
    assert len(velas) == 1440
    prov = _provedor(cenario)
    asyncio.run(prov.preparar(S, velas))
    dados = prov.obter(S, velas)
    assert dados is not None and len(dados[2]) == 18_000
    vivo = vetor_vivo(dados[2], dados[0], dados[1], REGRA, nomes2, nomes3)
    assert vivo is not None
    np.testing.assert_allclose(vivo, esperado, rtol=1e-5, atol=1e-6, equal_nan=True)
    # prova de sensibilidade: com só as 1440 velas (o skew que existia) o vetor DIFERE
    curto = vetor_vivo(para_quadro(velas), dados[0], dados[1], REGRA, nomes2, nomes3)
    assert curto is None or not np.allclose(curto, esperado, rtol=1e-5, atol=1e-6, equal_nan=True)


def test_estrategia_inteira_usa_o_vetor_da_pesquisa(cenario) -> None:
    from sinais.vantagem.vivo import ConfigT, EstrategiaVantagem

    spot, s1, fon, pos, esperado, nomes2, nomes3, *_ = cenario
    visto = []

    class Modelo:
        def predict_proba(self, x):
            visto.append(x[0].copy())
            return np.array([[0.8, 0.2]])

    class Reg:
        def carregar(self, ativo, exp, versao):
            return {"modelo": Modelo(), "nomes_fs2": nomes2, "nomes_fs3": nomes3,
                    "limiares": {"5%": 0.1}, "meta": {}}  # fmt: skip

    velas = _velas_motor(spot, pos)
    prov = _provedor(cenario)
    asyncio.run(prov.preparar(S, velas))
    est = EstrategiaVantagem(Reg(), prov, [ConfigT("T1", Expiracao.M15, "5%")])
    assert len(est.avaliar(S, velas)) == 1
    np.testing.assert_allclose(visto[0], esperado, rtol=1e-5, atol=1e-6, equal_nan=True)


def test_janela_de_1m_incompleta_nao_emite(cenario) -> None:
    spot, s1, fon, pos, *_, cand, fut = cenario
    decisao = int(spot.index[pos]) + M
    curta = RepositorioCandlesMemoria()
    asyncio.run(curta.inserir(asyncio.run(cand.listar(S, IntervaloColeta.S1, 0, decisao))))
    asyncio.run(curta.inserir(_velas_1m(spot.iloc[pos - 1439 : pos + 1])))  # só 1440 min no banco
    prov = ProvedorFontesBanco(curta, fut, RelogioFixo(decisao), 0.0, lambda s: asyncio.sleep(0))
    asyncio.run(prov.preparar(S, _velas_motor(spot, pos)))
    assert prov.obter(S, _velas_motor(spot, pos)) is None


def test_ultimo_1s_tem_de_ser_o_segundo_final_do_minuto(cenario) -> None:
    spot, s1, fon, pos, *_, cand, fut = cenario
    decisao = int(spot.index[pos]) + M
    sem_final = RepositorioCandlesMemoria()
    asyncio.run(sem_final.inserir(_velas_1m(spot)))
    seg = asyncio.run(cand.listar(S, IntervaloColeta.S1, 0, decisao - 1000))  # falta o :59
    asyncio.run(sem_final.inserir(seg))
    prov = ProvedorFontesBanco(
        sem_final, fut, RelogioFixo(decisao), 0.0, lambda s: asyncio.sleep(0)
    )
    asyncio.run(prov.preparar(S, _velas_motor(spot, pos)))
    assert prov.obter(S, _velas_motor(spot, pos)) is None


def test_nada_depois_da_decisao_entra(cenario) -> None:
    """Linhas de futuros e segundos com tempo ≥ decisão (já gravados no banco) são ignorados."""
    spot, s1, fon, pos, esperado, nomes2, nomes3, cand, fut = cenario
    decisao = int(spot.index[pos]) + M
    prov = _provedor(cenario)
    velas = _velas_motor(spot, pos)
    asyncio.run(prov.preparar(S, velas))
    df_1s, f, _ = prov.obter(S, velas)
    assert df_1s.index.max() < decisao
    for q in (f.futuros, f.premio):
        assert q.index.max() == decisao - M
    assert f.funding.index.max() <= decisao
    # a pesquisa vê as mesmas linhas até a decisão e nenhuma depois
    assert fut is not None and asyncio.run(fut.ultimo_instante("klines", S)) > decisao


def test_espera_a_vela_de_futuros_do_minuto_e_desiste_sem_ela(cenario) -> None:
    spot, s1, fon, pos, esperado, nomes2, nomes3, cand, fut = cenario
    ultima = int(spot.index[pos])
    parcial = RepositorioFuturosMemoria()
    for tipo in ("klines", "premio", "funding", "metricas"):
        itens = asyncio.run(fut.listar(tipo, S, 0, 10**15))
        corte = ultima if tipo in ("klines", "premio") else 10**15  # sem a vela do minuto
        asyncio.run(parcial.inserir(tipo, [i for i in itens if getattr(i, _campo(tipo)) < corte]))
    velas = _velas_motor(spot, pos)

    prov = _provedor(cenario, parcial, espera=3.0)
    asyncio.run(prov.preparar(S, velas))
    assert prov.obter(S, velas) is None  # nunca preenche: sem a fonte, sem sinal

    esperas: list[float] = []

    async def dormir(s: float) -> None:
        esperas.append(s)
        if len(esperas) == 2:  # a vela chega 2 s depois
            for tipo in ("klines", "premio"):
                v = [i for i in await fut.listar(tipo, S, ultima, ultima + 1)]
                await parcial.inserir(tipo, v)

    prov = _provedor(cenario, parcial, dormir=dormir)
    asyncio.run(prov.preparar(S, velas))
    assert prov.obter(S, velas) is not None and len(esperas) == 2


def _campo(tipo: str) -> str:
    return {"klines": "abertura", "premio": "abertura", "funding": "calc_time",
            "metricas": "carimbo"}[tipo]  # fmt: skip


def test_decisao_diferente_ou_sem_1s_recente_ou_sem_velas(cenario) -> None:
    spot, s1, fon, pos, *_, cand, fut = cenario
    prov = _provedor(cenario)
    asyncio.run(prov.preparar(S, _velas_motor(spot, pos)))
    assert prov.obter(S, _velas_motor(spot, pos - 1)) is None  # preparado para outra decisão
    assert prov.obter(S, []) is None
    asyncio.run(prov.preparar(S, []))  # não faz nada
    # 1 s parado: o banco só tem segundos até 10 min antes da decisão
    velho = RepositorioCandlesMemoria()
    decisao = int(spot.index[pos]) + M
    asyncio.run(velho.inserir(asyncio.run(cand.listar(S, IntervaloColeta.S1, 0, decisao - 10 * M))))
    prov = ProvedorFontesBanco(velho, fut, RelogioFixo(decisao), 0.0, lambda s: asyncio.sleep(0))
    asyncio.run(prov.preparar(S, _velas_motor(spot, pos)))
    assert prov.obter(S, _velas_motor(spot, pos)) is None
    vazio = ProvedorFontesBanco(
        RepositorioCandlesMemoria(), fut, RelogioFixo(decisao), 0.0, lambda s: asyncio.sleep(0)
    )
    asyncio.run(vazio.preparar(S, _velas_motor(spot, pos)))
    assert vazio.obter(S, _velas_motor(spot, pos)) is None
