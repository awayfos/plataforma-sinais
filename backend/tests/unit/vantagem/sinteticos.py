"""Séries sintéticas da Fase 6d (spot 1m, futuros, prêmio, funding, metrics, livro)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from sinais.features.fs3 import FontesDerivativos

M = 60_000
T0 = 1_748_736_000_000  # 2025-06-01 00:00 UTC


def spot_1m(n: int = 3000, semente: int = 0, t0: int = T0) -> pd.DataFrame:
    rng = np.random.default_rng(semente)
    c = 100_000 * np.exp(np.cumsum(rng.normal(0, 5e-4, n)))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) * (1 + rng.uniform(0, 3e-4, n))
    lo = np.minimum(o, c) * (1 - rng.uniform(0, 3e-4, n))
    v = rng.uniform(5, 50, n)
    vb = v * rng.uniform(0.2, 0.8, n)
    idx = pd.Index(t0 + M * np.arange(n), name="abertura")
    return pd.DataFrame({"o": o, "h": h, "l": lo, "c": c, "v": v, "vb": vb}, index=idx)


def fontes(spot: pd.DataFrame, semente: int = 1) -> FontesDerivativos:
    rng = np.random.default_rng(semente)
    n = len(spot)
    t = spot.index.to_numpy(dtype="int64")
    fc = spot["c"].to_numpy() * (1 + rng.normal(2e-4, 1e-4, n))
    fv = rng.uniform(50, 500, n)
    fut = pd.DataFrame(
        {"o": fc, "h": fc, "l": fc, "c": fc, "v": fv, "vb": fv * rng.uniform(0.3, 0.7, n),
         "n": np.full(n, 100.0)},
        index=pd.Index(t, name="abertura"),
    )  # fmt: skip
    fut = fut.drop(fut.index[200:205])  # lacuna nos futuros
    pc = rng.normal(1e-4, 5e-5, n)
    premio = pd.DataFrame({"o": pc, "h": pc, "l": pc, "c": pc, "v": 0.0, "vb": 0.0, "n": 12.0},
                          index=pd.Index(t, name="abertura"))  # fmt: skip
    ft = np.arange(t[0] - 8 * 3_600_000, t[-1] + 8 * 3_600_000, 8 * 3_600_000) + 1
    funding = pd.DataFrame(
        {"taxa": rng.normal(1e-4, 5e-5, len(ft)), "intervalo_h": 8.0},
        index=pd.Index(ft, name="calc_time"),
    )
    mt = np.arange(t[0], t[-1] + M, 5 * M)
    mt = np.delete(mt, [30, 31])  # buraco
    metrics = pd.DataFrame(
        {
            "oi": 80_000 * np.exp(np.cumsum(rng.normal(0, 2e-3, len(mt)))),
            "oi_valor": 1e9,
            "ls_top_contas": rng.uniform(0.8, 1.2, len(mt)),
            "ls_top_pos": rng.uniform(1.0, 2.0, len(mt)),
            "ls_contas": rng.uniform(0.8, 1.2, len(mt)),
            "taker_ls": rng.uniform(0.5, 2.0, len(mt)),
        },
        index=pd.Index(mt, name="create_time"),
    )
    lt = np.sort(t[0] + rng.integers(0, n * M, n * 2))
    lt = np.unique(lt)
    livro = pd.DataFrame(
        {f"{lado}{k}": rng.uniform(100, 1000, len(lt)) * k for lado in "ba" for k in (1, 2, 5)},
        index=pd.Index(lt, name="timestamp"),
    )
    return FontesDerivativos(
        futuros=fut, premio=premio, funding=funding, metrics=metrics, livro=livro
    )
