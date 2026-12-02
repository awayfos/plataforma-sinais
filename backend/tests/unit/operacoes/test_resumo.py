import pytest

from sinais.backtest.metricas import wilson
from sinais.core.dominio import Expiracao
from sinais.operacoes.modelos import SOMBRA, Contagem
from sinais.operacoes.resumo import resumir_contagens


def test_resumo_com_wilson_total_e_dos_ultimos_100_e_recusas_fora_da_taxa() -> None:
    c = Contagem(
        "situacao:S1:topo", "BTCUSDT", Expiracao.M15, SOMBRA,
        {"LOSS": 50, "WIN": 100, "EMPATE": 1, "SEM_DADO": 1, "FORA_DA_JANELA": 7,
         "FORA_DA_TOLERANCIA": 3, "PENDENTE": 1},
        n_100=100, win_100=100,
    )  # fmt: skip
    [a] = resumir_contagens([c], lambda s, e: 0.86)
    assert (a.win, a.loss, a.empate, a.sem_dado, a.pendentes) == (100, 50, 1, 1, 1)
    assert (a.fora_da_janela, a.fora_da_tolerancia) == (7, 3)
    assert a.n == 151 and a.taxa == pytest.approx(100 / 150)
    assert (a.wilson_inf, a.wilson_sup) == pytest.approx(wilson(100, 150))
    assert a.n_100 == 100 and a.taxa_100 == pytest.approx(1.0)
    assert a.p_estrela == pytest.approx(1 / 1.86)
    assert a.expiracao == "15m" and a.modo == SOMBRA


def test_sem_decididos_taxa_nula() -> None:
    c = Contagem("x", "BTCUSDT", Expiracao.M1, SOMBRA, {"PENDENTE": 1}, 0, 0)
    [a] = resumir_contagens([c], lambda s, e: 0.86)
    assert a.taxa is None and a.wilson_inf is None and a.n == 0 and a.pendentes == 1
