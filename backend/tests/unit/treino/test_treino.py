"""Modo treino: vencimento da Exnova, liquidação, estatísticas, causalidade e isolamento."""

import asyncio
import math
import random
from decimal import Decimal

import pytest

from sinais.core.tempo import RelogioFixo
from sinais.dados.modelos import Candle
from sinais.persistencia.consultas_mercado import ConsultasMercadoMemoria
from sinais.persistencia.memoria import RepositorioCandlesMemoria
from sinais.treino.rodadas import estatisticas, liquidar, vencimento, vencimentos, wilson
from sinais.treino.servico import (
    HistoricoInsuficiente,
    LimitesMemoria,
    RepositorioTreinoMemoria,
    RodadaInexistente,
    RodadaRespondida,
    ServicoTreino,
)

M = 60_000
T0 = 1_767_225_600_000  # 2026-01-01 00:00 UTC
H = 60 * M


def preco(i: int, deslocar_futuro_de: int | None = None) -> Decimal:
    v = 100 + 3 * math.sin(i / 9) + 0.02 * i
    if deslocar_futuro_de is not None and i >= deslocar_futuro_de:
        v += 50
    return Decimal(str(round(v, 2)))


def serie(n: int, simbolo: str = "BTCUSDT", deslocar_de: int | None = None) -> list[Candle]:
    saida = []
    for i in range(n):
        o = preco(i - 1, deslocar_de) if i else preco(0, deslocar_de)
        c = preco(i, deslocar_de)
        saida.append(
            Candle(
                simbolo,
                M,
                T0 + i * M,
                o,
                max(o, c) + Decimal("0.3"),
                min(o, c) - Decimal("0.3"),
                c,
                Decimal("10"),
                Decimal("1000"),
                5,
                Decimal("6"),
                "binance",
            )
        )
    return saida


def servico(
    n: int = 2400, semente: int = 7, deslocar_de: int | None = None, janela: int = 300
) -> tuple[ServicoTreino, RepositorioTreinoMemoria]:
    candles = RepositorioCandlesMemoria()
    asyncio.run(candles.inserir(serie(n, deslocar_de=deslocar_de)))
    repo = RepositorioTreinoMemoria()
    s = ServicoTreino(
        repo,
        ConsultasMercadoMemoria(candles),
        LimitesMemoria(candles),
        RelogioFixo(T0 + 30 * 24 * H),
        random.Random(semente),  # noqa: S311 - sorteio reproduzível no teste
        janela_analise=janela,
    )
    return s, repo


def test_vencimento_segue_a_grade_e_o_prazo_de_compra_da_exnova() -> None:
    meia_hora = T0 + 30 * M
    assert vencimento("15m", meia_hora) == T0 + 45 * M
    # 00:41:02 tem menos de 5 min até 00:45: vai para 01:00 (regra confirmada do 15 min).
    assert vencimento("15m", T0 + 41 * M) == T0 + 60 * M
    assert vencimento("5m", T0 + 41 * M) == T0 + 45 * M
    assert vencimento("5m", T0 + 44 * M) == T0 + 50 * M
    assert vencimento("30m", T0 + 41 * M) == T0 + 60 * M
    assert vencimento("30m", T0 + 52 * M) == T0 + 90 * M
    assert set(vencimentos(meia_hora)) == {"5m", "15m", "30m"}


def test_liquidacao_win_loss_empate_sem_dado_nao_operou() -> None:
    e = Decimal("100")
    assert liquidar("COMPRA", e, Decimal("101")) == "WIN"
    assert liquidar("COMPRA", e, Decimal("99")) == "LOSS"
    assert liquidar("VENDA", e, Decimal("99")) == "WIN"
    assert liquidar("VENDA", e, Decimal("100")) == "EMPATE"
    assert liquidar("VENDA", e, None) == "SEM_DADO"
    assert liquidar("NAO_OPERAR", e, Decimal("120")) == "NAO_OPEROU"


def test_estatisticas_com_wilson_equilibrio_e_sequencias() -> None:
    r = ["WIN", "WIN", "EMPATE", "WIN", "LOSS", "WIN", "NAO_OPEROU", "SEM_DADO"]
    s = estatisticas(r, 0.86)  # type: ignore[arg-type]
    assert (s.rodadas, s.operadas, s.vitorias, s.derrotas, s.empates) == (8, 6, 4, 1, 1)
    assert (s.nao_operar, s.sem_dado) == (1, 1)
    assert s.taxa == pytest.approx(0.8)
    assert s.equilibrio == pytest.approx(1 / 1.86)
    assert s.sequencia_atual == 1 and s.melhor_sequencia == 3
    assert s.veredito == "amostra_pequena"
    assert s.valor_esperado == pytest.approx(0.8 * 0.86 - 0.2)
    inf, sup = wilson(4, 5)
    assert s.wilson_inf == inf and s.wilson_sup == sup
    assert inf is not None and sup is not None and inf < 0.8 < sup


def test_veredito_honesto_com_amostra_grande() -> None:
    assert estatisticas(["WIN"] * 70 + ["LOSS"] * 30, 0.86).veredito == "acima"  # type: ignore[arg-type]
    assert estatisticas(["WIN"] * 30 + ["LOSS"] * 70, 0.86).veredito == "abaixo"  # type: ignore[arg-type]
    assert estatisticas(["WIN"] * 55 + ["LOSS"] * 45, 0.86).veredito == "inconclusivo"  # type: ignore[arg-type]
    assert estatisticas([], 0.86).veredito == "sem_dados"


@pytest.mark.parametrize("tg", ["1m", "5m", "15m"])
def test_rodada_so_entrega_candles_fechados_ate_o_corte(tg: str) -> None:
    s, _ = servico()
    aberta = asyncio.run(s.nova_rodada(1, "BTCUSDT", tg))  # type: ignore[arg-type]
    corte = aberta.rodada.corte_t
    dur = {"1m": M, "5m": 5 * M, "15m": 15 * M}[tg]
    assert corte % dur == 0
    assert aberta.candles and all(c.abertura + dur <= corte for c in aberta.candles)
    assert aberta.candles[-1].abertura == corte - dur
    assert aberta.rodada.preco_entrada == preco((corte - T0) // M - 1)
    assert set(aberta.vencimentos) == {"5m", "15m", "30m"}
    assert all(v > corte for v in aberta.vencimentos.values())


def test_resposta_revela_o_futuro_liquida_e_vale_uma_vez() -> None:
    s, _ = servico()
    aberta = asyncio.run(s.nova_rodada(1, "BTCUSDT", "1m"))
    corte = aberta.rodada.corte_t
    rev = asyncio.run(s.responder(1, aberta.rodada.id, "COMPRA", "15m"))
    venc = vencimento("15m", corte)
    final = preco((venc - T0) // M - 1)
    assert rev.rodada.vencimento_t == venc and rev.rodada.preco_vencimento == final
    assert rev.rodada.resultado == liquidar("COMPRA", aberta.rodada.preco_entrada, final)
    assert rev.futuro and all(c.abertura >= corte for c in rev.futuro)
    assert rev.futuro[-1].abertura >= venc - M
    assert set(rev.finais) == {"5m", "15m", "30m"}
    assert rev.analise is not None and rev.analise.t == corte - M
    assert rev.estatisticas.rodadas == 1
    with pytest.raises(RodadaRespondida):
        asyncio.run(s.responder(1, aberta.rodada.id, "VENDA", "5m"))


def test_rodada_de_outro_usuario_nao_existe() -> None:
    s, _ = servico()
    aberta = asyncio.run(s.nova_rodada(1, "BTCUSDT", "1m"))
    with pytest.raises(RodadaInexistente):
        asyncio.run(s.responder(2, aberta.rodada.id, "COMPRA", "5m"))
    assert asyncio.run(s.estatisticas(2)).rodadas == 0


def test_nao_operar_conta_a_parte_e_mostra_o_que_teria_acontecido() -> None:
    s, _ = servico()
    aberta = asyncio.run(s.nova_rodada(1, "BTCUSDT", "5m"))
    rev = asyncio.run(s.responder(1, aberta.rodada.id, "NAO_OPERAR", "30m"))
    assert rev.rodada.resultado == "NAO_OPEROU"
    assert rev.finais["30m"] is not None
    assert rev.estatisticas.nao_operar == 1 and rev.estatisticas.operadas == 0


def test_analise_e_causal_o_futuro_nao_muda_o_que_a_plataforma_dizia() -> None:
    """Mesmo sorteio em duas séries iguais até o corte e diferentes depois dele."""
    a, _ = servico(semente=3)
    corte = asyncio.run(a.nova_rodada(1, "BTCUSDT", "1m")).rodada.corte_t
    b, _ = servico(semente=3, deslocar_de=(corte - T0) // M)
    aberta_b = asyncio.run(b.nova_rodada(1, "BTCUSDT", "1m"))
    assert aberta_b.rodada.corte_t == corte
    rev_a = asyncio.run(a.responder(1, 1, "COMPRA", "5m"))
    rev_b = asyncio.run(b.responder(1, 1, "COMPRA", "5m"))
    assert rev_a.analise == rev_b.analise
    assert rev_a.rodada.preco_vencimento != rev_b.rodada.preco_vencimento


def test_historico_insuficiente() -> None:
    s, _ = servico(n=100)
    with pytest.raises(HistoricoInsuficiente):
        asyncio.run(s.nova_rodada(1, "BTCUSDT", "15m"))
    with pytest.raises(HistoricoInsuficiente):
        asyncio.run(s.nova_rodada(1, "ETHUSDT", "1m"))
