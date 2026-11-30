import numpy as np
import pandas as pd

from sinais.features.radar import celulas_radar, montar_radar

M = 60_000
T0 = 1_748_736_000_000  # múltiplo de 1 h


def _quadro(h: list[float], lo: list[float], c: list[float]) -> pd.DataFrame:
    n = len(c)
    return pd.DataFrame(
        {"o": c, "h": h, "l": lo, "c": c, "v": np.full(n, 10.0), "vb": np.linspace(1, 9, n)},
        index=pd.Index(T0 + M * np.arange(n), name="abertura"),
    )


def _base(n: int = 90) -> pd.DataFrame:
    c = np.full(n, 100.0)
    return _quadro(list(c + 1), list(c - 1), list(c))


def test_amplitude_posicao_toques_e_idade() -> None:
    df = _base()
    h, lo, c = df["h"].to_numpy().copy(), df["l"].to_numpy().copy(), df["c"].to_numpy().copy()
    # nos últimos 15 candles (75..89): dois toques separados na máxima 105 e mínima 95
    h[78], h[79], h[84] = 105.0, 104.95, 105.0
    lo[80] = 95.0
    c[89] = 103.0
    r = montar_radar(_quadro(list(h), list(lo), list(c)))
    ult = r.iloc[-1]
    assert ult["rad_amp_usd_15"] == 10.0
    assert np.isclose(ult["rad_pos_15"], 0.8)
    assert ult["rad_toques_max_15"] == 2  # 78-79 é um grupo, 84 é outro
    assert ult["rad_toques_min_15"] == 1
    assert ult["rad_min_desde_max_15"] == 5  # 89 − 84
    assert ult["rad_min_desde_min_15"] == 9
    assert np.isfinite(ult["rad_amp_atr_15"])


def test_rompimento_e_falha_do_bloco_de_15m() -> None:
    df = _base()
    h, lo, c = df["h"].to_numpy().copy(), df["l"].to_numpy().copy(), df["c"].to_numpy().copy()
    # bloco 4 (60..74): máxima 101. No bloco 5 (75..89), o candle 77 passa (102) e o preço volta
    h[77] = 102.0
    c[77] = 101.5
    r = montar_radar(_quadro(list(h), list(lo), list(c)))
    assert r["rad_rompeu_max_15"].iloc[76] == 0
    assert r["rad_rompeu_max_15"].iloc[77] == 1
    assert r["rad_falhou_max_15"].iloc[77] == 0  # fechou acima de 101
    assert r["rad_falhou_max_15"].iloc[78] == 1  # fechou em 100, de volta
    assert np.isnan(r["rad_rompeu_max_15"].iloc[5])  # sem bloco anterior completo


def test_pressao() -> None:
    r = montar_radar(_base())
    vb = np.linspace(1, 9, 90)
    assert np.isclose(r["rad_pressao_3"].iloc[-1], vb[-3:].sum() / 30)


def test_celulas_lado_e_conflito() -> None:
    r = pd.DataFrame(
        {
            "rad_amp_atr_15": [3.0, 3.0, 1.0], "rad_pos_15": [0.95, 0.05, 0.5],
            "rad_toques_max_15": [2, 0, 0], "rad_toques_min_15": [0, 3, 0],
            "rad_pos_60": [0.9, 0.1, 0.5], "rad_toques_max_60": [2, 0, 0],
            "rad_toques_min_60": [0, 0, 0], "rad_amp_atr_60": [5.0, 5.0, 2.0],
            "rad_falhou_max_15": [1, 0, 0], "rad_falhou_min_15": [0, 0, 0],
            "rad_rompeu_max_15": [1, 0, 1], "rad_rompeu_min_15": [0, 0, 1],
            "rad_falhou_max_60": [0, 0, 1], "rad_falhou_min_60": [0, 0, 1],
            "rad_pressao_3": [0.4, 0.6, 0.5], "rad_pressao_5": [0.7, 0.3, 0.5],
        }
    )  # fmt: skip
    cel = celulas_radar(r)
    assert cel["R1"].tolist() == [-1, 1, 0]
    assert cel["R2"].tolist() == [-1, 1, 0]
    assert cel["R4"].tolist() == [-1, 0, 0]
    assert cel["R5"].tolist() == [0, 0, 0]  # topo e fundo ao mesmo tempo: não opera
    assert cel["R6"].tolist() == [1, -1, 0]
    assert cel["R7"].tolist() == [-1, 1, 0]
    assert cel["R8"].tolist() == [0, 0, 0]  # rompeu os dois lados: conflito
