"""Grava uma janela REAL dos endpoints públicos de futuros e a confere com o arquivo da pesquisa
(data.binance.vision) do mesmo dia: prova de que o que o coletor ao vivo lê é o que a pesquisa leu.

Uso (job ``fontes-vivas``): ``python -m sinais.vantagem.gravar_janela SAIDA.json [AAAA-MM-DD]``.
Dia padrão: ontem (UTC), cujo arquivo diário já existe. Código 3: a Binance respondeu 451 (região
bloqueada; nada foi verificado). Código 1: as velas de
futuros ou do prêmio diferirem do arquivo ou se o carimbo das métricas estiver deslocado em
relação a ``DESLOCAMENTO_CARIMBO_MS``. Saída: o JSON com as respostas brutas do REST
(``tests/unit/vantagem/test_janela_gravada.py`` o lê quando existir) e o relatório.
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pandas as pd

from sinais.dados.derivativos import BASE_FUTUROS, ler_klines_futuros, ler_metrics
from sinais.dados.futuros import DESLOCAMENTO_CARIMBO_MS, de_linha_klines
from sinais.dados.provedores.binance.rest_futuros import HISTORICOS, ClienteRestFuturos

SIMBOLO = "ETHUSDT"
BASE_REST = "https://fapi.binance.com"
M = 60_000
DIA = 86_400_000


async def _arquivo(http: httpx.AsyncClient, caminho: str) -> bytes:
    r = await http.get(f"{BASE_FUTUROS}/daily/{caminho}", timeout=120)
    r.raise_for_status()
    return r.content


def _igual(vivo: pd.DataFrame, arq: pd.DataFrame, colunas: list[str]) -> int:
    """Quantas linhas em comum diferem (tolerância de ponto flutuante)."""
    comum = vivo.index.intersection(arq.index)
    if len(comum) < 1000:
        return 10**9  # janela quase vazia: também é falha
    a, b = vivo.loc[comum, colunas].to_numpy(), arq.loc[comum, colunas].to_numpy()
    return int((abs(a - b) > 1e-9 * (1 + abs(b))).any(axis=1).sum())


async def gravar(saida: Path, dia: str) -> int:
    ini = int(datetime.fromisoformat(dia).replace(tzinfo=UTC).timestamp() * 1000)
    fim = ini + DIA
    async with httpx.AsyncClient() as http:
        rest = ClienteRestFuturos(BASE_REST, http)
        bruto: dict[str, list[Any]] = {"klines": [], "premio": []}
        for nome, caminho in (
            ("klines", "/fapi/v1/klines"),
            ("premio", "/fapi/v1/premiumIndexKlines"),
        ):
            t = ini
            while t < fim:
                params = {"symbol": SIMBOLO, "interval": "1m", "startTime": str(t),
                          "endTime": str(fim - 1), "limit": "1500"}  # fmt: skip
                linhas = await rest._get(caminho, params)  # noqa: SLF001
                if not linhas:
                    break
                bruto[nome] += linhas
                t = int(linhas[-1][0]) + M
        for caminho in HISTORICOS:
            params = {"symbol": SIMBOLO, "period": "5m", "limit": "500",
                      "startTime": str(ini - 5 * M), "endTime": str(fim)}  # fmt: skip
            bruto[caminho.rsplit("/", 1)[1]] = await rest._get(caminho, params)  # noqa: SLF001
        bruto["funding"] = await rest._get(  # noqa: SLF001
            "/fapi/v1/fundingRate",
            {"symbol": SIMBOLO, "startTime": str(ini - DIA), "limit": "1000"},
        )
        arq_k = ler_klines_futuros(
            await _arquivo(http, f"klines/{SIMBOLO}/1m/{SIMBOLO}-1m-{dia}.zip")
        )
        arq_p = ler_klines_futuros(
            await _arquivo(http, f"premiumIndexKlines/{SIMBOLO}/1m/{SIMBOLO}-1m-{dia}.zip")
        )
        arq_m = ler_metrics(await _arquivo(http, f"metrics/{SIMBOLO}/{SIMBOLO}-metrics-{dia}.zip"))
    vivo = {
        n: pd.DataFrame([vars_(de_linha_klines(SIMBOLO, ln)) for ln in bruto[n]]).set_index(
            "abertura"
        )
        for n in ("klines", "premio")
    }
    cols = ["o", "h", "l", "c", "v", "vb", "n"]
    relatorio: dict[str, Any] = {
        "dia": dia,
        "klines_divergentes": _igual(vivo["klines"], arq_k, cols),
        "premio_divergentes": _igual(vivo["premio"], arq_p, ["o", "h", "l", "c"]),
    }
    oi_rest = pd.Series(
        {int(x["timestamp"]): float(x["sumOpenInterest"]) for x in bruto["openInterestHist"]}
    )
    melhor = None
    for desloc in (-5 * M, 0, 5 * M, -10 * M, 10 * M):
        idx = oi_rest.index - desloc
        comum = idx.intersection(arq_m.index)
        n_ok = int(
            sum(abs(oi_rest.set_axis(idx).loc[t] - arq_m["oi"].loc[t]) < 1e-6 for t in comum)
        )
        if melhor is None or n_ok > melhor[1]:
            melhor = (desloc, n_ok, len(comum))
    relatorio["metricas_deslocamento_ms"] = melhor[0]  # type: ignore[index]
    relatorio["metricas_linhas_iguais"] = melhor[1]  # type: ignore[index]
    saida.write_text(json.dumps({"relatorio": relatorio, "bruto": bruto}))
    print(json.dumps(relatorio, indent=1))
    ruim = (
        relatorio["klines_divergentes"] or relatorio["premio_divergentes"]
        or melhor[0] != DESLOCAMENTO_CARIMBO_MS or melhor[1] < 200  # type: ignore[index]
    )  # fmt: skip
    return 1 if ruim else 0


CODIGO_BLOQUEADO = 3  # a Binance respondeu 451 (região bloqueada, ex.: runners dos EUA)


def codigo_de_saida(erro: BaseException) -> int | None:
    """3 se o erro é o bloqueio regional (HTTP 451); ``None`` para qualquer outro."""
    if isinstance(erro, httpx.HTTPStatusError) and erro.response.status_code == 451:
        return CODIGO_BLOQUEADO
    return None


def vars_(v: object) -> dict[str, Any]:
    return {k: getattr(v, k) for k in ("abertura", "o", "h", "l", "c", "v", "vb", "n")}


if __name__ == "__main__":  # pragma: no cover
    dia = (
        sys.argv[2]
        if len(sys.argv) > 2
        else (datetime.now(UTC) - timedelta(days=1)).strftime("%Y-%m-%d")
    )
    try:
        sys.exit(asyncio.run(gravar(Path(sys.argv[1]), dia)))
    except httpx.HTTPStatusError as erro:
        if codigo_de_saida(erro) is None:
            raise
        print(
            "BLOQUEADO (HTTP 451): a Binance recusa esta região (runners do GitHub ficam nos EUA). "
            "Nada foi verificado; rode no servidor de produção (BR/UE): "
            "infra/producao/verificar-fontes-vivas.sh",
            file=sys.stderr,
        )
        sys.exit(CODIGO_BLOQUEADO)
