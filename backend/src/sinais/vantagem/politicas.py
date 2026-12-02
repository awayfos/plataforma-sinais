"""Políticas causais de entrada dentro da janela de compra (Fase 6d).

- ``imediata``: a entrada das Fases 6b/6c (decisão + 2..10 s por hash; recusa se o preço andou mais
  que 0,5 × ATR em qualquer sentido) — ``situacoes.simulacao.simular_eventos`` sem sobreposição.
- ``parada_p1``: em cada slot, a primeira linha (em ordem de decisão) que passa no limiar e cuja
  entrada imediata é liquidada; recusas continuam olhando (a recusa é conhecida no instante da
  entrada).
- ``recuo``: depois da decisão, espera até ``espera_s`` segundos (sem passar do prazo de compra − 2
  s) o primeiro segundo s em que ``direcao × (preço(s) − preço(decisão)) ≤ −k × ATR``; entra em s +
  2 s. Sem recuo: ``entrar`` (no fim da espera + 2 s) ou ``pular``. Recusa só se o preço correu a
  favor do lado mais que 0,5 × ATR (perseguir). Usa só preços até o instante de cada decisão de
  entrar.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from sinais.backtest.precos import SeriePrecos
from sinais.corretoras.regras import RegraVencimento
from sinais.situacoes.parametros import EXECUCAO
from sinais.situacoes.simulacao import simular_eventos

LIQUIDADAS = ("WIN", "LOSS", "TIE")
PULADO = "PULADO"
LATENCIA_MS = 2000


@dataclass(frozen=True)
class OpcaoRecuo:
    k: float  # 0 = imediata
    espera_s: int = 0
    alternativa: str = "entrar"  # ou "pular"

    @property
    def nome(self) -> str:
        if self.k == 0:
            return "imediata"
        return f"recuo k={self.k} espera={self.espera_s}s {self.alternativa}"


GRADE_RECUO = (
    OpcaoRecuo(0.0),
    *(OpcaoRecuo(k, e, a) for k in (0.25, 0.5) for e in (60, 180) for a in ("entrar", "pular")),
)


def imediata(
    cand: pd.DataFrame, precos: SeriePrecos, regra: RegraVencimento, atr: pd.Series
) -> pd.DataFrame:
    """``cand``: ``decisao``, ``direcao`` (+ quaisquer colunas, preservadas). Uma linha por
    candidato, na mesma ordem, com ``entrada_t``, preços e ``resultado``."""
    if cand.empty:
        return cand.assign(resultado=pd.Series(dtype=object))
    ops = simular_eventos(cand[["decisao", "direcao"]], precos, regra, atr, sem_sobreposicao=False)
    ordem = np.argsort(cand["decisao"].to_numpy(), kind="stable")
    saida = cand.copy()
    for c in ("entrada_t", "preco_entrada", "preco_vencimento", "resultado"):
        origem = ops[c].to_numpy(dtype=object if c == "resultado" else None)
        valores = np.empty(len(cand), dtype=origem.dtype)
        valores[ordem] = origem
        saida[c] = valores
    return saida


def parada_p1(linhas: pd.DataFrame, passa: np.ndarray, simulado: pd.DataFrame) -> pd.DataFrame:
    """``simulado``: resultado de ``imediata`` para ``linhas[passa]`` (mesma ordem). Devolve uma
    operação por slot (a primeira linha liquidada)."""
    sel = simulado[np.isin(simulado["resultado"].to_numpy(), LIQUIDADAS)]
    if sel.empty:
        return sel
    sel = sel.sort_values("decisao", kind="stable")
    return sel.drop_duplicates("slot", keep="first").reset_index(drop=True)


def primeira_por_slot(linhas: pd.DataFrame) -> pd.DataFrame:
    """Primeira linha de cada slot, em ordem de decisão."""
    return (
        linhas.sort_values("decisao", kind="stable")
        .drop_duplicates("slot", keep="first")
        .reset_index(drop=True)
    )


def recuo(
    cand: pd.DataFrame,
    precos: SeriePrecos,
    regra: RegraVencimento,
    atr: np.ndarray,
    opcao: OpcaoRecuo,
    bloco: int = 20_000,
) -> pd.DataFrame:
    """``cand``: ``decisao``, ``direcao``, ``slot``; ``atr`` alinhado a ``cand``."""
    d = cand["decisao"].to_numpy(dtype="int64")
    dirc = cand["direcao"].to_numpy(dtype="int64")
    venc = cand["slot"].to_numpy(dtype="int64")
    prazo = venc - regra.corte_ms - 1
    p_dec = precos.precos_em(d)
    entrada = np.full(len(d), -1, dtype="int64")
    pulado = np.zeros(len(d), dtype=bool)
    if opcao.k == 0:
        from sinais.situacoes.simulacao import deslocamento_entrada

        entrada = d + 1000 * deslocamento_entrada(
            d, EXECUCAO.semente, EXECUCAO.entrada_min_s, EXECUCAO.entrada_max_s
        )
    else:
        ultimo = np.minimum(d + 1000 * opcao.espera_s, prazo - LATENCIA_MS)
        n_seg = np.maximum((ultimo - d) // 1000, 0)
        w = int(n_seg.max()) if len(n_seg) else 0
        for ini in range(0, len(d), bloco):
            fim = min(len(d), ini + bloco)
            passos = np.arange(1, w + 1, dtype="int64")
            ts = d[ini:fim, None] + 1000 * passos[None, :]
            p = precos.precos_em(ts.ravel()).reshape(ts.shape)
            valido = passos[None, :] <= n_seg[ini:fim, None]
            with np.errstate(invalid="ignore"):
                gatilho = (
                    dirc[ini:fim, None] * (p - p_dec[ini:fim, None])
                    <= -opcao.k * atr[ini:fim, None]
                ) & valido
            achou = gatilho.any(axis=1)
            primeiro = np.argmax(gatilho, axis=1)
            s = np.where(achou, ts[np.arange(fim - ini), primeiro], ultimo[ini:fim])
            entrada[ini:fim] = s + LATENCIA_MS
            pulado[ini:fim] = ~achou & (opcao.alternativa == "pular")
    pe = precos.precos_em(entrada)
    pv = precos.precos_em(venc)
    margem = (pv - pe) * dirc
    resultado = np.where(margem > 0, "WIN", np.where(margem < 0, "LOSS", "TIE")).astype(object)
    with np.errstate(invalid="ignore"):
        if opcao.k == 0:
            recusa = np.abs(pe - p_dec) > EXECUCAO.tolerancia_atr * atr
        else:
            recusa = dirc * (pe - p_dec) > EXECUCAO.tolerancia_atr * atr
    resultado[recusa] = "FORA_DA_TOLERANCIA"
    resultado[np.isnan(pe) | np.isnan(pv)] = "SEM_DADO"
    resultado[entrada > prazo] = "FORA_DA_JANELA"
    resultado[pulado] = PULADO
    return cand.assign(
        entrada_t=entrada,
        preco_entrada=pe,
        preco_vencimento=pv,
        resultado=resultado.astype(str),
    )


def valor_esperado(resultado: np.ndarray, payout: float) -> float:
    """Valor esperado por candidato (pulos, recusas e sem dado valem 0; empate devolve)."""
    if len(resultado) == 0:
        return float("nan")
    ganhos = (resultado == "WIN") * payout - (resultado == "LOSS") * 1.0
    return float(np.mean(ganhos))
