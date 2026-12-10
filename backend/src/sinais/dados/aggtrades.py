"""aggTrades da Binance (data.binance.vision, spot e USD-M) reduzidos a barras de 1 s.

Tempo de EVENTO: cada barra usa ``transact_time`` do negócio (não a hora de chegada). O arquivo
spot passou a ter microssegundos a partir de 2025-01-01; o de futuros segue em milissegundos: a
normalização leva tudo a ms, de modo que spot e futuros ficam na mesma grade.

Uma barra com início ``t`` cobre ``[t, t + 1000)`` e só é conhecida em ``t + 1000``.
"""

from __future__ import annotations

import io
import zipfile
from collections.abc import Iterator
from typing import Any

import numpy as np
import pandas as pd

BASE = "https://data.binance.vision/data"
MERCADOS = ("spot", "futuros")
SEGUNDO_MS = 1000
COLUNAS_BARRA = ["o", "h", "l", "c", "vb", "vs", "n"]
_COLS_TRADE = ["id", "preco", "qtd", "primeiro", "ultimo", "t", "vendedor_maker", "melhor"]


def url_diario_aggtrades(mercado: str, simbolo: str, dia: str) -> str:
    if mercado not in MERCADOS:
        raise ValueError(f"mercado desconhecido: {mercado}")
    raiz = "spot" if mercado == "spot" else "futures/um"
    return f"{BASE}/{raiz}/daily/aggTrades/{simbolo}/{simbolo}-aggTrades-{dia}.zip"


def normalizar_ms(t: np.ndarray) -> np.ndarray:
    """Microssegundos (spot, 2025+) viram milissegundos; milissegundos ficam."""
    t = np.asarray(t, dtype="int64")
    if len(t) and int(t.max()) > 10**14:
        return t // 1000
    return t


def barras_1s(trades: pd.DataFrame) -> pd.DataFrame:
    """Barras de 1 s (só segundos com negócio). Entrada: ``t`` (ms), ``preco``, ``qtd``,
    ``vendedor_maker`` (True = o agressor VENDEU). ``vb``/``vs`` = volume agressor de compra/venda.
    Índice = início do segundo (ms)."""
    if trades.empty:
        return pd.DataFrame(columns=COLUNAS_BARRA, index=pd.Index([], dtype="int64", name="t"))
    ordem = np.argsort(trades["t"].to_numpy(dtype="int64"), kind="stable")
    t = trades["t"].to_numpy(dtype="int64")[ordem]
    p = trades["preco"].to_numpy(dtype="float64")[ordem]
    q = trades["qtd"].to_numpy(dtype="float64")[ordem]
    venda = trades["vendedor_maker"].to_numpy(dtype=bool)[ordem]
    seg = (t // SEGUNDO_MS) * SEGUNDO_MS
    df = pd.DataFrame(
        {"seg": seg, "p": p, "vb": np.where(venda, 0.0, q), "vs": np.where(venda, q, 0.0)}
    )
    g = df.groupby("seg", sort=True)
    saida = pd.DataFrame(
        {
            "o": g["p"].first(),
            "h": g["p"].max(),
            "l": g["p"].min(),
            "c": g["p"].last(),
            "vb": g["vb"].sum(),
            "vs": g["vs"].sum(),
            "n": g["p"].size().astype("float64"),
        }
    )
    saida.index = pd.Index(saida.index.to_numpy(dtype="int64"), name="t")
    return saida


def unir_barras(partes: list[pd.DataFrame]) -> pd.DataFrame:
    """Une barras de pedaços consecutivos do tempo (o mesmo segundo pode estar em dois)."""
    partes = [p for p in partes if len(p)]
    if not partes:
        return barras_1s(pd.DataFrame(columns=["t", "preco", "qtd", "vendedor_maker"]))
    df = pd.concat(partes).sort_index(kind="stable")
    g = df.groupby(level=0, sort=True)
    saida = pd.DataFrame(
        {
            "o": g["o"].first(),
            "h": g["h"].max(),
            "l": g["l"].min(),
            "c": g["c"].last(),
            "vb": g["vb"].sum(),
            "vs": g["vs"].sum(),
            "n": g["n"].sum(),
        }
    )
    saida.index = pd.Index(saida.index.to_numpy(dtype="int64"), name="t")
    return saida


def trechos_csv(bruto: Any, linhas: int) -> Iterator[pd.DataFrame]:
    """Lê um CSV de aggTrades em pedaços, com ou sem cabeçalho (futuros trazem; spot não)."""
    leitor = io.BufferedReader(bruto) if not hasattr(bruto, "peek") else bruto
    inicio: bytes = leitor.peek(512)
    tem_cabecalho = inicio[:1].isalpha()
    linhas_ini = inicio.decode("utf-8", "ignore").splitlines()
    i_dados = 1 if tem_cabecalho else 0
    campos = len(linhas_ini[i_dados].split(",")) if len(linhas_ini) > i_dados else 7
    for pedaco in pd.read_csv(
        leitor,
        header=None,
        skiprows=1 if tem_cabecalho else 0,
        names=_COLS_TRADE[:campos],
        usecols=[1, 2, 5, 6],
        chunksize=linhas,
        dtype={1: "float64", 2: "float64", 5: "int64"},
    ):
        v = pedaco["vendedor_maker"]
        if v.dtype != bool:
            v = v.astype(str).str.lower().eq("true")
        yield pd.DataFrame(
            {
                "t": normalizar_ms(pedaco["t"].to_numpy()),
                "preco": pedaco["preco"],
                "qtd": pedaco["qtd"],
                "vendedor_maker": v,
            }
        )


def barras_do_zip(conteudo: bytes, linhas_por_trecho: int = 2_000_000) -> pd.DataFrame:
    """Barras de 1 s de um zip diário de aggTrades (spot ou futuros), em pedaços (memória)."""
    partes: list[pd.DataFrame] = []
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        for nome in z.namelist():
            with z.open(nome) as bruto:
                for trecho in trechos_csv(bruto, linhas_por_trecho):
                    partes.append(barras_1s(trecho))
    return unir_barras(partes)
