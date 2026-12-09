"""Rodada das etapas do pré-registro de pullback/MTF/consolidação (GitHub Actions).

- ``ativo``: baixa o 1m e o 1 s oficiais da Binance de um ativo para a etapa, gera os eventos
  causais (``pullback_mtf.todos_eventos``), simula com a execução da Exnova (15 min primária; 5 min
  secundária) e grava as operações.
- ``consolidar``: junta os ativos, avalia a família de 32 testes e imprime o relatório honesto.

A etapa confirmatória é recusada antes de ``DATA_MIN_CONFIRMATORIA`` (``etapa_permitida``).
"""

from __future__ import annotations

import argparse
import asyncio
import gc
import math
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from sinais.backtest.metricas import wilson
from sinais.backtest.precos import SeriePrecos
from sinais.core.dominio import Expiracao
from sinais.vantagem import pullback_mtf as pm

AQUECIMENTO_MESES = 2


def _meses(etapa: str, aquecimento: int = 0) -> list[tuple[int, int]]:
    ini, fim = pm.ETAPAS[etapa]
    p = pd.period_range(pd.Period(ini, "M") - aquecimento, fim, freq="M")
    return [(x.year, x.month) for x in p]


async def _ativo(a: argparse.Namespace) -> None:  # pragma: no cover - rede e dados reais
    import httpx

    from sinais.backtest.historico import baixar_meses
    from sinais.modelos.dados_1s import baixar_mes_1s

    pm.etapa_permitida(a.etapa, datetime.now(UTC).date())
    ini_ms, fim_ms = pm.periodo_ms(a.etapa)
    saida: Path = a.saida
    saida.mkdir(parents=True, exist_ok=True)
    lacunas: list[str] = []
    async with httpx.AsyncClient() as http:
        df_1m, lac = await baixar_meses(http, a.ativo, "1m", _meses(a.etapa, AQUECIMENTO_MESES))
        lacunas += lac
        print(f"{a.ativo}: {len(df_1m)} candles de 1m", flush=True)
        ts, cs = [], []
        for ano, mes in _meses(a.etapa):
            df_1s = await baixar_mes_1s(http, a.ativo, ano, mes)
            if df_1s is None:
                lacunas.append(f"{a.ativo} 1s {ano:04d}-{mes:02d}")
                continue
            ts.append(df_1s.index.to_numpy(dtype="int64"))
            cs.append(df_1s["c"].to_numpy(dtype="float64"))
            del df_1s
            gc.collect()
    precos = SeriePrecos(np.concatenate(ts), np.concatenate(cs), np.concatenate(cs), 1000)
    del ts, cs
    ev = pm.todos_eventos(df_1m)
    ev = ev[(ev["decisao"] >= ini_ms) & (ev["decisao"] < fim_ms)]
    print(f"{a.ativo}: {len(ev)} eventos na etapa {a.etapa}", flush=True)
    partes = [
        pm.simular_grupos(df_1m, ev, precos, exp).assign(ativo=a.ativo)
        for exp in (Expiracao.M15, Expiracao.M5)
    ]
    ops = pd.concat(partes, ignore_index=True)
    ops.to_csv(saida / "operacoes.csv.gz", index=False)
    print(f"{a.ativo}: 1 s de {len(precos._t)} segundos", flush=True)
    print(ops.groupby(["exp", "resultado"]).size().to_string(), flush=True)
    (saida / "lacunas.txt").write_text("\n".join(lacunas) or "nenhuma")
    print(f"{a.ativo}: {len(ops)} operações simuladas; lacunas: {lacunas or 'nenhuma'}")


def _secundario(ops: pd.DataFrame) -> list[str]:
    """Leituras descritivas (sem poder de decisão): 5 min e cortes por alinhamento."""

    def linha(nome: str, sub: pd.DataFrame) -> str:
        w = int((sub["resultado"] == "WIN").sum())
        n = w + int((sub["resultado"] == "LOSS").sum())
        inf, sup = wilson(w, n)
        taxa = "—" if n == 0 else f"{100 * w / n:.2f}%"
        faixa = "—" if math.isnan(inf) else f"{100 * inf:.2f}%–{100 * sup:.2f}%"
        return f"| {nome} | {n} | {taxa} | {faixa} |"

    saida = ["", "## Leituras secundárias (descritivas, sem poder de decisão)", ""]
    saida += ["### Alinhamento com o 4h/1D, expiração 15m (ativos juntos)", ""]
    saida += ["| Grupo × alinhamento | n | Taxa | Wilson 95% |", "|---|---|---|---|"]
    p15 = ops[ops["exp"] == "15m"]
    for hip in ("H1", "H3"):
        for alin in ("a_favor", "contra", "neutro"):
            sub = p15[(p15["hipotese"] == hip) & (p15["alinhamento"] == alin)]
            saida.append(linha(f"{hip} / {alin}", sub))
    saida.append(linha("H2 / neutro", p15[p15["grupo"] == "H2|neutro"]))
    saida += ["", "### Expiração de 5 min (hipótese da corretora; ativos juntos)", ""]
    saida += ["| Hipótese | n | Taxa | Wilson 95% |", "|---|---|---|---|"]
    p5 = ops[ops["exp"] == "5m"]
    for hip in ("H1", "H2", "H3"):
        saida.append(linha(hip, p5[p5["hipotese"] == hip]))
    return saida


def _consolidar(a: argparse.Namespace) -> None:  # pragma: no cover - dados reais
    ops = pd.concat(
        [pd.read_csv(Path(p) / "operacoes.csv.gz") for p in a.entrada], ignore_index=True
    )
    aval = pm.avaliar_familia(ops)
    texto = pm.relatorio_md(aval, a.etapa, _secundario(ops))
    a.saida.mkdir(parents=True, exist_ok=True)
    (a.saida / "relatorio.md").write_text(texto, encoding="utf-8")
    aval.to_csv(a.saida / "familia.csv", index=False)
    print(texto)


def main() -> None:  # pragma: no cover
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="modo", required=True)
    pa, pc = sub.add_parser("ativo"), sub.add_parser("consolidar")
    pa.add_argument("--ativo", required=True)
    pc.add_argument("--entrada", nargs="+", required=True)
    for q in (pa, pc):
        q.add_argument("--etapa", required=True, choices=sorted(pm.ETAPAS))
        q.add_argument("--saida", type=Path, default=Path("saida"))
    a = p.parse_args()
    if a.modo == "ativo":
        asyncio.run(_ativo(a))
    else:
        _consolidar(a)


if __name__ == "__main__":  # pragma: no cover
    main()
