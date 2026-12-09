"""Contexto de tempos gráficos maiores (4h e 1D): viés descritivo e alinhamento.

Não é probabilidade nem sinal: resume para onde a estrutura e as médias do 4h e do 1D apontam, para
que a leitura dos tempos menores seja vista **de cima para baixo** (4h/1D → 1h/15m → 5m/1m).

Viés de um tempo (soma de três votos de -1, 0 e +1; ≥ 2 = alta, ≤ -2 = baixa, senão neutro):

- **estrutura:** sinal da tendência HH/HL ou LH/LL (``analise.estrutura``, pivôs com k = 2);
- **médias:** fechamento > EMA rápida > EMA lenta (+1) ou o inverso (-1);
- **inclinação:** variação da EMA rápida em 5 candles ÷ ATR14, acima de 0,3 em módulo.

Contexto maior: 4h pesa 0,6 e 1D pesa 0,4 (entre os disponíveis, renormalizados); |pontuação| ≥ 0,5
define a direção. Tempos sem candles suficientes ficam de fora ("sem dados"), nunca viram neutro.
Os pesos e limiares são **de exibição, não validados**: a hipótese H2 do pré-registro testa se o
alinhamento muda o resultado.

Causal: só períodos já fechados (``abertura + duração <= agora``).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd

from sinais.analise.estrutura import estrutura
from sinais.analise.indicadores import atr as calcular_atr
from sinais.analise.indicadores import ema
from sinais.core.dominio import TempoGrafico

Vies = Literal["alta", "baixa", "neutro", "sem_dados"]
Alinhamento = Literal["a_favor", "contra", "neutro"]

# tempo → (EMA rápida, EMA lenta, mínimo de candles fechados)
PARAMETROS: dict[str, tuple[int, int, int]] = {"4h": (20, 50, 60), "1d": (8, 21, 25)}
PESOS: dict[str, float] = {"4h": 0.6, "1d": 0.4}
_TEMPO: dict[str, TempoGrafico] = {"4h": TempoGrafico.H4, "1d": TempoGrafico.D1}
LIMIAR_INCLINACAO_ATR = 0.3
CANDLES_INCLINACAO = 5
LIMIAR_CONTEXTO = 0.5


@dataclass(frozen=True)
class ViesTempo:
    tempo: str
    vies: Literal[-1, 0, 1] | None  # None = candles insuficientes
    estrutura: int
    medias: int
    inclinacao_atr: float
    candles: int


@dataclass(frozen=True)
class ContextoMaiorDet:
    vies: Vies
    pontuacao: float
    h4: ViesTempo | None
    d1: ViesTempo | None
    incompleto: bool = False  # há lacuna (período faltando) nos candles usados


def _sinal(x: float) -> int:
    return 1 if x > 0 else -1 if x < 0 else 0


def vies_do_tempo(df: pd.DataFrame, tempo: str) -> ViesTempo:
    """Viés do tempo ``tempo`` ("4h" ou "1d") sobre candles **fechados** em ``df``."""
    rapida, lenta, minimo = PARAMETROS[tempo]
    n = len(df)
    if n < minimo:
        return ViesTempo(tempo, None, 0, 0, 0.0, n)
    c = df["c"]
    est = int(estrutura(df, 2)["tendencia"].iloc[-1])
    e1, e2 = ema(c, rapida), ema(c, lenta)
    ultimo = float(c.iloc[-1])
    if ultimo > e1.iloc[-1] > e2.iloc[-1]:
        med = 1
    elif ultimo < e1.iloc[-1] < e2.iloc[-1]:
        med = -1
    else:
        med = 0
    a = float(calcular_atr(df, 14).iloc[-1])
    delta = float(e1.iloc[-1] - e1.iloc[-1 - CANDLES_INCLINACAO])
    incl = delta / a if np.isfinite(a) and a > 0 else 0.0
    voto_incl = _sinal(incl) if abs(incl) >= LIMIAR_INCLINACAO_ATR else 0
    soma = est + med + voto_incl
    vies: Literal[-1, 0, 1] = 1 if soma >= 2 else -1 if soma <= -2 else 0
    return ViesTempo(tempo, vies, est, med, round(incl, 2), n)


def _fechados(df: pd.DataFrame, tempo: str, agora: int | None) -> pd.DataFrame:
    if agora is None:
        return df
    dur = _TEMPO[tempo].duracao_ms
    return df[df.index.to_numpy(dtype="int64") + dur <= agora]


def _tem_lacuna(df: pd.DataFrame, tempo: str) -> bool:
    """Período faltando entre os candles usados no viés (os últimos ``minimo`` ou mais)."""
    if len(df) < 2:
        return False
    cauda = df.index.to_numpy(dtype="int64")[-120:]
    return bool((np.diff(cauda) > _TEMPO[tempo].duracao_ms).any())


def contexto_maior(
    agregados: Mapping[str, pd.DataFrame],
    df_1m: pd.DataFrame | None = None,
    agora: int | None = None,
) -> ContextoMaiorDet:
    """Contexto 4h/1D. ``agregados``: quadros já agregados por tempo (ex.: dos agregados
    contínuos do TimescaleDB); o que faltar é agregado de ``df_1m`` (só blocos completos)."""
    from sinais.features.snapshot import agregar_quadro

    resultado: dict[str, ViesTempo] = {}
    incompleto = False
    for tempo in ("4h", "1d"):
        quadro_ = agregados.get(tempo)
        if quadro_ is None and df_1m is not None and len(df_1m):
            quadro_ = agregar_quadro(df_1m, _TEMPO[tempo])
        if quadro_ is None or len(quadro_) == 0:
            continue
        fechados = _fechados(quadro_, tempo, agora)
        incompleto = incompleto or _tem_lacuna(fechados, tempo)
        resultado[tempo] = vies_do_tempo(fechados, tempo)
    h4, d1 = resultado.get("4h"), resultado.get("1d")
    vies, pont = combinar_votos(h4.vies if h4 else None, d1.vies if d1 else None)
    return ContextoMaiorDet(vies, pont, h4, d1, incompleto)


def combinar_votos(v4: int | None, v1d: int | None) -> tuple[Vies, float]:
    """Combina os vieses do 4h e do 1D (``None`` = sem dados) em (viés, pontuação -1..1)."""
    votos = {t: v for t, v in (("4h", v4), ("1d", v1d)) if v is not None}
    if not votos:
        return "sem_dados", 0.0
    pont = sum(PESOS[t] * v for t, v in votos.items()) / sum(PESOS[t] for t in votos)
    vies: Vies = "neutro"
    if pont >= LIMIAR_CONTEXTO:
        vies = "alta"
    elif pont <= -LIMIAR_CONTEXTO:
        vies = "baixa"
    return vies, round(pont, 2)


def alinhamento_de(direcao: int, vies: Vies) -> Alinhamento | None:
    """Direção (+1 compra/alta, -1 venda/baixa) em relação ao viés 4h/1D; None sem dados."""
    if vies == "sem_dados":
        return None
    if direcao == 0 or vies == "neutro":
        return "neutro"
    return "a_favor" if (direcao > 0) == (vies == "alta") else "contra"
