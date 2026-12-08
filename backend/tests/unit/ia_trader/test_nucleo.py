"""Trader mental da IA: razões, pesos online, decisão, estatística honesta (paper trading)."""

import copy
import math
from decimal import Decimal
from typing import Any

import pytest

from sinais.api import esquemas as e
from sinais.core.dominio import Direcao, Expiracao
from sinais.ia_trader.estatisticas import OperacaoIA, resumo
from sinais.ia_trader.pesos import (
    BETA,
    LIMIAR_INICIAL,
    N_MIN,
    PRIOR,
    Pesos,
    atualizar,
    limiar_por_frequencia,
    pontuar,
    prob_prevista,
)
from sinais.ia_trader.razoes import extrair_razoes
from sinais.ia_trader.trader import TraderMental
from sinais.situacoes.ao_vivo import situacoes_agora
from sinais.situacoes.eventos import evento, quadro_eventos

T0 = 1_795_575_600_000  # alinhado a 1 h
M = 60_000


def analise_baixa(**sobre: Any) -> e.Analise:
    base: dict[str, Any] = {
        "simbolo": "BTCUSDT",
        "t": T0 + 52 * M,
        "preco": "47411.20",
        "tendencia": {"1m": -1, "5m": -1, "15m": -1, "1h": 0},
        "forca_tendencia": 28.0,
        "regioes": e.Regioes(
            resistencia=e.Regiao(preco=47429.54, distancia_atr=0.3, toques=7),
            suporte=e.Regiao(preco=47000.0, distancia_atr=9.0, toques=2),
        ),
        "estrutura": e.Estrutura(
            ultimo_evento="CHOCH_ALTA", topo=None, fundo=None, evento_ha_min=40
        ),
        "volume": e.VolumeAnalise(relativo=1.0, pressao_compradora=-0.18, parcela_compradora=0.41),
        "indicadores": e.Indicadores(rsi=45.0, macd_hist=-1, estoc_k=30, bb_pct=0.3, atr=40.0),
        "price_action": e.PriceAction(impulso=0.3, desaceleracao=0.1, lateral=False),
        "resumo": [],
    }
    base.update(sobre)
    return e.Analise(**base)


def test_razoes_tem_sinal_forca_e_texto_com_numeros_da_entrada() -> None:
    rs = {r.id: r for r in extrair_razoes(analise_baixa(), None)}
    assert rs["tendencia_1m"].sinal == -1 and rs["tendencia_15m"].sinal == -1
    assert "tendencia_1h" not in rs
    assert rs["pressao"].sinal == -1 and "compradores 41%" in rs["pressao"].texto
    assert rs["regiao_resistencia"].sinal == -1
    assert "47.429,54" in rs["regiao_resistencia"].texto and "7×" in rs["regiao_resistencia"].texto
    assert rs["estrutura_choch"].sinal == 1  # CHoCH de alta, a contra-razão
    assert all(0 < r.forca <= 1 for r in rs.values())


def test_situacao_e_sinal_de_sombra_viram_razoes() -> None:
    sit = situacoes_agora(
        "BTCUSDT", T0 + 53 * M, quadro_eventos([evento(T0 + 53 * M, "S1", "S1", "topo")])
    )
    rs = {r.id: r for r in extrair_razoes(analise_baixa(), sit, [("situacao:S8:fundo", 1)])}
    assert rs["situacao_S1"].sinal == -1
    assert rs["sombra_situacao:S8:fundo"].sinal == 1


def test_pontuacao_usa_pesos_e_prior_um() -> None:
    rs = extrair_razoes(analise_baixa(), None)
    p0 = Pesos.inicial()
    s0, contribs = pontuar(rs, p0)
    assert s0 == pytest.approx(sum(c.contribuicao for c in contribs))
    dobro = Pesos(1, {"pressao": 2.0}, {}, p0.limiar, 0, "teste")
    s1, _ = pontuar(rs, dobro)
    pressao = next(r for r in rs if r.id == "pressao")
    assert s1 - s0 == pytest.approx(PRIOR * pressao.sinal * pressao.forca)


def trader() -> TraderMental:
    return TraderMental(Pesos.inicial())


def test_decide_vender_para_o_proximo_vencimento_com_texto_pronto() -> None:
    decisao = T0 + 53 * M
    pens, ordens = trader().avaliar("BTCUSDT", decisao, Decimal("47411.20"), analise_baixa(), None)
    assert pens.decisao == "opera" and pens.direcao == -1
    assert [o.expiracao for o in ordens][0] == Expiracao.M15
    assert ordens[0].vencimento_t == T0 + 60 * M  # 03:00 → 04:00 alinhado ao relógio da Exnova
    assert pens.texto.startswith("03:53 — vou vender para 04:00 (15m)")
    assert "tendência de baixa em 1m/5m/15m" in pens.texto
    assert "contra: CHoCH de alta" in pens.texto
    assert all(o.direcao is Direcao.VENDA for o in ordens)


def test_abaixo_do_limiar_so_observa_e_zona_de_decisao_veta() -> None:
    fraca = analise_baixa(tendencia={"1m": 0, "5m": 0, "15m": 0, "1h": 0})
    pens, ordens = trader().avaliar("BTCUSDT", T0 + 53 * M, Decimal("1"), fraca, None)
    assert pens.decisao == "observa" and ordens == []
    zona = analise_baixa(
        regioes=e.Regioes(
            resistencia=e.Regiao(preco=47429.54, distancia_atr=0.4, toques=7),
            suporte=e.Regiao(preco=47393.79, distancia_atr=0.4, toques=7),
        ),
        indicadores=e.Indicadores(rsi=45, macd_hist=0, estoc_k=3, bb_pct=0, atr=40, atr_15m=120),
    )
    pens, ordens = trader().avaliar("BTCUSDT", T0 + 53 * M, Decimal("1"), zona, None)
    assert pens.decisao == "veta" and ordens == [] and "zona de decisão" in pens.texto


def test_determinismo() -> None:
    args = ("BTCUSDT", T0 + 53 * M, Decimal("47411.20"), analise_baixa(), None)
    a = trader().avaliar(*args)
    b = trader().avaliar(*copy.deepcopy(args))
    assert a == b


def test_pesos_so_se_movem_com_n_e_voltam_para_o_prior() -> None:
    rs = extrair_razoes(analise_baixa(), None)
    p = Pesos.inicial()
    cru = [(r.id, r.sinal, r.forca) for r in rs]
    novo = atualizar(p, cru, -1, True, p_prevista=0.5, agora=1, motivo="WIN")
    assert novo.versao == p.versao + 1 and novo.n["pressao"] == 1
    # primeira observação: quase nada muda (taxa × n/(n+N_MIN))
    assert abs(novo.valores["pressao"] - PRIOR) < 0.002
    # muitas observações contrárias empurram para baixo, mas nunca abaixo de 0
    q = p
    for i in range(400):
        q = atualizar(q, cru, -1, False, p_prevista=0.8, agora=i, motivo="LOSS")
    assert 0 <= q.valores["pressao"] < PRIOR - 0.05
    assert all(0 <= v <= 3 for v in q.valores.values())
    assert N_MIN >= 20


def test_prequencial_atualizar_nao_muda_a_pontuacao_registrada_antes() -> None:
    rs = extrair_razoes(analise_baixa(), None)
    p0 = Pesos.inicial()
    s_antes, _ = pontuar(rs, p0)
    registrado = prob_prevista(abs(s_antes), p0.limiar)
    cru = [(r.id, r.sinal, r.forca) for r in rs]
    p1 = atualizar(p0, cru, -1, False, p_prevista=registrado, agora=2, motivo="LOSS")
    assert pontuar(rs, p0)[0] == s_antes  # pesos antigos são imutáveis
    assert p1.valores != p0.valores or p1.n != p0.n
    op = OperacaoIA("a", "BTCUSDT", -1, Expiracao.M15, rs_dict(rs), s_antes, registrado, 0, "LOSS")
    assert op.p_prevista == registrado  # a previsão guardada é a de antes da atualização


def rs_dict(rs: list[Any]) -> list[dict[str, Any]]:
    return [{"id": r.id, "sinal": r.sinal, "forca": r.forca, "texto": r.texto} for r in rs]


def test_limiar_por_frequencia_nao_olha_resultados() -> None:
    scores = [float(i % 100) / 20 for i in range(1440)]
    a = limiar_por_frequencia(scores, alvo_por_dia=48)
    assert limiar_por_frequencia(scores, alvo_por_dia=48) == a
    assert limiar_por_frequencia(scores, alvo_por_dia=12) > a  # menos operações → limiar maior
    assert 1.0 <= a <= 5.0
    assert limiar_por_frequencia([], alvo_por_dia=48) == LIMIAR_INICIAL


def _op(i: int, res: str | None, ids: list[str], direcao: int = -1) -> OperacaoIA:
    rs = [{"id": x, "sinal": direcao, "forca": 1.0, "texto": x} for x in ids]
    return OperacaoIA(f"id{i}", "BTCUSDT", direcao, Expiracao.M15, rs, 2.5, 0.6, 0, res)


def test_resumo_com_wilson_equilibrio_brier_por_razao_e_combinacao() -> None:
    ops = [_op(i, "WIN" if i % 3 else "LOSS", ["a", "b"]) for i in range(30)]
    ops += [_op(100, "EMPATE", ["a"]), _op(101, None, ["a"])]
    r = resumo(ops, payout=0.86)
    assert (r.n, r.wins) == (30, 20)  # empate e aberta não entram na taxa
    assert r.taxa == pytest.approx(20 / 30)
    assert r.wilson_inf < r.taxa < r.wilson_sup
    assert r.equilibrio == pytest.approx(1 / 1.86)
    assert r.brier == pytest.approx(((0.6 - 1) ** 2 * 20 + 0.6**2 * 10) / 30)
    assert {x.razao for x in r.por_razao} == {"a", "b"}
    assert [x.razoes for x in r.por_combinacao] == [("a", "b")]
    assert math.isnan(resumo([], 0.86).taxa)


def test_causalidade_razoes_so_dependem_do_passado() -> None:
    from sinais.features.snapshot import montar_snapshot
    from sinais.processos.motor_analise import montar_analise
    from tests.unit.analise.sinteticos import passeio

    df = passeio(700, semente=7)
    k = 600
    full = montar_snapshot(df)
    cort = montar_snapshot(df.iloc[:k])
    preco = "100"
    a_full = montar_analise("BTCUSDT", full.iloc[:k], preco)
    a_cort = montar_analise("BTCUSDT", cort, preco)
    assert extrair_razoes(a_full, None) == extrair_razoes(a_cort, None)
    assert BETA > 0
