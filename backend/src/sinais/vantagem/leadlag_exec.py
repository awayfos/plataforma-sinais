"""Rodada das etapas do pré-registro B (lead-lag, fluxo, sessões) no GitHub Actions.

- ``sonda``: confere se data.binance.vision e a API REST de futuros respondem (HEAD), por tipo.
- ``barras``: baixa os aggTrades diários de uma fonte e um mês e grava barras de 1 s (csv.gz).
- ``avaliar``: monta as grades, roda o estudo e escreve o relatório honesto.

A etapa confirmatória é recusada antes de ``DATA_MIN_CONFIRMATORIA`` (``etapa_permitida``).
"""

from __future__ import annotations

import argparse
import calendar
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from sinais.dados.aggtrades import barras_do_zip, url_diario_aggtrades
from sinais.vantagem import leadlag_fluxo as ll

LACUNAS_MAX = 2  # dias ausentes tolerados por fonte e mês; acima disso a rodada é inválida


def _baixar(url: str, tentativas: int = 4) -> bytes | None:  # pragma: no cover - rede
    import httpx

    for k in range(tentativas):
        try:
            with httpx.Client(timeout=600, follow_redirects=True) as http:
                r = http.get(url)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return bytes(r.content)
        except httpx.HTTPError as erro:
            print(f"  tentativa {k + 1} falhou: {erro}", flush=True)
            time.sleep(5 * (k + 1))
    raise RuntimeError(f"download falhou: {url}")


def _sonda(a: argparse.Namespace) -> None:  # pragma: no cover - rede
    import httpx

    dia = a.dia
    base = "https://data.binance.vision/data"
    um = f"{base}/futures/um/daily"
    liq = "liquidationSnapshot"
    alvos = {
        "spot aggTrades": f"{base}/spot/daily/aggTrades/BTCUSDT/BTCUSDT-aggTrades-{dia}.zip",
        "futuros aggTrades": f"{um}/aggTrades/BTCUSDT/BTCUSDT-aggTrades-{dia}.zip",
        "futuros metrics": f"{um}/metrics/BTCUSDT/BTCUSDT-metrics-{dia}.zip",
        "futuros bookDepth": f"{um}/bookDepth/BTCUSDT/BTCUSDT-bookDepth-{dia}.zip",
        "futuros liquidationSnapshot": f"{um}/{liq}/BTCUSDT/BTCUSDT-{liq}-{dia}.zip",
        "futuros klines 1s": f"{um}/klines/BTCUSDT/1s/BTCUSDT-1s-{dia}.zip",
        "futuros bookTicker": f"{um}/bookTicker/BTCUSDT/BTCUSDT-bookTicker-{dia}.zip",
        "fapi REST ping": "https://fapi.binance.com/fapi/v1/ping",
    }
    linhas = ["| Fonte | HTTP | Tamanho |", "|---|---|---|"]
    with httpx.Client(timeout=60, follow_redirects=True) as http:
        for nome, url in alvos.items():
            try:
                r = http.head(url) if "fapi" not in url else http.get(url)
                tam = r.headers.get("content-length", "—")
                linhas.append(f"| {nome} | {r.status_code} | {tam} |")
            except httpx.HTTPError as erro:
                linhas.append(f"| {nome} | erro: {type(erro).__name__} | — |")
    texto = "\n".join(linhas)
    print(texto)
    a.saida.mkdir(parents=True, exist_ok=True)
    (a.saida / "sonda.md").write_text(texto + "\n", encoding="utf-8")


def _barras(a: argparse.Namespace) -> None:  # pragma: no cover - rede
    ll.etapa_permitida(a.etapa, datetime.now(UTC).date())
    ano, mes = (int(x) for x in a.mes.split("-"))
    simbolo = ll.SIMBOLO_DA_FONTE[a.fonte]
    mercado = "spot" if a.fonte.endswith("spot") else "futuros"
    partes: list[pd.DataFrame] = []
    lacunas: list[str] = []
    for dia in range(1, calendar.monthrange(ano, mes)[1] + 1):
        d = f"{ano:04d}-{mes:02d}-{dia:02d}"
        conteudo = _baixar(url_diario_aggtrades(mercado, simbolo, d))
        if conteudo is None:
            lacunas.append(d)
            print(f"{a.fonte} {d}: ausente", flush=True)
            continue
        b = barras_do_zip(conteudo)
        del conteudo
        partes.append(b)
        print(f"{a.fonte} {d}: {len(b)} segundos com negócio", flush=True)
    a.saida.mkdir(parents=True, exist_ok=True)
    if len(lacunas) > LACUNAS_MAX or not partes:
        print(f"lacunas demais: {lacunas}", file=sys.stderr)
        raise SystemExit(1)
    pd.concat(partes).to_csv(a.saida / f"{a.fonte}-{a.mes}.csv.gz")
    (a.saida / f"{a.fonte}-{a.mes}.lacunas.txt").write_text("\n".join(lacunas) or "nenhuma")


def _carregar_grades(entrada: Path, etapa: str) -> dict[str, ll.Grade]:  # pragma: no cover
    grades: dict[str, ll.Grade] = {}
    meses = ll.meses_da_etapa(etapa)
    for fonte in ll.FONTES:
        partes: list[ll.Grade] = []
        ultimo = float("nan")
        for ano, mes in meses:
            arq = next(entrada.rglob(f"{fonte}-{ano:04d}-{mes:02d}.csv.gz"), None)
            if arq is None:
                raise SystemExit(f"falta {fonte} {ano:04d}-{mes:02d}: rodada inválida")
            b = pd.read_csv(arq, index_col=0)
            t0 = ll.inicio_mes_ms(ano, mes)
            t1 = ll.inicio_mes_ms(ano + mes // 12, mes % 12 + 1)
            g = ll.montar_grade(b, t0, t1, ultimo)
            ultimo = float(g.c[-1])
            partes.append(g)
            del b
        grades[fonte] = ll.concatenar_grades(partes)
        print(f"{fonte}: {grades[fonte].n} s", flush=True)
    return grades


def _avaliar(a: argparse.Namespace) -> None:  # pragma: no cover - dados reais
    ll.etapa_permitida(a.etapa, datetime.now(UTC).date())
    grades = _carregar_grades(a.entrada, a.etapa)
    ops, info = ll.executar_estudo(grades, ll.meses_da_etapa(a.etapa))
    av = ll.avaliar_familia(ops, int(info["dias_teste"]))
    lag = info["lag_btcfut_ethspot"]
    extra = [
        "",
        "## Estrutura de defasagem (janela de treino; descritiva)",
        "",
        "Correlação entre o retorno de 1 s de BTCfut em t e o de ETHspot em t+lag (lag > 0: o "
        "spot reage depois).",
        "",
        "| lag (s) | correlação |",
        "|---|---|",
        *(f"| {k} | {v:.4f} |" for k, v in lag.items()),
        "",
        "## Janelas N escolhidas por dobra (só no treino; None = sem operações suficientes)",
        "",
        *(f"- `{k}`: {v}" for k, v in info["escolhas"].items()),
    ]
    a.saida.mkdir(parents=True, exist_ok=True)
    (a.saida / "relatorio.md").write_text(ll.relatorio_md(av, a.etapa, extra), encoding="utf-8")
    av.to_csv(a.saida / "familia.csv", index=False)
    ops.to_csv(a.saida / "operacoes.csv.gz", index=False)
    print(ll.relatorio_md(av, a.etapa, extra))


def main() -> None:  # pragma: no cover
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sonda")
    s.add_argument("--dia", default="2026-03-10")
    s.add_argument("--saida", type=Path, required=True)
    s.set_defaults(f=_sonda)
    b = sub.add_parser("barras")
    b.add_argument("--fonte", choices=ll.FONTES, required=True)
    b.add_argument("--mes", required=True)
    b.add_argument("--etapa", default="exploratoria")
    b.add_argument("--saida", type=Path, required=True)
    b.set_defaults(f=_barras)
    v = sub.add_parser("avaliar")
    v.add_argument("--entrada", type=Path, required=True)
    v.add_argument("--etapa", default="exploratoria")
    v.add_argument("--saida", type=Path, required=True)
    v.set_defaults(f=_avaliar)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":  # pragma: no cover
    main()
