"""Radar dos últimos 15 e 60 minutos (ideia do cliente, Fase 6d): ``fs-radar`` e células do radar.

A linha do minuto ``t`` usa só candles de 1m fechados até ``t`` (decisão ``t + 60 s``). Colunas para
W ∈ {15, 60}:

- ``rad_amp_usd_W`` e ``rad_amp_atr_W``: máxima − mínima da janela, em preço e em ATR14(1m);
- ``rad_pos_W``: posição do fechamento na faixa (0 = mínima, 1 = máxima);
- ``rad_toques_max_W`` / ``rad_toques_min_W``: grupos de candles consecutivos com máxima ≥ máx −
  0,15 × ATR (mínima ≤ mín + 0,15 × ATR);
- ``rad_min_desde_max_W`` / ``rad_min_desde_min_W``: minutos desde o candle da máxima/mínima;
- ``rad_rompeu_max_B`` / ``rad_falhou_max_B`` (e mínimas), B ∈ {15, 60}: alguma máxima do bloco de B
  minutos em curso passou a máxima do bloco anterior fechado; "falhou" = rompeu e o fechamento atual
  voltou para dentro;
- ``rad_pressao_k`` (k = 3, 5, 15): volume comprador agressor / volume, no spot.

As variações de OI e de prêmio em 15/60 min do radar são as colunas ``d_oi_var_*`` e
``d_premio_var_*`` do ``fs-3``.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from sinais.analise.indicadores import atr as calcular_atr

MINUTO_MS = 60_000
JANELAS = (15, 60)
BANDA_TOQUE_ATR = 0.15
_BLOCO_LINHAS = 100_000


def _toques_e_idade(
    x: np.ndarray, a: np.ndarray, w: int, maximo: bool
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(extremo da janela, grupos de toque, minutos desde o extremo), por linha."""
    n = len(x)
    ext = np.full(n, np.nan)
    toques = np.full(n, np.nan)
    idade = np.full(n, np.nan)
    if n < w:
        return ext, toques, idade
    for ini in range(w - 1, n, _BLOCO_LINHAS):
        fim = min(n, ini + _BLOCO_LINHAS)
        jan = sliding_window_view(x[ini - w + 1 : fim], w)  # linhas ini..fim-1
        e = jan.max(axis=1) if maximo else jan.min(axis=1)
        banda = BANDA_TOQUE_ATR * a[ini:fim]
        dentro = jan >= (e - banda)[:, None] if maximo else jan <= (e + banda)[:, None]
        inicio_grupo = dentro.copy()
        inicio_grupo[:, 1:] &= ~dentro[:, :-1]
        ultimo = w - 1 - np.argmax((jan == e[:, None])[:, ::-1], axis=1)
        ok = np.isfinite(a[ini:fim]) & np.isfinite(e)
        ext[ini:fim] = e
        toques[ini:fim] = np.where(ok, inicio_grupo.sum(axis=1), np.nan)
        idade[ini:fim] = w - 1 - ultimo
    return ext, toques, idade


def _blocos(df: pd.DataFrame, b: int) -> dict[str, np.ndarray]:
    t = df.index.to_numpy(dtype="int64")
    bloco = t // (b * MINUTO_MS)
    h = df["h"].to_numpy(dtype="float64")
    lo = df["l"].to_numpy(dtype="float64")
    c = df["c"].to_numpy(dtype="float64")
    s = pd.DataFrame({"bloco": bloco, "h": h, "l": lo})
    corr_max = s.groupby("bloco")["h"].cummax().to_numpy()
    corr_min = s.groupby("bloco")["l"].cummin().to_numpy()
    por_bloco = s.groupby("bloco").agg(h=("h", "max"), l=("l", "min"), n=("h", "size"))
    completos = por_bloco[por_bloco["n"] == b]
    ant_max = completos["h"].reindex(bloco - 1).to_numpy()
    ant_min = completos["l"].reindex(bloco - 1).to_numpy()
    with np.errstate(invalid="ignore"):
        rompeu_max = corr_max > ant_max
        rompeu_min = corr_min < ant_min
        falhou_max = rompeu_max & (c < ant_max)
        falhou_min = rompeu_min & (c > ant_min)
    sem = np.isnan(ant_max)
    saida = {
        f"rad_rompeu_max_{b}": rompeu_max,
        f"rad_falhou_max_{b}": falhou_max,
        f"rad_rompeu_min_{b}": rompeu_min,
        f"rad_falhou_min_{b}": falhou_min,
    }
    return {k: np.where(sem, np.nan, v.astype("float64")) for k, v in saida.items()}


def montar_radar(df_1m: pd.DataFrame) -> pd.DataFrame:
    h = df_1m["h"].to_numpy(dtype="float64")
    lo = df_1m["l"].to_numpy(dtype="float64")
    c = df_1m["c"].to_numpy(dtype="float64")
    a = calcular_atr(df_1m).to_numpy(dtype="float64")
    a_ok = np.where(a > 0, a, np.nan)
    col: dict[str, np.ndarray] = {}
    for w in JANELAS:
        mx, tmax, imax = _toques_e_idade(h, a, w, maximo=True)
        mn, tmin, imin = _toques_e_idade(lo, a, w, maximo=False)
        amp = mx - mn
        col[f"rad_amp_usd_{w}"] = amp
        col[f"rad_amp_atr_{w}"] = amp / a_ok
        col[f"rad_pos_{w}"] = np.where(amp > 0, (c - mn) / np.where(amp > 0, amp, 1.0), 0.5)
        col[f"rad_pos_{w}"][np.isnan(amp)] = np.nan
        col[f"rad_toques_max_{w}"] = tmax
        col[f"rad_toques_min_{w}"] = tmin
        col[f"rad_min_desde_max_{w}"] = imax
        col[f"rad_min_desde_min_{w}"] = imin
    for b in JANELAS:
        col.update(_blocos(df_1m, b))
    v = df_1m["v"]
    vb = df_1m["vb"]
    for k in (3, 5, 15):
        sv = v.rolling(k, min_periods=k).sum()
        col[f"rad_pressao_{k}"] = (vb.rolling(k, min_periods=k).sum() / sv.where(sv > 0)).to_numpy()
    return pd.DataFrame(col, index=df_1m.index).astype("float64")


# --- células do radar (pré-registro §6) --------------------------------------------------------

CELULAS = ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8")


def _lado(topo: np.ndarray, fundo: np.ndarray, lado_topo: int) -> np.ndarray:
    """+1/−1/0; topo e fundo ao mesmo tempo = 0 (a célula não opera)."""
    topo = np.nan_to_num(topo).astype(bool)
    fundo = np.nan_to_num(fundo).astype(bool)
    saida = np.where(topo, lado_topo, 0) + np.where(fundo, -lado_topo, 0)
    return np.where(topo & fundo, 0, saida).astype("int64")


def celulas_radar(r: pd.DataFrame) -> pd.DataFrame:
    """Direção prevista por célula em cada minuto (0 = sem sinal)."""

    def g(nome: str) -> np.ndarray:
        return np.asarray(r[nome].to_numpy(dtype="float64"))

    with np.errstate(invalid="ignore"):
        esticado = g("rad_amp_atr_15") >= 2
        alto15, baixo15 = g("rad_pos_15") >= 0.9, g("rad_pos_15") <= 0.1
        alto60, baixo60 = g("rad_pos_60") >= 0.8, g("rad_pos_60") <= 0.2
        p5, p3 = g("rad_pressao_5"), g("rad_pressao_3")
        comprimido = g("rad_amp_atr_60") <= 3
        r1t, r1f = esticado & alto15, esticado & baixo15
        r3t, r3f = g("rad_falhou_max_15") == 1, g("rad_falhou_min_15") == 1
        saida = {
            "R1": _lado(r1t, r1f, -1),
            "R2": _lado(
                r1t & (g("rad_toques_max_15") >= 2), r1f & (g("rad_toques_min_15") >= 2), -1
            ),
            "R3": _lado(r3t, r3f, -1),
            "R4": _lado(
                r3t & (g("rad_toques_max_60") >= 2) & alto60,
                r3f & (g("rad_toques_min_60") >= 2) & baixo60,
                -1,
            ),
            "R5": _lado(g("rad_falhou_max_60") == 1, g("rad_falhou_min_60") == 1, -1),
            "R6": _lado(r1t & (p5 >= 0.6), r1f & (p5 <= 0.4), +1),
            "R7": _lado(alto15 & (p3 < 0.45), baixo15 & (p3 > 0.55), -1),
            "R8": _lado(
                comprimido & (g("rad_rompeu_max_15") == 1) & (g("rad_falhou_max_15") == 0),
                comprimido & (g("rad_rompeu_min_15") == 1) & (g("rad_falhou_min_15") == 0),
                +1,
            ),
        }
    return pd.DataFrame(saida, index=r.index)
