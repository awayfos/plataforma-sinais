"""Configuração I: busca aninhada de configurações de indicadores (Emenda 1 do pré-registro).

``sinais_regras`` dá, para cada minuto (decisão ``t + 60 s``), o lado de cada uma das 105 regras (35
regras-base × 3 filtros de regime): +1 compra, −1 venda, 0 nada. Indicadores de 15m e 1 h usam só
blocos **fechados** até a decisão. ``buscar`` (treino) e ``selecionar`` (calibração) escolhem uma
regra por dobra; a nota é só no teste.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from sinais.analise.indicadores import adx, bollinger, ema, macd, rsi
from sinais.backtest.metricas import wilson

MINUTO_MS = 60_000
TOP_TREINO = 5
N_MIN_TREINO = 200
N_MIN_CALIBRACAO = 30


def blocos_fechados(df_1m: pd.DataFrame, minutos: int) -> pd.DataFrame:
    """Candles de ``minutos`` completos, índice = número do bloco (abertura // duração)."""
    dur = minutos * MINUTO_MS
    bloco = df_1m.index.to_numpy(dtype="int64") // dur
    g = df_1m.groupby(bloco)
    q = pd.DataFrame(
        {"o": g["o"].first(), "h": g["h"].max(), "l": g["l"].min(), "c": g["c"].last()}
    )
    return q[g.size() == minutos]


def no_minuto(df_1m: pd.DataFrame, serie_bloco: pd.Series, minutos: int) -> np.ndarray:
    """Valor do último bloco fechado até a decisão de cada minuto."""
    dur = minutos * MINUTO_MS
    decisao = df_1m.index.to_numpy(dtype="int64") + MINUTO_MS
    ultimo = decisao // dur - 1
    return np.asarray(serie_bloco.reindex(ultimo).to_numpy(dtype="float64"))


def _reversao(x: np.ndarray, inf: float, sup: float) -> np.ndarray:
    with np.errstate(invalid="ignore"):
        return np.where(x >= sup, -1, np.where(x <= inf, 1, 0)).astype("int8")


def _sinal(x: np.ndarray) -> np.ndarray:
    return np.nan_to_num(np.sign(x)).astype("int8")


def _divergencia(df_1m: pd.DataFrame, r: np.ndarray, janela: int) -> np.ndarray:
    h = df_1m["h"].to_numpy(dtype="float64")
    lo = df_1m["l"].to_numpy(dtype="float64")
    n = len(h)
    saida = np.zeros(n, dtype="int8")
    if n <= janela:
        return saida
    for x, lado in ((h, -1), (lo, 1)):
        jan = sliding_window_view(x[:-1], janela)  # linha i = x[i .. i+janela-1], antes de i+janela
        t = np.arange(janela, n)
        if lado == -1:
            ext_pos = np.argmax(jan, axis=1)
            novo = x[t] >= jan.max(axis=1)
        else:
            ext_pos = np.argmin(jan, axis=1)
            novo = x[t] <= jan.min(axis=1)
        anterior = t - janela + ext_pos
        with np.errstate(invalid="ignore"):
            diverge = r[t] < r[anterior] if lado == -1 else r[t] > r[anterior]
        saida[t[novo & diverge]] = lado
    return saida


def _base(df_1m: pd.DataFrame) -> dict[str, np.ndarray]:
    c = df_1m["c"]
    q15 = blocos_fechados(df_1m, 15)
    q60 = blocos_fechados(df_1m, 60)
    regras: dict[str, np.ndarray] = {}
    for n in (7, 14, 21):
        r1 = rsi(c, n).to_numpy(dtype="float64")
        r15 = no_minuto(df_1m, rsi(q15["c"], n), 15)
        for inf, sup in ((30, 70), (25, 75), (20, 80)):
            regras[f"rsi{n}_{inf}_{sup}_1m"] = _reversao(r1, inf, sup)
            regras[f"rsi{n}_{inf}_{sup}_15m"] = _reversao(r15, inf, sup)
    for n in (20, 50):
        for k in (2.0, 2.5):
            b1 = bollinger(c, n, k)
            b15 = bollinger(q15["c"], n, k)
            cb15 = no_minuto(df_1m, q15["c"], 15)
            sup15 = no_minuto(df_1m, b15["sup"], 15)
            inf15 = no_minuto(df_1m, b15["inf"], 15)
            cc = c.to_numpy(dtype="float64")
            with np.errstate(invalid="ignore"):
                regras[f"boll{n}_{k}_1m"] = np.where(
                    cc > b1["sup"].to_numpy(), -1, np.where(cc < b1["inf"].to_numpy(), 1, 0)
                ).astype("int8")
                regras[f"boll{n}_{k}_15m"] = np.where(
                    cb15 > sup15, -1, np.where(cb15 < inf15, 1, 0)
                ).astype("int8")
    for q, nome, minutos in ((q15, "15m", 15), (q60, "1h", 60)):
        for rapida, lenta in ((9, 21), (20, 50)):
            dif = ema(q["c"], rapida) - ema(q["c"], lenta)
            regras[f"ema{rapida}_{lenta}_{nome}"] = _sinal(no_minuto(df_1m, dif, minutos))
        regras[f"macd_{nome}"] = _sinal(no_minuto(df_1m, macd(q["c"])["hist"], minutos))
    r14 = rsi(c, 14).to_numpy(dtype="float64")
    for janela in (10, 20, 30):
        regras[f"div_rsi14_{janela}_1m"] = _divergencia(df_1m, r14, janela)
    return regras


def sinais_regras(df_1m: pd.DataFrame) -> pd.DataFrame:
    """105 colunas int8 (regra × filtro), índice = o de ``df_1m``."""
    base = _base(df_1m)
    q15 = blocos_fechados(df_1m, 15)
    a = no_minuto(df_1m, adx(q15)["adx"], 15)
    with np.errstate(invalid="ignore"):
        filtros = {"todos": np.ones(len(a), bool), "adx_ge25": a >= 25, "adx_lt20": a < 20}
    colunas = {
        f"{nome}|{f}": np.where(m, s, 0).astype("int8")
        for nome, s in base.items()
        for f, m in filtros.items()
    }
    return pd.DataFrame(colunas, index=df_1m.index)


@dataclass(frozen=True)
class Avaliacao:
    regra: str
    n: int
    taxa: float
    wilson_inf: float


def avaliar_regras(
    sinais: np.ndarray, nomes: list[str], slot: np.ndarray, alvo: np.ndarray
) -> list[Avaliacao]:
    """``sinais``: (linhas × regras), linhas em ordem de decisão; primeiro sinal por slot; acerto =
    lado igual ao rótulo (empates e sem preço fora)."""
    saida = []
    definido = ~np.isnan(alvo)
    for j, nome in enumerate(nomes):
        s = sinais[:, j]
        m = s != 0
        if not m.any():
            saida.append(Avaliacao(nome, 0, float("nan"), float("nan")))
            continue
        idx = np.flatnonzero(m)
        _, primeiro = np.unique(slot[idx], return_index=True)
        sel = idx[primeiro]
        sel = sel[definido[sel]]
        acertos = int(((s[sel] > 0) == (alvo[sel] == 1)).sum())
        n = len(sel)
        taxa = acertos / n if n else float("nan")
        saida.append(Avaliacao(nome, n, taxa, wilson(acertos, n)[0] if n else float("nan")))
    return saida


def buscar(avaliacoes: list[Avaliacao]) -> list[str]:
    """As ``TOP_TREINO`` regras de maior Wilson inferior com n ≥ ``N_MIN_TREINO`` (treino)."""
    elegiveis = [a for a in avaliacoes if a.n >= N_MIN_TREINO]
    elegiveis.sort(key=lambda a: (-a.wilson_inf, a.regra))
    return [a.regra for a in elegiveis[:TOP_TREINO]]


def selecionar(finalistas: list[str], na_calibracao: list[Avaliacao]) -> str | None:
    """A finalista de maior taxa na calibração com n ≥ ``N_MIN_CALIBRACAO``; senão, a 1ª."""
    if not finalistas:
        return None
    por_nome = {a.regra: a for a in na_calibracao}
    ok = [por_nome[r] for r in finalistas if r in por_nome and por_nome[r].n >= N_MIN_CALIBRACAO]
    if not ok:
        return finalistas[0]
    return max(ok, key=lambda a: (a.taxa, -finalistas.index(a.regra))).regra
