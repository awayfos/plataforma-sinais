"""Histórico de derivativos USD-M da Binance (data.binance.vision), Fase 6d.

Arquivos usados (verificados pela sonda de 2026-11-29):

- mensais: ``klines`` e ``premiumIndexKlines`` de 1m (CSV de 12 colunas, com cabeçalho a partir de
  2022) e ``fundingRate`` (``calc_time``, ``funding_interval_hours``, ``last_funding_rate``);
- diários: ``metrics`` (5 min: OI, razões long/short, taker long/short; ``create_time`` em texto
  UTC, linhas às vezes fora de ordem) e ``bookDepth`` (instantâneos de ~30 s da profundidade
  acumulada em ±0,2/1/2/3/4/5%, formato longo).

``liquidationSnapshot`` e ``bookTicker`` não existem no período (404). Mês ou dia ausente vira
lacuna.
"""

from __future__ import annotations

import io
import zipfile
from collections.abc import Sequence

import httpx
import numpy as np
import pandas as pd

BASE_FUTUROS = "https://data.binance.vision/data/futures/um"
_KL = ["abertura", "o", "h", "l", "c", "v", "fechamento", "vq", "n", "vb", "vbq", "x"]
_METRICS = {
    "sum_open_interest": "oi",
    "sum_open_interest_value": "oi_valor",
    "count_toptrader_long_short_ratio": "ls_top_contas",
    "sum_toptrader_long_short_ratio": "ls_top_pos",
    "count_long_short_ratio": "ls_contas",
    "sum_taker_long_short_vol_ratio": "taker_ls",
}
# Faixas do livro usadas (a de 0,2% existe, mas é muito ruidosa e fica de fora).
FAIXAS_LIVRO = (1, 2, 5)


def url_mensal_futuros(tipo: str, simbolo: str, ano: int, mes: int, intervalo: str = "") -> str:
    if intervalo:
        return (
            f"{BASE_FUTUROS}/monthly/{tipo}/{simbolo}/{intervalo}/"
            f"{simbolo}-{intervalo}-{ano:04d}-{mes:02d}.zip"
        )
    return f"{BASE_FUTUROS}/monthly/{tipo}/{simbolo}/{simbolo}-{tipo}-{ano:04d}-{mes:02d}.zip"


def url_diario(tipo: str, simbolo: str, dia: str) -> str:
    return f"{BASE_FUTUROS}/daily/{tipo}/{simbolo}/{simbolo}-{tipo}-{dia}.zip"


def _texto(conteudo: bytes) -> list[str]:
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        return [z.read(nome).decode() for nome in z.namelist()]


def _sem_cabecalho(texto: str) -> str:
    primeira, _, resto = texto.partition("\n")
    return resto if primeira[:1].isalpha() else texto


def ler_klines_futuros(conteudo: bytes) -> pd.DataFrame:
    """Klines de 1m (futuros ou índice de prêmio): colunas ``o h l c v vb n``, índice = abertura."""
    partes = []
    for texto in _texto(conteudo):
        df = pd.read_csv(io.StringIO(_sem_cabecalho(texto)), header=None, names=_KL)
        abertura = df["abertura"].to_numpy(dtype="int64")
        if len(abertura) and abertura[0] > 10**14:
            abertura = abertura // 1000
        saida = df[["o", "h", "l", "c", "v", "vb", "n"]].astype("float64")
        saida.index = pd.Index(abertura, name="abertura")
        partes.append(saida)
    df = pd.concat(partes)
    return df[~df.index.duplicated()].sort_index()


def ler_funding(conteudo: bytes) -> pd.DataFrame:
    """Funding liquidado: índice = ``calc_time`` (ms), colunas ``taxa`` e ``intervalo_h``."""
    partes = []
    for texto in _texto(conteudo):
        df = pd.read_csv(
            io.StringIO(_sem_cabecalho(texto)), header=None, names=["t", "intervalo_h", "taxa"]
        )
        saida = pd.DataFrame(
            {
                "taxa": df["taxa"].astype("float64"),
                "intervalo_h": df["intervalo_h"].astype("float64"),
            }
        )
        saida.index = pd.Index(df["t"].to_numpy(dtype="int64"), name="calc_time")
        partes.append(saida)
    df = pd.concat(partes)
    return df[~df.index.duplicated()].sort_index()


def _tempo_texto(col: pd.Series) -> np.ndarray:
    return np.asarray(
        pd.to_datetime(col, utc=True).to_numpy(dtype="datetime64[ms]").astype("int64")
    )


def ler_metrics(conteudo: bytes) -> pd.DataFrame:
    """Métricas de 5 min. Índice = ``create_time`` (ms); ordenado, sem duplicatas."""
    partes = []
    for texto in _texto(conteudo):
        df = pd.read_csv(io.StringIO(texto))
        saida = df[list(_METRICS)].rename(columns=_METRICS).astype("float64")
        saida.index = pd.Index(_tempo_texto(df["create_time"]), name="create_time")
        partes.append(saida)
    df = pd.concat(partes)
    return df[~df.index.duplicated()].sort_index()


def ler_book_depth(conteudo: bytes) -> pd.DataFrame:
    """Uma linha por instantâneo: ``b{k}`` = profundidade acumulada de compra até −k%, ``a{k}`` a de
    venda até +k%, para k em ``FAIXAS_LIVRO``. Índice = ``timestamp`` (ms)."""
    partes = []
    for texto in _texto(conteudo):
        df = pd.read_csv(io.StringIO(texto))
        df = df[df["percentage"].abs().isin(FAIXAS_LIVRO)]
        t = _tempo_texto(df["timestamp"])
        pct = df["percentage"].to_numpy(dtype="float64")
        nome = np.where(pct < 0, "b", "a").astype(object) + np.abs(pct).astype(int).astype(str)
        longo = pd.DataFrame({"t": t, "nome": nome, "depth": df["depth"].astype("float64")})
        largo = longo.pivot_table(index="t", columns="nome", values="depth", aggfunc="last")
        partes.append(largo)
    df = pd.concat(partes)
    df.index.name = "timestamp"
    df.columns.name = None
    return df[~df.index.duplicated()].sort_index().astype("float64")


async def _baixar(http: httpx.AsyncClient, url: str) -> bytes | None:  # pragma: no cover - rede
    for tentativa in range(4):
        try:
            r = await http.get(url, timeout=300)
        except httpx.HTTPError:
            if tentativa == 3:
                raise
            continue
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.content
    return None


async def baixar_mensal(  # pragma: no cover - rede
    http: httpx.AsyncClient,
    tipo: str,
    simbolo: str,
    meses: Sequence[tuple[int, int]],
    leitor: object,
    intervalo: str = "",
) -> tuple[pd.DataFrame | None, list[str]]:
    partes, lacunas = [], []
    for ano, mes in meses:
        dados = await _baixar(http, url_mensal_futuros(tipo, simbolo, ano, mes, intervalo))
        if dados is None:
            lacunas.append(f"{simbolo} {tipo} {ano:04d}-{mes:02d}")
            continue
        partes.append(leitor(dados))  # type: ignore[operator]
    if not partes:
        return None, lacunas
    df = pd.concat(partes)
    return df[~df.index.duplicated()].sort_index(), lacunas


def dias_dos_meses(meses: Sequence[tuple[int, int]]) -> list[str]:
    saida = []
    for ano, mes in meses:
        inicio = pd.Timestamp(year=ano, month=mes, day=1)
        for d in pd.date_range(inicio, inicio + pd.offsets.MonthEnd(0), freq="D"):
            saida.append(d.strftime("%Y-%m-%d"))
    return saida


async def baixar_diario(  # pragma: no cover - rede
    http: httpx.AsyncClient,
    tipo: str,
    simbolo: str,
    meses: Sequence[tuple[int, int]],
    leitor: object,
    paralelo: int = 8,
) -> tuple[pd.DataFrame | None, list[str]]:
    import asyncio

    dias = dias_dos_meses(meses)
    sem = asyncio.Semaphore(paralelo)

    async def um(dia: str) -> tuple[str, pd.DataFrame | None]:
        async with sem:
            dados = await _baixar(http, url_diario(tipo, simbolo, dia))
        return dia, None if dados is None else leitor(dados)  # type: ignore[operator]

    resultados = await asyncio.gather(*(um(d) for d in dias))
    lacunas = [f"{simbolo} {tipo} {d}" for d, df in resultados if df is None]
    partes = [df for _, df in resultados if df is not None]
    if not partes:
        return None, lacunas
    df = pd.concat(partes)
    return df[~df.index.duplicated()].sort_index(), lacunas
