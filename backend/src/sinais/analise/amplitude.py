"""Amplitude esperada do próximo candle (1m, 5m e 15m): **só a magnitude**, nunca a direção.

Para cada tempo ``k`` (1, 5 ou 15 minutos) o modelo estima um intervalo para ``|fechamento −
abertura|`` e para ``máxima − mínima`` do próximo candle, em preço. Não há previsão de sentido,
nem chance de acerto de operação: é uma medida de volatilidade esperada.

Modelo (causal e determinístico; só usa candles de 1m **já fechados**):

1. ``r_t = ln(c_t / c_{t-1})``: retorno de 1m.
2. **Sazonalidade por hora do dia (UTC):** ``s_h = (n_h·m_h/m + K)/(n_h + K)``, em que ``m_h`` é a
   média de ``r²`` na hora ``h``, ``m`` a média geral, ``n_h`` o número de minutos da hora e
   ``K = 120`` o encolhimento para 1. Estimada **só no histórico de treino**.
3. **Volatilidade:** EWMA (λ = 0,94) de ``r_t² / s_{h(t)}``. Em ``t`` usa dados até ``t``.
4. **Escala do candle de ``k`` min:** ``σ_k² = EWMA_t · Σ_{j=1..k} s_{h(t+j)}``.
5. **Quantis:** quantis empíricos (10, 25, 50, 75 e 90%) dos resíduos padronizados
   ``|ln(c/o)| / σ_k`` e ``ln(máx/mín) / σ_k`` dos candles alinhados do histórico de treino, cada
   um com o ``σ_k`` que o modelo teria **antes** de o candle abrir. Intervalo de 50% = [q25, q75];
   de 80% = [q10, q90]; amplitude esperada = mediana (q50). Em preço: ``fechamento · q · σ_k``.
6. **Regime:** percentil da volatilidade atual (EWMA sem sazonalidade) na própria janela:
   ≤ 25 baixa, ≥ 75 alta, senão normal (limiares de exibição, não validados).

Sem 2 dias de histórico (2.880 minutos) ou com menos de 100 candles de treino para o tempo, não há
previsão ("sem dados"). Os parâmetros (λ, K, quantis) são de exibição; a **cobertura ao vivo** diz
se o intervalo de 80% se sustenta (``persistencia/cobertura_amplitude.py``).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd

from sinais.analise.leitura import _decimal
from sinais.api.esquemas import (
    AmplitudeProximoCandle,
    AmplitudeTempo,
    CoberturaAmplitude,
    QuantisAmplitude,
)

MIN_MS = 60_000
HORIZONTES: dict[Literal["1m", "5m", "15m"], int] = {"1m": 1, "5m": 5, "15m": 15}
LAMBDA = 0.94
K_SAZONAL = 120.0
MIN_MINUTOS = 2880
MIN_CANDLES_TREINO = 100
AQUECIMENTO = 300  # minutos iniciais da EWMA descartados
QUANTIS = (0.10, 0.25, 0.50, 0.75, 0.90)
PERCENTIL_BAIXA, PERCENTIL_ALTA = 25.0, 75.0
MIN_AMOSTRAS_COBERTURA = 300
JANELA_COBERTURA_DIAS = 30
AVISO = "Só a magnitude esperada do movimento — não é previsão de sentido nem de resultado"
# Empate próximo (liquidação), em US$: movimento esperado até 2× isso é "pequeno".
LIMIAR_EMPATE: dict[str, float] = {"BTCUSDT": 5.0, "ETHUSDT": 0.5}
PEQUENO_X_LIMIAR = 2.0

Regime = Literal["baixa", "normal", "alta"]


@dataclass(frozen=True)
class Parametros:
    """Parâmetros ajustados no histórico de treino (nunca no que está sendo previsto)."""

    sazonal: np.ndarray  # 24 fatores, um por hora UTC
    z_abs: dict[int, np.ndarray]  # k → quantis de |ln(c/o)| / σ_k
    z_rng: dict[int, np.ndarray]  # k → quantis de ln(máx/mín) / σ_k
    candles_treino: dict[int, int]


@dataclass(frozen=True)
class Previsao:
    tempo: Literal["1m", "5m", "15m"]
    amplitude: tuple[float, ...]  # q10, q25, q50, q75, q90 de |c − o|, em preço
    faixa: tuple[float, ...]  # idem para máxima − mínima
    regime: Regime
    percentil: float


def _hora(idx: np.ndarray) -> np.ndarray:
    return ((idx // 3_600_000) % 24).astype("int64")


def _sazonalidade(r2: np.ndarray, hora: np.ndarray) -> np.ndarray:
    s = np.ones(24)
    media = float(np.mean(r2)) if len(r2) else 0.0
    if media <= 0 or not np.isfinite(media):
        return s
    for h in range(24):
        sel = hora == h
        n = int(sel.sum())
        if n:
            bruto = float(np.mean(r2[sel])) / media
            s[h] = (n * bruto + K_SAZONAL) / (n + K_SAZONAL)
    return s


def _ewma(r: np.ndarray, hora_r: np.ndarray, s: np.ndarray) -> np.ndarray:
    u = (r * r) / s[hora_r]
    return np.asarray(pd.Series(u).ewm(alpha=1 - LAMBDA, adjust=False).mean(), dtype="float64")


def _retornos(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    idx = df.index.to_numpy(dtype="int64")
    c = df["c"].to_numpy(dtype="float64")
    return idx, c, np.diff(np.log(c))


def _residuos(
    df: pd.DataFrame, k: int, s: np.ndarray, ew: np.ndarray, desde: int = 0
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(linhas de abertura, z de |c−o|, z de máx−mín) dos candles de ``k`` min alinhados e
    contíguos de ``df`` a partir da linha ``desde``. ``σ_k`` de cada um usa só a EWMA até o
    minuto anterior à abertura."""
    idx = df.index.to_numpy(dtype="int64")
    n = len(df)
    o = df["o"].to_numpy(dtype="float64")
    c = df["c"].to_numpy(dtype="float64")
    hora = _hora(idx)
    soma = np.concatenate([[0.0], np.cumsum(s[hora])])
    linhas = np.arange(n)
    fim = np.minimum(linhas + k - 1, n - 1)
    anterior = np.maximum(linhas - 1, 0)
    valido = (
        (idx % (k * MIN_MS) == 0)
        & (linhas + k - 1 < n)
        & (idx[fim] - idx == (k - 1) * MIN_MS)
        & (idx - idx[anterior] == MIN_MS)
        & (linhas >= max(AQUECIMENTO, desde, 2))
    )
    i = linhas[valido]
    if len(i) == 0:
        vazio = np.array([])
        return i, vazio, vazio
    var = ew[i - 2] * (soma[i + k] - soma[i])
    h_max = pd.Series(df["h"].to_numpy(dtype="float64")).rolling(k).max().to_numpy()
    l_min = pd.Series(df["l"].to_numpy(dtype="float64")).rolling(k).min().to_numpy()
    sigma = np.sqrt(var)
    ok = np.isfinite(sigma) & (sigma > 0)
    i, sigma = i[ok], sigma[ok]
    z_abs = np.abs(np.log(c[i + k - 1] / o[i])) / sigma
    z_rng = np.log(h_max[i + k - 1] / l_min[i + k - 1]) / sigma
    return i, z_abs, z_rng


def ajustar(df: pd.DataFrame) -> Parametros | None:
    """Ajusta sazonalidade e quantis no histórico ``df`` (candles de 1m fechados)."""
    if len(df) < MIN_MINUTOS:
        return None
    idx, _, r = _retornos(df)
    hora_r = _hora(idx)[1:]
    s = _sazonalidade(r * r, hora_r)
    ew = _ewma(r, hora_r, s)
    z_abs: dict[int, np.ndarray] = {}
    z_rng: dict[int, np.ndarray] = {}
    n_treino: dict[int, int] = {}
    for k in HORIZONTES.values():
        _, za, zr = _residuos(df, k, s, ew)
        if len(za) < MIN_CANDLES_TREINO:
            return None
        z_abs[k] = np.quantile(za, QUANTIS)
        z_rng[k] = np.quantile(zr, QUANTIS)
        n_treino[k] = len(za)
    return Parametros(s, z_abs, z_rng, n_treino)


def prever(df: pd.DataFrame, parametros: Parametros | None = None) -> list[Previsao] | None:
    """Previsão para o candle que abre no minuto seguinte ao último de ``df``. ``parametros``
    ajustados antes (treino) ou, sem eles, ajustados na própria janela ``df``."""
    p = parametros or ajustar(df)
    if p is None or len(df) < MIN_MINUTOS:
        return None
    idx, c, r = _retornos(df)
    hora_r = _hora(idx)[1:]
    ew = _ewma(r, hora_r, p.sazonal)
    atual = float(ew[-1])
    if not np.isfinite(atual) or atual <= 0:
        return None
    sig = np.sqrt(ew[AQUECIMENTO:])
    percentil = float(100.0 * np.mean(sig <= np.sqrt(atual))) if len(sig) else 50.0
    regime: Regime = (
        "baixa"
        if percentil <= PERCENTIL_BAIXA
        else "alta"
        if percentil >= PERCENTIL_ALTA
        else "normal"
    )
    saida: list[Previsao] = []
    for tempo, k in HORIZONTES.items():
        horas = _hora(idx[-1] + MIN_MS * np.arange(1, k + 1))
        sigma_k = float(np.sqrt(atual * np.sum(p.sazonal[horas])))
        preco = float(c[-1])
        saida.append(
            Previsao(
                tempo=tempo,
                amplitude=tuple(float(preco * q * sigma_k) for q in p.z_abs[k]),
                faixa=tuple(float(preco * q * sigma_k) for q in p.z_rng[k]),
                regime=regime,
                percentil=round(percentil, 1),
            )
        )
    return saida


def cobertura_walk_forward(
    df: pd.DataFrame, tempo: Literal["1m", "5m", "15m"], fracao_treino: float = 0.5
) -> dict[str, float]:
    """Calibração offline: ajusta no começo de ``df`` e mede, no resto, a fração de candles cuja
    amplitude (e cuja faixa) caiu no intervalo de 80%. A EWMA avança só com dados passados."""
    corte = int(len(df) * fracao_treino)
    p = ajustar(df.iloc[:corte])
    if p is None:
        return {"n": 0.0, "amplitude_80": float("nan"), "faixa_80": float("nan")}
    k = HORIZONTES[tempo]
    idx, _, r = _retornos(df)
    ew = _ewma(r, _hora(idx)[1:], p.sazonal)
    _, za, zr = _residuos(df, k, p.sazonal, ew, desde=corte)
    if len(za) == 0:
        return {"n": 0.0, "amplitude_80": float("nan"), "faixa_80": float("nan")}
    dentro_a = (za >= p.z_abs[k][0]) & (za <= p.z_abs[k][-1])
    dentro_r = (zr >= p.z_rng[k][0]) & (zr <= p.z_rng[k][-1])
    return {
        "n": float(len(za)),
        "amplitude_80": float(dentro_a.mean()),
        "faixa_80": float(dentro_r.mean()),
    }


# --------------------------------------------------------------------- API
def _fmt_valor(x: float) -> str:
    casas = 0 if x >= 10 else 1 if x >= 1 else 2
    return _decimal(x, casas)


def _quantis(q: tuple[float, ...], casas: int) -> QuantisAmplitude:
    r = [round(max(0.0, v), casas) for v in q]
    return QuantisAmplitude(q10=r[0], q25=r[1], q50=r[2], q75=r[3], q90=r[4])


def _cobertura(n: int, ok: int, n_faixa: int, ok_faixa: int) -> CoberturaAmplitude:
    calibrado = n >= MIN_AMOSTRAS_COBERTURA
    acerto = ok / n if n > 0 else None
    texto = (
        f"intervalo de 80% acertou {round(100 * ok / n)}% ({JANELA_COBERTURA_DIAS}d)"
        if calibrado
        else f"calibrando (n<{MIN_AMOSTRAS_COBERTURA})"
    )
    return CoberturaAmplitude(
        amostras=n,
        acerto=None if acerto is None else round(acerto, 3),
        acerto_faixa=round(ok_faixa / n_faixa, 3) if n_faixa > 0 else None,
        calibrado=calibrado,
        janela_dias=JANELA_COBERTURA_DIAS,
        minimo_amostras=MIN_AMOSTRAS_COBERTURA,
        texto=texto,
    )


def construir_amplitude(
    df: pd.DataFrame,
    simbolo: str,
    casas: int = 2,
    cobertura: Mapping[str, tuple[int, int]] | None = None,
) -> AmplitudeProximoCandle | None:
    """Bloco ``Analise.amplitude``. ``cobertura``: ``"5m:abs"``/``"5m:rng"`` → (amostras, acertos)
    dos últimos 30 dias (``RastreadorAmplitude``); ausente = 0 amostras ("calibrando")."""
    previsoes = prever(df)
    if previsoes is None:
        return None
    cob = cobertura or {}
    itens: list[AmplitudeTempo] = []
    for pv in previsoes:
        n, ok = cob.get(f"{pv.tempo}:abs", (0, 0))
        n_r, ok_r = cob.get(f"{pv.tempo}:rng", (0, 0))
        c = _cobertura(n, ok, n_r, ok_r)
        q = _quantis(pv.amplitude, casas)
        texto = (
            f"Próximo candle ({pv.tempo}): amplitude esperada ±US$ {_fmt_valor(q.q50)}"
            f" · volatilidade {pv.regime} · {c.texto}"
        )
        itens.append(
            AmplitudeTempo(
                tempo=pv.tempo,
                amplitude=q,
                faixa=_quantis(pv.faixa, casas),
                regime=pv.regime,
                percentil_volatilidade=pv.percentil,
                cobertura=c,
                texto=texto,
            )
        )
    return AmplitudeProximoCandle(
        itens=itens, limiar_empate=LIMIAR_EMPATE.get(simbolo), aviso=AVISO
    )


def movimento_pequeno(amplitude: AmplitudeProximoCandle | None) -> bool:
    """O movimento esperado de 5m (mediana) é pequeno perto do empate próximo do ativo?"""
    if amplitude is None or amplitude.limiar_empate is None:
        return False
    item = next((i for i in amplitude.itens if i.tempo == "5m"), None)
    return item is not None and item.amplitude.q50 <= PEQUENO_X_LIMIAR * amplitude.limiar_empate
