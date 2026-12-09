# mypy: ignore-errors
# Dublês e internos da pesquisa sem tipagem útil; o que importa é o teste de paridade.
"""T1/T2/T3 ao vivo: paridade do vetor de features com a pesquisa e comportamento em sombra."""

import numpy as np
import pandas as pd

from sinais.core.dominio import Direcao, Expiracao
from sinais.corretoras.regras import EXNOVA
from sinais.dados.modelos import Candle
from sinais.features.fs2 import combinar_fs2
from sinais.features.fs3 import montar_fs3
from sinais.features.microestrutura import AgregadorMicro, features_microestrutura
from sinais.modelos.blocos import montar_snapshot_em_blocos
from sinais.modelos.treino import colunas_modelo
from sinais.vantagem.avaliacao import DadosAtivo, _x, preparar_linhas
from sinais.vantagem.janelas import MINUTO_MS, linhas_janela
from sinais.vantagem.vivo import (
    CONFIGURACOES,
    ConfigT,
    EstrategiaVantagem,
    nome_estrategia,
    rotulo_exibicao,
    vetor_vivo,
)

from ..features.sinteticos_1s import passeio_1s
from .sinteticos import T0, M, fontes, spot_1m

REGRA = EXNOVA.regras[Expiracao.M15]
N = 2600


def _janela_gravada():
    spot = spot_1m(N)
    s1 = passeio_1s(N, t0=T0)
    return spot, s1, fontes(spot)


def _vetor_pesquisa(spot, s1, fon, pos):
    """Caminho da pesquisa (executar._ativo + avaliacao._x): série inteira, em blocos."""
    ag = AgregadorMicro()
    ag.adicionar(s1)
    snap = combinar_fs2(montar_snapshot_em_blocos(spot), features_microestrutura(ag.resultado()))
    nomes2 = colunas_modelo(snap)
    fs3 = montar_fs3(spot, fon)
    from sinais.analise.indicadores import atr

    dados = DadosAtivo(
        "ETHUSDT", spot, snap[nomes2].to_numpy("float32"), fs3.to_numpy("float32"),
        np.zeros((len(spot), 1), "float32"), np.zeros((len(spot), 1), "float32"),
        pd.DataFrame(index=spot.index), np.zeros((len(spot), 1), "int8"), ["r"],
        None, atr(spot).to_numpy("float64"), np.zeros(len(spot)),
    )  # fmt: skip
    # as linhas da pesquisa sem rótulo (rotular precisa do 1 s): só ``pos`` e a janela
    decisoes = spot.index.to_numpy("int64") + MINUTO_MS
    lj = linhas_janela(decisoes, REGRA)
    linhas = _linhas_sem_rotulo(dados, lj)
    i = int(np.flatnonzero(lj["pos"].to_numpy() == pos)[0])
    return _x(dados, linhas, np.array([i]), True)[0], nomes2, list(fs3.columns)


def _linhas_sem_rotulo(dados, lj):
    from sinais.vantagem import avaliacao as av

    original = av.rotular
    av.rotular = lambda q, precos: q.assign(alvo=np.nan)
    try:
        return preparar_linhas(dados, REGRA)
    finally:
        av.rotular = original


def test_paridade_vetor_ao_vivo_igual_ao_da_pesquisa() -> None:
    spot, s1, fon = _janela_gravada()
    decisoes = spot.index.to_numpy("int64") + MINUTO_MS
    validas = linhas_janela(decisoes, REGRA)["pos"].to_numpy()
    pos = int(validas[validas > 2200][3])
    esperado, nomes2, nomes3 = _vetor_pesquisa(spot, s1, fon, pos)
    # ao vivo: só o que existia na decisão (candles e segundos fechados até ela)
    corte = spot.index[pos] + MINUTO_MS
    vivo = vetor_vivo(spot.iloc[: pos + 1], s1[s1.index < corte], fon, REGRA, nomes2, nomes3)
    assert vivo is not None and vivo.shape == esperado.shape
    np.testing.assert_allclose(vivo, esperado, rtol=1e-5, atol=1e-6, equal_nan=True)


def test_fora_da_janela_de_entrada_nao_ha_vetor() -> None:
    spot, s1, fon = _janela_gravada()
    decisoes = spot.index.to_numpy("int64") + MINUTO_MS
    validas = set(linhas_janela(decisoes, REGRA)["pos"].to_numpy().tolist())
    pos = next(p for p in range(2300, 2400) if p not in validas)
    corte = spot.index[pos] + MINUTO_MS
    assert vetor_vivo(spot.iloc[: pos + 1], s1[s1.index < corte], fon, REGRA, [], []) is None


class _Modelo:
    def __init__(self, p: float) -> None:
        self.p = p

    def predict_proba(self, x: np.ndarray) -> np.ndarray:
        return np.array([[1 - self.p, self.p]])


class _Registro:
    def __init__(self, art: dict | None) -> None:
        self.art = art

    def carregar(self, ativo: str, exp: str, versao: str) -> dict:
        if self.art is None:
            raise FileNotFoundError
        return self.art


class _Fontes:
    def __init__(self, s1, fon) -> None:
        self.s1, self.fon = s1, fon

    def obter(self, simbolo, velas):
        return self.s1, self.fon


def _velas(spot: pd.DataFrame, ate: int) -> list[Candle]:
    from decimal import Decimal

    return [
        Candle("ETHUSDT", 60_000, int(t), Decimal(str(r.o)), Decimal(str(r.h)), Decimal(str(r.l)),
               Decimal(str(r.c)), Decimal(str(r.v)), Decimal(str(r.vb)), 1, Decimal("0"), "teste")
        for t, r in spot.iloc[: ate + 1].iterrows()
    ]  # fmt: skip


def _artefato(p: float, limiar: float, nomes2, nomes3, verificada=None) -> dict:
    return {
        "modelo": _Modelo(p), "nomes_fs2": nomes2, "nomes_fs3": nomes3,
        "limiares": {"5%": limiar, "10%": limiar, "2%": limiar},
        "meta": {"paridade_verificada_em": verificada},
    }  # fmt: skip


def test_estrategia_emite_so_em_sombra_com_artefato_e_fontes() -> None:
    spot, s1, fon = _janela_gravada()
    decisoes = spot.index.to_numpy("int64") + MINUTO_MS
    validas = linhas_janela(decisoes, REGRA)["pos"].to_numpy()
    pos = int(validas[validas > 2200][3])
    _, nomes2, nomes3 = _vetor_pesquisa(spot, s1, fon, pos)
    velas = _velas(spot, pos)
    corte = spot.index[pos] + MINUTO_MS
    fontes_vivo = _Fontes(s1[s1.index < corte], fon)
    reg = _Registro(_artefato(0.2, 0.1, nomes2, nomes3, "2026-12-08"))
    est = EstrategiaVantagem(reg, fontes_vivo, [ConfigT("T1", Expiracao.M15, "5%")])  # type: ignore[arg-type]
    (c,) = est.avaliar("ETHUSDT", velas)
    assert est.so_sombra is True
    assert c.direcao is Direcao.VENDA and c.expiracao is Expiracao.M15
    assert c.estrategia == "vantagem:T1:paridade-2026-12-08"
    assert rotulo_exibicao(c.estrategia) == "T1 — sombra — paridade verificada em 2026-12-08"
    # abaixo do limiar, outro ativo, sem artefato ou sem fontes ao vivo: nada
    abaixo = EstrategiaVantagem(
        _Registro(_artefato(0.55, 0.1, nomes2, nomes3)), fontes_vivo, CONFIGURACOES[:1]
    )  # type: ignore[arg-type]
    assert abaixo.avaliar("ETHUSDT", velas) == []
    assert est.avaliar("BTCUSDT", velas) == []
    assert EstrategiaVantagem(_Registro(None), fontes_vivo).avaliar("ETHUSDT", velas) == []  # type: ignore[arg-type]
    assert EstrategiaVantagem(reg, None).avaliar("ETHUSDT", velas) == []  # type: ignore[arg-type]


def test_rotulo_diz_quando_a_paridade_nao_foi_verificada() -> None:
    nome = nome_estrategia(CONFIGURACOES[0], {})
    assert nome == "vantagem:T1:paridade-nao-verificada"
    assert rotulo_exibicao(nome) == "T1 — sombra — paridade NÃO verificada"
    assert M == 60_000


def _cenario_emissao():
    spot, s1, fon = _janela_gravada()
    decisoes = spot.index.to_numpy("int64") + MINUTO_MS
    validas = linhas_janela(decisoes, REGRA)["pos"].to_numpy()
    pos = int(validas[validas > 2200][3])
    _, nomes2, nomes3 = _vetor_pesquisa(spot, s1, fon, pos)
    corte = spot.index[pos] + MINUTO_MS
    return spot, s1[s1.index < corte], fon, pos, nomes2, nomes3


def _avaliar(spot, s1, fon, pos, nomes2, nomes3):
    reg = _Registro(_artefato(0.2, 0.1, nomes2, nomes3))
    est = EstrategiaVantagem(reg, _Fontes(s1, fon), [ConfigT("T1", Expiracao.M15, "5%")])
    return est.avaliar("ETHUSDT", _velas(spot, pos))


def test_gate_feature_de_fonte_ao_vivo_ausente_nao_emite(caplog) -> None:
    import dataclasses
    import logging

    spot, s1, fon, pos, n2, n3 = _cenario_emissao()
    assert len(_avaliar(spot, s1, fon, pos, n2, n3)) == 1
    premio = fon.premio.copy()
    premio.iloc[pos, premio.columns.get_loc("c")] = np.nan  # d_premio fica NaN na decisão
    ruim = dataclasses.replace(fon, premio=premio)
    with caplog.at_level(logging.WARNING):
        assert _avaliar(spot, s1, ruim, pos, n2, n3) == []
    assert any("dados_incompletos" in r.message for r in caplog.records)
    assert any(
        getattr(r, "campos", {}).get("motivo") == "dados incompletos" for r in caplog.records
    )


def test_gate_sem_a_linha_exata_das_metricas_nao_emite() -> None:
    import dataclasses

    from sinais.features.fs3 import ATRASO_METRICS_MS, CINCO_MIN_MS

    spot, s1, fon, pos, n2, n3 = _cenario_emissao()
    decisao = int(spot.index[pos]) + MINUTO_MS
    alvo = decisao - ATRASO_METRICS_MS
    gu = alvo - alvo % CINCO_MIN_MS
    m = fon.metrics
    sem = m[(m.index.to_numpy("int64") - m.index.to_numpy("int64") % CINCO_MIN_MS) != gu]
    assert len(sem) == len(m) - 1
    assert _avaliar(spot, s1, dataclasses.replace(fon, metrics=sem), pos, n2, n3) == []


def test_feature_do_fs1_nan_nao_bloqueia_mas_microestrutura_sim() -> None:
    from sinais.vantagem.vivo import faltando, nomes_exigidos

    n = nomes_exigidos(["m5_pa_correcao", "mic_x"], ["d_a"])
    x = np.array([np.nan, 1.0, 2.0, 3.0, 4.0], "float32")
    assert faltando(x, n) == []
    x[1] = np.nan
    assert faltando(x, n) == ["mic_x"]
    x[4] = np.inf
    assert faltando(x, n) == ["mic_x", "ret_janela"]
