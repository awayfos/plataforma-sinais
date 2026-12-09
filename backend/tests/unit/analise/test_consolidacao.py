import numpy as np
import pytest

from sinais.analise.consolidacao import (
    ParamConsolidacao,
    detectar_consolidacao,
    varrer_rompimentos,
)

from .sinteticos import quadro


def caixa(n: int = 20, topo: float = 101.0, base: float = 99.0) -> list[float]:
    """Oscila entre ``base`` e ``topo`` (senoide de período 8: vários toques em cada lado)."""
    meio, amp = (topo + base) / 2, (topo - base) / 2
    return [meio + amp * 0.95 * float(np.sin(2 * np.pi * (i + 2) / 8)) for i in range(n)]


def com_tendencia_antes(c: list[float]) -> list[float]:
    antes = list(np.linspace(90.0, 100.0, 40) + np.tile([0.0, 2.5], 20))
    return antes + c


def test_caixa_ativa_tem_limites_duracao_e_toques() -> None:
    df = quadro(com_tendencia_antes(caixa(24)), amplitude=0.3)
    d = detectar_consolidacao(df, "15m")
    assert d is not None
    assert d.status == "ativa" and d.rompimento == 0
    assert d.topo == pytest.approx(101.0, abs=0.5) and d.base == pytest.approx(99.0, abs=0.5)
    assert d.duracao >= 12
    assert d.toques_topo >= 2 and d.toques_base >= 2
    assert 0.0 <= d.posicao <= 1.0


def test_sem_caixa_em_tendencia() -> None:
    df = quadro(np.linspace(100, 160, 80).tolist(), amplitude=0.3)
    assert detectar_consolidacao(df, "15m") is None


def test_rompimento_fresco_para_cima_e_para_baixo() -> None:
    base = com_tendencia_antes(caixa(24))
    cima = detectar_consolidacao(quadro([*base, 103.5], amplitude=0.3), "15m")
    baixo = detectar_consolidacao(quadro([*base, 96.5], amplitude=0.3), "15m")
    assert cima is not None and cima.status == "rompida" and cima.rompimento == 1
    assert cima.rompimento_fresco
    assert baixo is not None and baixo.rompimento == -1 and baixo.status == "rompida"


def test_rompimento_deixa_de_ser_fresco_no_candle_seguinte() -> None:
    base = com_tendencia_antes(caixa(24))
    d = detectar_consolidacao(quadro([*base, 103.5, 104.0], amplitude=0.3), "15m")
    assert d is not None and d.rompimento == 1 and not d.rompimento_fresco


def test_contracao_atr_menor_que_um_quando_a_volatilidade_diminui() -> None:
    d = detectar_consolidacao(quadro(com_tendencia_antes(caixa(24)), amplitude=0.3), "15m")
    assert d is not None and d.contracao_atr < 1.0


def test_causalidade_do_rompimento() -> None:
    rng = np.random.default_rng(5)
    c = np.array([*com_tendencia_antes(caixa(30)), 103.5, 104.2, 104.8, 105.1])
    df = quadro((c + rng.normal(0, 0.02, len(c))).tolist(), amplitude=0.3)
    eventos = dict(varrer_rompimentos(df, "15m"))
    assert eventos, "esperava ao menos um rompimento"
    for i, ev in eventos.items():
        assert detectar_consolidacao(df.iloc[: i + 1], "15m") == ev
    # mexer no futuro não cria nem remove eventos do passado
    k = min(eventos) - 1
    alterado = df.copy()
    alterado.iloc[k + 1 :, alterado.columns.get_indexer(["o", "h", "l", "c"])] += 30.0
    passado = {i for i in dict(varrer_rompimentos(alterado, "15m")) if i <= k}
    assert passado == {i for i in eventos if i <= k}


def test_parametros_exigem_toques_minimos() -> None:
    df = quadro(com_tendencia_antes(caixa(24)), amplitude=0.3)
    assert detectar_consolidacao(df, "15m", ParamConsolidacao(toques_min=99)) is None
