import pandas as pd

from sinais.backtest.precos import SeriePrecos

from ..analise.sinteticos import T0, M, quadro


def test_1s_exato() -> None:
    idx = pd.Index([T0, T0 + 1000, T0 + 2000], name="abertura")
    df = pd.DataFrame({"o": [1.0, 2, 3], "c": [1.5, 2.5, 3.5]}, index=idx)
    s = SeriePrecos.de_quadro(df, 1000)
    assert s.preco_em(T0 + 2000) == 2.5
    assert s.preco_em(T0 + 3000) == 3.5
    assert s.granularidade_ms == 1000


def test_1m_na_fronteira() -> None:
    s = SeriePrecos.de_quadro(quadro([10.0, 11, 12]), M)
    assert s.preco_em(T0 + M) == 10.0  # abertura do minuto que começa em T0+M
    assert s.preco_em(T0 + 3 * M) == 12.0  # fechamento do último minuto


def test_1m_dentro_do_minuto_none() -> None:
    assert SeriePrecos.de_quadro(quadro([10.0, 11]), M).preco_em(T0 + 30_000) is None


def test_lacuna_none() -> None:
    df = quadro([10.0, 11, 12, 13]).drop(T0 + 2 * M)
    s = SeriePrecos.de_quadro(df, M)
    assert s.preco_em(T0 + 5 * M) is None


def test_precos_em_vetorizado_igual_ao_escalar() -> None:
    import numpy as np

    df = quadro([10.0, 11, 12, 13]).drop(T0 + 2 * M)
    s = SeriePrecos.de_quadro(df, M)
    ts = np.array([T0 + i * M for i in range(7)] + [T0 + 30_000])
    esperado = [s.preco_em(int(t)) for t in ts]
    obtido = s.precos_em(ts)
    assert [None if np.isnan(x) else x for x in obtido] == esperado


def test_1s_exatos_em_marca_os_precos_de_reserva() -> None:
    import numpy as np

    from sinais.backtest.precos import SeriePrecos

    t = np.array([0, 1000, 3000], dtype="int64")  # falta o segundo que abre em 2000
    c = np.array([1.0, 2.0, 3.0])
    s = SeriePrecos(t, c, c, 1000)
    ts = np.array([1000, 2000, 3000, 4000, 9000])
    # 1000: candle que abre em 0 (exato); 3000: falta o que abre em 2000 → reserva (1000);
    # 9000: sem preço (nem exato nem reserva)
    assert s.exatos_em(ts).tolist() == [True, True, False, True, False]
    assert np.isnan(s.precos_em(ts)[4])
