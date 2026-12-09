import numpy as np
import pandas as pd
import pytest

from sinais.analise.pullback import (
    BALDES,
    ParamPullback,
    balde_retracao,
    detectar_pullback,
    varrer_pullbacks,
)

from .sinteticos import T0, M, quadro


def _trecho(a: float, b: float, n: int) -> list[float]:
    return list(np.linspace(a, b, n + 1)[1:])


def perna_de_alta(recuo: float, estagna: int = 2, retoma: int = 0) -> pd.DataFrame:
    """Lateral em 105, queda até 100 (fundo confirmado), perna 100→110, recuo à fração
    ``recuo``, ``estagna`` candles parados e ``retoma`` candles subindo."""
    c = [105.0] * 25
    c += _trecho(105, 100, 8) + [100.0] * 5
    c += _trecho(100, 110, 20)
    vale = 110 - 10 * recuo
    c += _trecho(110, vale, 6)
    c += [vale + 0.3] * estagna
    c += _trecho(vale, vale + 3.0, retoma) if retoma else []
    return quadro(c, amplitude=0.4)


def test_perna_e_recuo_medidos_em_fracao_da_perna() -> None:
    d = detectar_pullback(perna_de_alta(0.3773, estagna=0), "15m")
    assert d is not None
    assert d.direcao == 1 and d.tempo == "15m"
    # a perna vai da mínima (≈99,8) à máxima (≈110,2); o recuo é medido sobre ela
    assert d.preco_inicio == pytest.approx(99.8, abs=0.01)
    assert d.preco_fim == pytest.approx(110.2, abs=0.01)
    assert 0.33 < d.retracao < 0.43
    assert d.fib_proxima == 0.382
    assert d.rotulo == "pullback 38% de alta"
    assert d.balde == "23.6-38.2" or d.balde == "38.2-50"


def test_perna_pequena_demais_em_atr_nao_e_impulso() -> None:
    c = [100.0 + 0.1 * (i % 2) for i in range(60)]
    assert detectar_pullback(quadro(c, amplitude=0.4), "5m") is None


def test_recuo_total_invalida_a_perna() -> None:
    df = perna_de_alta(1.05)
    d = detectar_pullback(df, "15m")
    assert d is None or d.direcao == -1  # a perna de alta morreu; no máximo surge uma de baixa


def test_sem_gatilho_enquanto_o_recuo_nao_estagnou() -> None:
    d = detectar_pullback(perna_de_alta(0.5, estagna=0), "15m")
    assert d is not None and d.estado == "em_pullback" and d.t_gatilho is None


def test_gatilho_quando_fecha_acima_da_microestrutura_e_so_nele() -> None:
    base = perna_de_alta(0.5, estagna=2, retoma=0)
    # um candle forte rompe a máxima dos últimos candles do recuo
    c = base["c"].tolist() + [base["c"].iloc[-1] + 4.5]
    df = quadro(c, amplitude=0.4)
    d = detectar_pullback(df, "15m")
    assert d is not None and d.estado == "gatilho" and d.gatilho_agora
    assert d.t_gatilho == int(df.index[-1])
    # no candle seguinte o gatilho já passou
    df2 = quadro([*c, c[-1] - 0.3], amplitude=0.4)
    d2 = detectar_pullback(df2, "15m")
    assert d2 is not None and d2.estado == "retomou" and d2.t_gatilho == d.t_gatilho


def test_perna_de_baixa_e_espelho_da_de_alta() -> None:
    alta = perna_de_alta(0.5, estagna=2)
    espelho = quadro((200.0 - alta["c"]).tolist(), amplitude=0.4)
    da, db = detectar_pullback(alta, "15m"), detectar_pullback(espelho, "15m")
    assert da is not None and db is not None
    assert db.direcao == -1
    assert db.retracao == pytest.approx(da.retracao, abs=0.02)
    assert db.rotulo.endswith("de baixa")


def test_baldes_de_retracao() -> None:
    assert balde_retracao(0.10) == "<23.6"
    assert balde_retracao(0.30) == BALDES[0]
    assert balde_retracao(0.45) == BALDES[1]
    assert balde_retracao(0.55) == BALDES[2]
    assert balde_retracao(0.70) == BALDES[3]
    assert balde_retracao(0.90) == BALDES[4]


def test_causalidade_detecao_no_candle_i_ignora_o_futuro() -> None:
    """A detecção em ``i`` na varredura completa = a de ``df.iloc[:i+1]``; e mexer no futuro
    não muda nada do passado."""
    base = perna_de_alta(0.5, estagna=2, retoma=8)
    rng = np.random.default_rng(3)
    ruido = base["c"].to_numpy() + rng.normal(0, 0.05, len(base))
    df = quadro(ruido.tolist(), amplitude=0.4)
    completo = varrer_pullbacks(df, "15m", so_gatilhos=False)
    por_i = dict(completo)
    for i in range(40, len(df), 3):
        d_prefixo = detectar_pullback(df.iloc[: i + 1], "15m")
        assert d_prefixo == por_i.get(i)
    # alterar só o futuro (depois de k) não muda a varredura do prefixo
    k = 70
    alterado = df.copy()
    alterado.iloc[k + 1 :, alterado.columns.get_indexer(["o", "h", "l", "c"])] += 50.0
    a1 = [(i, d) for i, d in varrer_pullbacks(df, "15m", so_gatilhos=False) if i <= k]
    a2 = [(i, d) for i, d in varrer_pullbacks(alterado, "15m", so_gatilhos=False) if i <= k]
    assert a1 == a2


def test_parametros_personalizados_mudam_o_tamanho_minimo() -> None:
    df = perna_de_alta(0.4)
    assert detectar_pullback(df, "15m", ParamPullback(min_atr=1000.0)) is None


def test_t_gatilho_so_depois_do_vale() -> None:
    df = perna_de_alta(0.5, estagna=2, retoma=6)
    d = detectar_pullback(df, "15m")
    assert d is not None and d.t_gatilho is not None and d.t_vale is not None
    assert d.t_gatilho > d.t_vale + 1 * M and d.t_vale > d.t_fim
    assert d.t_inicio < d.t_fim
    assert T0 <= d.t_inicio
