"""Situações S1–S8 como sinal primário + meta-rotulagem (diagnóstico da Fase 6d).

No job de cada ativo, ``tabela_eventos`` liga cada evento de situação (Fase 6c, código intacto) a
uma decisão válida da janela de 15m e guarda as features do secundário e o resultado da entrada
imediata. Na consolidação, ``avaliar_familias`` junta **ativos e espelhos** por família e, por
dobra, treina o secundário nos eventos do treino (rótulo = a direção do evento acertou), corta na
mediana da pontuação do mês de calibração e opera no teste (uma operação por ativo e slot). Níveis:
"todos" e "meta 50%".
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from sinais.backtest.walk_forward import Dobra
from sinais.vantagem.avaliacao import EMBARGO_MS, _hgb
from sinais.vantagem.politicas import LIQUIDADAS

FAMILIAS = ("S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8")
N_MIN_TREINO = 200


def flags_situacoes(decisoes: np.ndarray, eventos: pd.DataFrame, janela_ms: int) -> np.ndarray:
    """(minutos × famílias): direção do último evento da família em (decisão − janela, decisão]."""
    saida = np.zeros((len(decisoes), len(FAMILIAS)), dtype="float32")
    if eventos.empty:
        return saida
    for j, f in enumerate(FAMILIAS):
        ev = eventos[eventos["situacao"] == f].sort_values("decisao", kind="stable")
        if ev.empty:
            continue
        t = ev["decisao"].to_numpy(dtype="int64")
        d = ev["direcao"].to_numpy(dtype="float32")
        i = np.searchsorted(t, decisoes, side="right") - 1
        ok = (i >= 0) & (decisoes - t[np.clip(i, 0, None)] < janela_ms)
        saida[ok, j] = d[i[ok]]
    return saida


def avaliar_familias(
    meta: pd.DataFrame, x: np.ndarray, dobras_: list[Dobra], mes_de: dict[int, str]
) -> pd.DataFrame:
    """``meta``: ativo, familia, decisao, slot, direcao, alvo, resultado (+ preços/banda); ``x``
    alinhado. Devolve operações com ``config`` = "sit_<família>" e ``nivel``."""
    regs = []
    dec = meta["decisao"].to_numpy(dtype="int64")
    slot = meta["slot"].to_numpy(dtype="int64")
    certo = (meta["direcao"].to_numpy() > 0) == (meta["alvo"].to_numpy() == 1)
    definido = ~np.isnan(meta["alvo"].to_numpy(dtype="float64"))
    for f in FAMILIAS:
        mf = meta["familia"].to_numpy() == f
        for d in dobras_:
            te = mf & (dec >= d.teste[0]) & (dec < d.teste[1])
            if not te.any():
                continue
            tr = mf & definido & (dec >= d.treino[0]) & (slot <= d.calibracao[0] - EMBARGO_MS)
            ca = mf & (dec >= d.calibracao[0]) & (dec < d.calibracao[1])
            ca &= slot <= d.teste[0] - EMBARGO_MS
            niveis = {"todos": te}
            y = certo[tr].astype("int64")
            if tr.sum() >= N_MIN_TREINO and len(np.unique(y)) == 2 and ca.any():
                modelo = _hgb().fit(x[tr], y)
                lim = float(np.median(modelo.predict_proba(x[ca])[:, 1]))
                passa = np.zeros(len(meta), bool)
                passa[te] = modelo.predict_proba(x[te])[:, 1] >= lim
                niveis["meta 50%"] = passa
            for nivel, m in niveis.items():
                ops = meta[m & np.isin(meta["resultado"].to_numpy(), LIQUIDADAS)]
                ops = ops.sort_values("decisao", kind="stable").drop_duplicates(
                    ["ativo", "slot"], keep="first"
                )
                if not ops.empty:
                    regs.append(ops.assign(config=f"sit_{f}", nivel=nivel, mes=mes_de[d.teste[0]]))
    return pd.concat(regs, ignore_index=True) if regs else pd.DataFrame()
