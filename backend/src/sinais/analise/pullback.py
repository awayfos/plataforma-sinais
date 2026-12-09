"""Detector de pullback (recuo dentro de uma perna de impulso), determinístico e causal.

Descritivo: mede o recuo e marca onde uma retomada começa. **Não é sinal nem probabilidade**: o
recuo por faixa de Fibonacci e o gatilho são hipóteses a validar (``docs/pesquisa/``), não regras
que provem vantagem.

Definições (todas usam só candles até o último, nunca o futuro):

- **Perna de impulso.** Na janela dos últimos ``janela`` candles, o extremo mais recente é o fim da
  perna (a máxima da janela numa perna de alta; a mínima, numa de baixa). O início é o pivô
  **confirmado** (``analise.estrutura.pivos``, ``k`` candles de cada lado) oposto mais extremo
  anterior ao fim, refinado para o extremo real entre o pivô e o fim. A perna só vale se
  ``tamanho >= min_atr × ATR14`` (no candle do fim): o tamanho é normalizado pela volatilidade.
- **Recuo** (``retracao``): fração da perna devolvida pelo fechamento atual (0 = no extremo, 1 =
  de volta à origem). ``retracao_max`` usa a pior mínima/máxima desde o fim da perna. Se o recuo
  chega a 100%, a perna está invalidada e nada é devolvido.
- **Nível de Fibonacci mais próximo:** 23,6, 38,2, 50, 61,8 ou 78,6% (``analise.fibonacci``).
- **Gatilho de continuação:** o recuo para (``P`` = ponto extremo do recuo, com ``retracao_max``
  ≥ ``retracao_min``), passam-se ao menos ``estagnacao_min`` candles sem novo extremo e um
  fechamento rompe a **microestrutura** do recuo: a máxima (perna de alta) ou mínima (perna de
  baixa) dos ``n_micro`` candles que terminam em ``P``. O primeiro candle assim é o gatilho
  (``estado == "gatilho"`` só nele; depois, ``"retomou"``).

Os parâmetros abaixo são constantes **congeladas** no pré-registro
(``docs/pesquisa/preregistro-pullback-mtf.md``): mudá-las invalida a validação.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd

from sinais.analise.estrutura import pivos
from sinais.analise.indicadores import atr as calcular_atr

FIBONACCI = (0.236, 0.382, 0.5, 0.618, 0.786)
BALDES = ("23.6-38.2", "38.2-50", "50-61.8", "61.8-78.6", "78.6-100")
Estado = Literal["impulso", "em_pullback", "gatilho", "retomou"]


@dataclass(frozen=True)
class ParamPullback:
    k_pivo: int = 3
    janela: int = 96  # candles olhados para trás
    min_atr: float = 3.0  # tamanho mínimo da perna, em ATR14
    retracao_min: float = 0.236  # recuo mínimo (de pico a vale) para existir gatilho
    n_micro: int = 3  # candles que formam a microestrutura do recuo
    estagnacao_min: int = 1  # candles entre o vale do recuo e o candle do gatilho


PARAMETROS_TEMPO: dict[str, ParamPullback] = {
    "1m": ParamPullback(janela=90),
    "5m": ParamPullback(janela=72),
    "15m": ParamPullback(janela=48),
}


@dataclass(frozen=True)
class PullbackDet:
    tempo: str
    direcao: Literal[-1, 1]  # direção do impulso (1 = perna de alta)
    t_inicio: int  # abertura do candle de origem da perna
    t_fim: int  # abertura do candle do extremo da perna
    preco_inicio: float
    preco_fim: float
    tamanho_atr: float
    retracao: float  # fração devolvida pelo fechamento atual
    retracao_max: float  # fração devolvida no pior ponto do recuo
    fib_proxima: float  # 0,236 .. 0,786
    fib_distancia: float  # retracao − fib_proxima (com sinal)
    estado: Estado
    t_gatilho: int | None
    t_vale: int | None  # abertura do candle do ponto extremo do recuo
    balde: str | None  # faixa do recuo máximo (ver ``BALDES``); None sem recuo medido
    rotulo: str

    @property
    def gatilho_agora(self) -> bool:
        return self.estado == "gatilho"


class _Prep:
    """Arrays causais calculados uma vez (linha ``r`` só depende de candles ``<= r``)."""

    def __init__(self, df: pd.DataFrame, p: ParamPullback) -> None:
        self.p = p
        self.t = df.index.to_numpy(dtype="int64")
        self.h = df["h"].to_numpy(dtype="float64")
        self.l = df["l"].to_numpy(dtype="float64")  # noqa: E741
        self.c = df["c"].to_numpy(dtype="float64")
        self.atr = calcular_atr(df, 14).to_numpy(dtype="float64")
        pv = pivos(df, p.k_pivo)
        self.topos = pv["topo"].to_numpy(dtype="float64")
        self.fundos = pv["fundo"].to_numpy(dtype="float64")


def _ultimo_argmax(x: np.ndarray) -> int:
    return len(x) - 1 - int(np.argmax(x[::-1]))


def _ultimo_argmin(x: np.ndarray) -> int:
    return len(x) - 1 - int(np.argmin(x[::-1]))


def _perna(a: _Prep, i: int, sentido: int) -> tuple[int, int] | None:
    """(origem, fim) da perna de ``sentido`` (+1 alta) cujo fim é o extremo da janela, ou None."""
    p = a.p
    lo = max(0, i - p.janela + 1)
    if sentido > 0:
        fim = lo + _ultimo_argmax(a.h[lo : i + 1])
        pivo = a.fundos
        ext_origem = a.l
    else:
        fim = lo + _ultimo_argmin(a.l[lo : i + 1])
        pivo = a.topos
        ext_origem = a.h
    linhas = np.flatnonzero(~np.isnan(pivo[lo + p.k_pivo : i + 1])) + lo + p.k_pivo
    candles = linhas - p.k_pivo  # o pivô é o candle k para trás da linha de confirmação
    candles = candles[(candles >= lo) & (candles < fim)]
    if len(candles) == 0:
        return None
    valores = ext_origem[candles]
    escolhido = int(candles[_ultimo_argmin(valores) if sentido > 0 else _ultimo_argmax(valores)])
    trecho = ext_origem[escolhido : fim + 1]
    origem = escolhido + (_ultimo_argmin(trecho) if sentido > 0 else _ultimo_argmax(trecho))
    if origem >= fim:
        return None
    return origem, fim


def _detectar_em(a: _Prep, i: int, tempo: str) -> PullbackDet | None:
    p = a.p
    if i < 2 * p.k_pivo + 14:
        return None
    candidatas: list[tuple[int, int, int, float]] = []
    for sentido in (1, -1):
        r = _perna(a, i, sentido)
        if r is None:
            continue
        origem, fim = r
        pico = a.h[fim] if sentido > 0 else a.l[fim]
        base = a.l[origem] if sentido > 0 else a.h[origem]
        tamanho = abs(pico - base)
        ref = a.atr[fim]
        if not np.isfinite(ref) or ref <= 0 or tamanho < p.min_atr * ref:
            continue
        candidatas.append((fim, origem, sentido, tamanho / ref))
    if not candidatas:
        return None
    fim, origem, sentido, tam_atr = max(candidatas, key=lambda x: (x[0], x[3]))
    pico = a.h[fim] if sentido > 0 else a.l[fim]
    base = a.l[origem] if sentido > 0 else a.h[origem]
    perna = abs(pico - base)
    if sentido > 0:
        recuo_agora = (pico - a.c[i]) / perna
        vale = fim + 1 + _ultimo_argmin(a.l[fim + 1 : i + 1]) if i > fim else None
        recuo_max = (pico - a.l[vale]) / perna if vale is not None else 0.0
    else:
        recuo_agora = (a.c[i] - pico) / perna
        vale = fim + 1 + _ultimo_argmax(a.h[fim + 1 : i + 1]) if i > fim else None
        recuo_max = (a.h[vale] - pico) / perna if vale is not None else 0.0
    recuo_agora = max(0.0, float(recuo_agora))
    if recuo_max >= 1.0:
        return None  # a origem da perna foi rompida: não há mais pullback desta perna
    prox = min(FIBONACCI, key=lambda f: (abs(recuo_agora - f), f))
    estado: Estado = "impulso"
    t_gat: int | None = None
    if vale is not None and recuo_max > 0:
        estado = "em_pullback"
        if recuo_max >= p.retracao_min:
            ini_micro = max(fim + 1, vale - p.n_micro + 1)
            if sentido > 0:
                micro = float(a.h[ini_micro : vale + 1].max())
                rompe = np.flatnonzero(a.c[vale + 1 + p.estagnacao_min : i + 1] > micro)
            else:
                micro = float(a.l[ini_micro : vale + 1].min())
                rompe = np.flatnonzero(a.c[vale + 1 + p.estagnacao_min : i + 1] < micro)
            if len(rompe):
                j = vale + 1 + p.estagnacao_min + int(rompe[0])
                t_gat = int(a.t[j])
                estado = "gatilho" if j == i else "retomou"
    lado = "alta" if sentido > 0 else "baixa"
    return PullbackDet(
        tempo=tempo,
        direcao=1 if sentido > 0 else -1,
        t_inicio=int(a.t[origem]),
        t_fim=int(a.t[fim]),
        preco_inicio=float(base),
        preco_fim=float(pico),
        tamanho_atr=round(float(tam_atr), 2),
        retracao=round(recuo_agora, 4),
        retracao_max=round(float(recuo_max), 4),
        fib_proxima=prox,
        fib_distancia=round(recuo_agora - prox, 4),
        estado=estado,
        t_gatilho=t_gat,
        t_vale=int(a.t[vale]) if vale is not None else None,
        balde=balde_retracao(recuo_max) if recuo_max >= FIBONACCI[0] else None,
        rotulo=f"pullback {round(recuo_agora * 100)}% de {lado}",
    )


def balde_retracao(recuo: float) -> str:
    """Faixa do recuo (pré-registrada): 23,6–38,2 … 78,6–100 (abaixo de 23,6: sem faixa)."""
    if recuo < FIBONACCI[0]:
        return "<23.6"
    for nome, teto in zip(BALDES, (*FIBONACCI[1:], 1.0), strict=True):
        if recuo < teto:
            return nome
    return BALDES[-1]


def detectar_pullback(
    df: pd.DataFrame, tempo: str, p: ParamPullback | None = None
) -> PullbackDet | None:
    """Pullback vigente no último candle de ``df`` (candles **fechados** do tempo gráfico)."""
    prm = p or PARAMETROS_TEMPO[tempo]
    if len(df) == 0:
        return None
    return _detectar_em(_Prep(df, prm), len(df) - 1, tempo)


def varrer_pullbacks(
    df: pd.DataFrame, tempo: str, p: ParamPullback | None = None, so_gatilhos: bool = True
) -> list[tuple[int, PullbackDet]]:
    """(posição do candle, detecção) para cada candle de ``df``; usa a mesma função do ao vivo, de
    modo que a detecção no candle ``i`` é idêntica à de ``df.iloc[:i+1]`` (sem vazamento)."""
    prm = p or PARAMETROS_TEMPO[tempo]
    a = _Prep(df, prm)
    saida: list[tuple[int, PullbackDet]] = []
    for i in range(len(df)):
        d = _detectar_em(a, i, tempo)
        if d is not None and (not so_gatilhos or d.estado == "gatilho"):
            saida.append((i, d))
    return saida
