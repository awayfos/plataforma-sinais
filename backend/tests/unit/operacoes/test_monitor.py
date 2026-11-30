import pytest

from sinais.corretoras.regras import ponto_equilibrio
from sinais.operacoes.liquidacao import ResultadoOperacao
from sinais.operacoes.monitor import avaliar_trava

W, L, E, SD = (ResultadoOperacao.WIN, ResultadoOperacao.LOSS, ResultadoOperacao.EMPATE,
               ResultadoOperacao.SEM_DADO)  # fmt: skip


def test_menos_de_100_decididos_nao_decide() -> None:
    d = avaliar_trava([L] * 99 + [E] * 10 + [SD] * 10, 0.86)
    assert not d.desligar and not d.alertar and d.n == 99


def test_wilson_superior_abaixo_de_p_estrela_desliga_e_alerta() -> None:
    d = avaliar_trava([W] * 40 + [L] * 60, 0.86)
    assert d.p_estrela == pytest.approx(ponto_equilibrio(0.86))
    assert d.wilson_sup is not None and d.wilson_sup < d.p_estrela
    assert d.desligar and d.alertar


def test_wilson_inferior_abaixo_so_alerta() -> None:
    d = avaliar_trava([W] * 55 + [L] * 45, 0.86)
    assert d.wilson_inf is not None and d.wilson_inf < d.p_estrela < (d.wilson_sup or 0)
    assert d.alertar and not d.desligar


def test_bom_desempenho_nao_alerta_e_usa_so_os_ultimos_100() -> None:
    d = avaliar_trava([L] * 300 + [W] * 70 + [L] * 30, 0.86)
    assert d.n == 100 and not d.alertar and not d.desligar
