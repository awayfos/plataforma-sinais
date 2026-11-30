from dataclasses import replace
from decimal import Decimal

import pytest

from sinais.backtest.metricas import wilson
from sinais.core.dominio import Direcao, Expiracao
from sinais.operacoes.liquidacao import ResultadoOperacao
from sinais.operacoes.modelos import SOMBRA, SinalRegistrado
from sinais.operacoes.resumo import resumir_sinais

R = ResultadoOperacao
T0 = 1795575600000


def sinal(i: int, r: R | None, estrategia: str = "situacao:S1:topo") -> SinalRegistrado:
    return SinalRegistrado(
        id=f"id{i}", estrategia=estrategia, simbolo="BTCUSDT", direcao=Direcao.VENDA,
        expiracao=Expiracao.M15, decisao_t=T0 + i, janela_ate=T0 + i, preco_referencia=Decimal(1),
        tolerancia=None, vencimento_t=T0 + i + 900_000, modo=SOMBRA, resultado=r,
    )  # fmt: skip


def test_resumo_por_estrategia_com_wilson_total_e_dos_ultimos_100() -> None:
    lista = [sinal(i, R.LOSS) for i in range(50)] + [sinal(50 + i, R.WIN) for i in range(100)]
    lista += [sinal(200, R.EMPATE), sinal(201, R.SEM_DADO), sinal(202, None)]
    lista += [replace(sinal(300, R.WIN), estrategia="outra")]
    linhas = resumir_sinais(lista, lambda s, e: 0.86)
    a = next(x for x in linhas if x.estrategia == "situacao:S1:topo")
    assert (a.win, a.loss, a.empate, a.sem_dado, a.pendentes) == (100, 50, 1, 1, 1)
    assert a.n == 151 and a.taxa == pytest.approx(100 / 150)
    assert (a.wilson_inf, a.wilson_sup) == pytest.approx(wilson(100, 150))
    assert a.n_100 == 100 and a.taxa_100 == pytest.approx(1.0)
    assert a.p_estrela == pytest.approx(1 / 1.86)
    assert a.expiracao == "15m" and a.modo == SOMBRA
    assert len(linhas) == 2


def test_sem_decididos_taxa_nula() -> None:
    [a] = resumir_sinais([sinal(0, None)], lambda s, e: 0.86)
    assert a.taxa is None and a.wilson_inf is None and a.n == 0 and a.pendentes == 1
