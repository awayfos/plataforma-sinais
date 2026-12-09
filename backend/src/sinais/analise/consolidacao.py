"""Detector de consolidação (caixa lateral), determinístico e causal.

Descritivo, **não é sinal**. Definições (só candles até o último):

- **Caixa:** o maior trecho de ``min_candles`` a ``janela`` candles terminado no candle ``j`` cuja
  altura (máxima − mínima) é ``<= largura_max_atr × ATR14`` em ``j``. ``topo`` e ``base`` são a
  máxima e a mínima do trecho.
- **Toques:** candles (separados por ao menos 2 candles) cuja máxima chega a ``tol_toque`` da
  altura do topo, ou cuja mínima chega à base. Exigem-se ``toques_min`` em cada lado.
- **Contração:** ``contracao_atr`` = ATR14 no fim da caixa ÷ ATR14 no candle anterior ao início
  (< 1 = a volatilidade encolheu); ``bb_percentil`` = posição da largura das Bandas de Bollinger
  entre as últimas 100 larguras (0 = a mais estreita). ``comprimida`` = ``contracao_atr <
  contracao_max`` (parâmetro pré-registrado).
- **Rompimento:** o primeiro fechamento fora da caixa, no candle logo após o fim dela. A detecção
  vale por ``validade_rompimento`` candles; ``rompimento_fresco`` só no candle do rompimento.
  Nenhuma regra aqui afirma que o rompimento continua: isso é hipótese H3 do pré-registro.

Os parâmetros são **congelados** em ``docs/pesquisa/preregistro-pullback-mtf.md``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd

from sinais.analise.indicadores import atr as calcular_atr
from sinais.analise.indicadores import bollinger


@dataclass(frozen=True)
class ParamConsolidacao:
    min_candles: int = 12
    janela: int = 48
    largura_max_atr: float = 4.0
    toques_min: int = 2
    tol_toque: float = 0.15  # fração da altura da caixa
    contracao_max: float = 0.8  # ATR no fim ÷ ATR antes < isto = comprimida
    validade_rompimento: int = 3  # candles (o do rompimento + 2)


@dataclass(frozen=True)
class ConsolidacaoDet:
    tempo: str
    topo: float
    base: float
    t_inicio: int
    t_fim: int  # abertura do último candle dentro da caixa
    duracao: int  # candles na caixa
    largura_atr: float
    toques_topo: int
    toques_base: int
    contracao_atr: float
    bb_percentil: float | None
    comprimida: bool
    status: Literal["ativa", "rompida"]
    rompimento: Literal[-1, 0, 1]
    t_rompimento: int | None
    rompimento_fresco: bool
    posicao: float  # onde o fechamento está na caixa (0 = base, 1 = topo; fora: limitado a 0..1)


class _Prep:
    def __init__(self, df: pd.DataFrame, p: ParamConsolidacao) -> None:
        self.p = p
        self.t = df.index.to_numpy(dtype="int64")
        self.h = df["h"].to_numpy(dtype="float64")
        self.l = df["l"].to_numpy(dtype="float64")  # noqa: E741
        self.c = df["c"].to_numpy(dtype="float64")
        self.atr = calcular_atr(df, 14).to_numpy(dtype="float64")
        self.bb = bollinger(df["c"])["largura"].to_numpy(dtype="float64")


def _caixa_ate(a: _Prep, j: int) -> tuple[int, float, float] | None:
    """(início, topo, base) da maior caixa terminada em ``j`` com altura e toques exigidos.

    A altura só cresce ao recuar o início (busca binária); depois avança o início até haver os
    toques."""
    p = a.p
    ref = a.atr[j]
    if j < 0 or not np.isfinite(ref) or ref <= 0:
        return None
    limite = p.largura_max_atr * ref
    menor = max(0, j - p.janela + 1)
    if j - menor + 1 < p.min_candles:
        return None
    maior_ini = j - p.min_candles + 1  # menor trecho aceito

    def altura(s: int) -> float:
        return float(a.h[s : j + 1].max() - a.l[s : j + 1].min())

    if altura(maior_ini) > limite:
        return None
    lo, hi = menor, maior_ini  # o início válido mais antigo está em [lo, hi]
    while lo < hi:
        meio = (lo + hi) // 2
        if altura(meio) <= limite:
            hi = meio
        else:
            lo = meio + 1
    # do início mais antigo em diante, o primeiro trecho que já tem os toques exigidos
    for s in range(lo, maior_ini + 1):
        topo, base = float(a.h[s : j + 1].max()), float(a.l[s : j + 1].min())
        tol = p.tol_toque * (topo - base)
        if (
            _toques(a.h[s : j + 1], topo, tol, 1) >= p.toques_min
            and _toques(a.l[s : j + 1], base, tol, -1) >= p.toques_min
        ):
            return s, topo, base
    return None


def _toques(x: np.ndarray, alvo: float, tol: float, lado: int) -> int:
    perto = np.flatnonzero(x >= alvo - tol) if lado > 0 else np.flatnonzero(x <= alvo + tol)
    n, ultimo = 0, -10
    for k in perto:
        if k - ultimo > 2:
            n += 1
        ultimo = int(k)
    return n


def _montar(
    a: _Prep, tempo: str, i: int, j: int, s: int, topo: float, base: float, b: int | None
) -> ConsolidacaoDet | None:
    p = a.p
    altura = topo - base
    tol = p.tol_toque * altura
    tt = _toques(a.h[s : j + 1], topo, tol, 1)
    tb = _toques(a.l[s : j + 1], base, tol, -1)
    if tt < p.toques_min or tb < p.toques_min:
        return None
    antes = a.atr[s - 1] if s > 0 else np.nan
    contracao = float(a.atr[j] / antes) if np.isfinite(antes) and antes > 0 else float("nan")
    janela_bb = a.bb[max(0, j - 99) : j + 1]
    janela_bb = janela_bb[np.isfinite(janela_bb)]
    pct = float((janela_bb <= a.bb[j]).mean()) if len(janela_bb) >= 20 else None
    ro: Literal[-1, 0, 1] = 0
    if b is not None:
        ro = 1 if a.c[b] > topo else -1
    pos = (a.c[i] - base) / altura if altura > 0 else 0.5
    return ConsolidacaoDet(
        tempo=tempo,
        topo=topo,
        base=base,
        t_inicio=int(a.t[s]),
        t_fim=int(a.t[j]),
        duracao=j - s + 1,
        largura_atr=round(altura / float(a.atr[j]), 2),
        toques_topo=tt,
        toques_base=tb,
        contracao_atr=round(contracao, 3) if np.isfinite(contracao) else float("nan"),
        bb_percentil=None if pct is None else round(pct, 3),
        comprimida=bool(np.isfinite(contracao) and contracao < p.contracao_max),
        status="rompida" if b is not None else "ativa",
        rompimento=ro,
        t_rompimento=int(a.t[b]) if b is not None else None,
        rompimento_fresco=b == i,
        posicao=round(float(min(1.0, max(0.0, pos))), 3),
    )


def _detectar_em(a: _Prep, i: int, tempo: str) -> ConsolidacaoDet | None:
    p = a.p
    # 1) rompimento: caixa que terminou em j e cujo candle seguinte fechou fora dela
    for e in range(1, p.validade_rompimento + 1):
        j = i - e
        caixa = _caixa_ate(a, j)
        if caixa is None:
            continue
        s, topo, base = caixa
        b = j + 1
        if a.c[b] > topo or a.c[b] < base:
            det = _montar(a, tempo, i, j, s, topo, base, b)
            if det is not None:
                return det
    # 2) caixa ainda ativa (inclui o último candle)
    caixa = _caixa_ate(a, i)
    if caixa is None:
        return None
    s, topo, base = caixa
    return _montar(a, tempo, i, i, s, topo, base, None)


def detectar_consolidacao(
    df: pd.DataFrame, tempo: str, p: ParamConsolidacao | None = None
) -> ConsolidacaoDet | None:
    """Consolidação vigente (ou rompida há até ``validade_rompimento`` candles) no último candle
    de ``df`` (candles fechados do tempo gráfico)."""
    if len(df) == 0:
        return None
    return _detectar_em(_Prep(df, p or ParamConsolidacao()), len(df) - 1, tempo)


def varrer_rompimentos(
    df: pd.DataFrame, tempo: str, p: ParamConsolidacao | None = None
) -> list[tuple[int, ConsolidacaoDet]]:
    """(posição, detecção) dos candles em que um rompimento **acabou de ocorrer**. Mesma função
    do ao vivo: a detecção em ``i`` é idêntica à de ``df.iloc[:i+1]``."""
    a = _Prep(df, p or ParamConsolidacao())
    saida = []
    for i in range(len(df)):
        d = _detectar_em(a, i, tempo)
        if d is not None and d.rompimento_fresco:
            saida.append((i, d))
    return saida
