"""Conjunto ``fs-3``: derivativos (USD-M) e sessões, por minuto de decisão (Fase 6d).

A linha do minuto ``t`` (abertura do candle de 1m) vale para a decisão ``D = t + 60 s`` e só usa o
que estava **disponível** em ``D`` (``disponibilidade``):

- klines de futuros e do índice de prêmio: velas com abertura ≤ ``t`` (fechadas em ``D``);
- funding: liquidações com ``calc_time`` ≤ ``D``; o próximo funding = último + intervalo;
- metrics (5 min): só a partir de ``create_time`` + ``ATRASO_METRICS_MS`` (5 min + 1 s). O arquivo
  não diz se o carimbo é início ou fim do período; o atraso cobre o pior caso;
- livro (bookDepth): último instantâneo com ``timestamp`` ≤ ``D``, descartado se tiver mais de 5
  min.

Todas as janelas olham só para trás. Colunas com prefixo ``d_`` (derivativos) e ``cal_`` (sessões).
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

FEATURE_SET_VERSION_FS3 = "fs-3"
MINUTO_MS = 60_000
CINCO_MIN_MS = 5 * MINUTO_MS
# estrito: o carimbo c só vale para decisões depois de c + 5 min (5 min + 1 s, revisão do PR #22)
ATRASO_METRICS_MS = CINCO_MIN_MS + 1000
LIVRO_VALIDADE_MS = 5 * MINUTO_MS


@dataclass(frozen=True)
class FontesDerivativos:
    futuros: pd.DataFrame | None = None  # klines 1m: o h l c v vb n
    premio: pd.DataFrame | None = None  # premiumIndexKlines 1m
    funding: pd.DataFrame | None = None  # taxa, intervalo_h; índice calc_time
    metrics: pd.DataFrame | None = None  # índice create_time
    livro: pd.DataFrame | None = None  # b1 b2 b5 a1 a2 a5; índice timestamp


def disponibilidade(fontes: FontesDerivativos, decisao: int) -> FontesDerivativos:
    """As fontes como estavam no instante ``decisao`` (usado pelos testes de causalidade)."""

    def ate(df: pd.DataFrame | None, limite: int) -> pd.DataFrame | None:
        return None if df is None else df[df.index.to_numpy(dtype="int64") <= limite]

    return replace(
        fontes,
        futuros=ate(fontes.futuros, decisao - MINUTO_MS),
        premio=ate(fontes.premio, decisao - MINUTO_MS),
        funding=ate(fontes.funding, decisao),
        metrics=ate(fontes.metrics, decisao - ATRASO_METRICS_MS),
        livro=ate(fontes.livro, decisao),
    )


def tem_linha_metrics(fontes: FontesDerivativos, decisao: int) -> bool:
    """Existe a linha de métricas exata (``gu``) que ``montar_fs3`` usará na decisão? A grade é a
    mesma de ``_metrics``: carimbo arredondado a 5 min, usável a partir de ``carimbo + atraso``."""
    m = fontes.metrics
    if m is None or m.empty:
        return False
    alvo = decisao - ATRASO_METRICS_MS
    gu = alvo - alvo % CINCO_MIN_MS
    t = m.index.to_numpy(dtype="int64")
    return bool(((t - t % CINCO_MIN_MS) == gu).any())


def _soma(x: pd.Series, k: int) -> pd.Series:
    return x.rolling(k, min_periods=k).sum()


def _z(x: pd.Series, k: int) -> pd.Series:
    media = x.rolling(k, min_periods=max(2, k // 2)).mean()
    dp = x.rolling(k, min_periods=max(2, k // 2)).std()
    return (x - media) / dp.where(dp > 0)


def _razao(a: pd.Series, b: pd.Series) -> pd.Series:
    return a / b.where(b > 0)


def _ultimo_ate(tempos: np.ndarray, alvos: np.ndarray) -> np.ndarray:
    """Posição do último tempo ≤ alvo (−1 se nenhum)."""
    return np.searchsorted(tempos, alvos, side="right") - 1


def _futuros(idx: pd.Index, spot: pd.DataFrame, fut: pd.DataFrame | None) -> dict[str, pd.Series]:
    if fut is None:
        return {}
    f = fut.reindex(idx)
    c = spot["c"]
    base = np.log(_razao(f["c"], c))
    return {
        "d_taxa_compra_fut_1": _razao(f["vb"], f["v"]),
        "d_taxa_compra_fut_5": _razao(_soma(f["vb"], 5), _soma(f["v"], 5)),
        "d_taxa_compra_fut_15": _razao(_soma(f["vb"], 15), _soma(f["v"], 15)),
        "d_vol_fut_spot_15": np.log(_razao(_soma(f["v"], 15), _soma(spot["v"], 15))),
        "d_base": base,
        "d_base_var_15": base - base.shift(15),
        "d_base_z_60": _z(base, 60),
        "d_ret_fut_menos_spot_5": np.log(_razao(f["c"], f["c"].shift(5)))
        - np.log(_razao(c, c.shift(5))),
    }


def _premio(idx: pd.Index, premio: pd.DataFrame | None) -> dict[str, pd.Series]:
    if premio is None:
        return {}
    p = premio["c"].reindex(idx)
    return {
        "d_premio": p,
        "d_premio_med_60": p.rolling(60, min_periods=30).mean(),
        "d_premio_z_1440": _z(p, 1440),
        "d_premio_var_15": p - p.shift(15),
        "d_premio_var_60": p - p.shift(60),
    }


def _funding(decisao: np.ndarray, funding: pd.DataFrame | None) -> dict[str, np.ndarray]:
    if funding is None or funding.empty:
        return {}
    t = funding.index.to_numpy(dtype="int64")
    i = _ultimo_ate(t, decisao)
    ok = i >= 0
    j = np.clip(i, 0, None)
    taxa = np.where(ok, funding["taxa"].to_numpy()[j], np.nan)
    prox = t[j] + funding["intervalo_h"].to_numpy()[j] * 3_600_000
    return {
        "d_funding_ultimo": taxa,
        "d_min_ate_funding": np.where(ok, (prox - decisao) / MINUTO_MS, np.nan),
    }


def _grade_metrics(metrics: pd.DataFrame) -> pd.DataFrame:
    """Metrics numa grade regular de 5 min (carimbo arredondado para baixo); buracos = NaN."""
    t = metrics.index.to_numpy(dtype="int64")
    g = t - t % CINCO_MIN_MS
    m = metrics.copy()
    m.index = pd.Index(g)
    m = m[~m.index.duplicated(keep="last")]
    if m.empty:
        return m
    grade = np.arange(int(m.index[0]), int(m.index[-1]) + 1, CINCO_MIN_MS)
    return m.reindex(grade)


def _metrics(
    decisao: np.ndarray, spot: pd.DataFrame, metrics: pd.DataFrame | None, atraso_ms: int
) -> dict[str, np.ndarray]:
    if metrics is None or metrics.empty:
        return {}
    m = _grade_metrics(metrics)
    loi = np.log(m["oi"].where(m["oi"] > 0))
    serie = {
        "d_oi_var_5": loi - loi.shift(1),
        "d_oi_var_15": loi - loi.shift(3),
        "d_oi_var_60": loi - loi.shift(12),
        "d_oi_z_1440": _z(loi, 288),
        "d_ls_top": np.log(m["ls_top_pos"].where(m["ls_top_pos"] > 0)),
        "d_ls_contas": np.log(m["ls_contas"].where(m["ls_contas"] > 0)),
        "d_taker_ls": np.log(m["taker_ls"].where(m["taker_ls"] > 0)),
    }
    serie["d_ls_var_60"] = serie["d_ls_contas"] - serie["d_ls_contas"].shift(12)
    # proxy de liquidação: queda de OI no intervalo × sinal do retorno do spot no mesmo intervalo
    # (preço no carimbo g = fechamento do candle que termina em g)
    fecha = pd.Series(spot["c"].to_numpy(), index=spot.index.to_numpy(dtype="int64") + MINUTO_MS)
    g = m.index.to_numpy(dtype="int64")
    p_g = fecha.reindex(g).to_numpy()
    p_ant = fecha.reindex(g - CINCO_MIN_MS).to_numpy()
    ret = np.sign(np.log(p_g / p_ant))
    serie["d_liq_5"] = np.minimum(serie["d_oi_var_5"], 0.0) * ret
    quadro = pd.DataFrame(serie)
    # carimbo utilizável: g + atraso ≤ decisão
    alvo = decisao - atraso_ms
    gu = alvo - alvo % CINCO_MIN_MS
    valores = quadro.reindex(gu)
    return {k: valores[k].to_numpy(dtype="float64") for k in quadro.columns}


def _livro(decisao: np.ndarray, livro: pd.DataFrame | None) -> dict[str, np.ndarray]:
    if livro is None or livro.empty:
        return {}
    t = livro.index.to_numpy(dtype="int64")

    def desb(alvos: np.ndarray, k: int) -> np.ndarray:
        i = _ultimo_ate(t, alvos)
        j = np.clip(i, 0, None)
        b = livro[f"b{k}"].to_numpy()[j]
        a = livro[f"a{k}"].to_numpy()[j]
        ok = (i >= 0) & (alvos - t[j] <= LIVRO_VALIDADE_MS) & ((a + b) > 0)
        return np.where(ok, (b - a) / np.where(ok, a + b, 1.0), np.nan)

    saida = {f"d_livro_desb_{k}": desb(decisao, k) for k in (1, 2, 5)}
    saida["d_livro_var_desb_1_15"] = saida["d_livro_desb_1"] - desb(decisao - 15 * MINUTO_MS, 1)
    return saida


def features_sessao(decisao: np.ndarray) -> dict[str, np.ndarray]:
    """Minutos desde a abertura de Nova York (09:30) e de Londres (08:00), no horário local de cada
    praça (com horário de verão), e fim de semana (UTC)."""
    dt = pd.DatetimeIndex(pd.to_datetime(decisao, unit="ms", utc=True))
    saida: dict[str, np.ndarray] = {}
    for nome, tz, hora, minuto in (
        ("cal_min_abertura_ny", "America/New_York", 9, 30),
        ("cal_min_abertura_londres", "Europe/London", 8, 0),
    ):
        local = dt.tz_convert(tz)
        saida[nome] = (
            (local.hour.to_numpy() * 60 + local.minute.to_numpy()) - (hora * 60 + minuto)
        ).astype("float64")
    saida["cal_fim_de_semana"] = (dt.dayofweek.to_numpy() >= 5).astype("float64")
    return saida


def montar_fs3(
    spot_1m: pd.DataFrame,
    fontes: FontesDerivativos,
    atraso_metrics_ms: int = ATRASO_METRICS_MS,
) -> pd.DataFrame:
    """Uma linha por minuto de ``spot_1m`` (mesmo índice). ``atraso_metrics_ms`` existe só para o
    teste de mutação; o valor do pré-registro é 5 min."""
    idx = spot_1m.index
    decisao = idx.to_numpy(dtype="int64") + MINUTO_MS
    colunas: dict[str, object] = {}
    colunas.update(_futuros(idx, spot_1m, fontes.futuros))
    colunas.update(_premio(idx, fontes.premio))
    colunas.update(_funding(decisao, fontes.funding))
    colunas.update(_metrics(decisao, spot_1m, fontes.metrics, atraso_metrics_ms))
    colunas.update(_livro(decisao, fontes.livro))
    colunas.update(features_sessao(decisao))
    saida = pd.DataFrame({k: np.asarray(v, dtype="float64") for k, v in colunas.items()}, index=idx)
    return saida.replace([np.inf, -np.inf], np.nan)
