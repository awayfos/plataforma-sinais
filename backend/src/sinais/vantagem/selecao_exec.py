"""Rodada das etapas do pré-registro de seletividade/meta-rotulagem (GitHub Actions).

- ``ativo``: baixa o 1m e o 1 s oficiais da Binance de um ativo, calcula os contextos causais,
  roda H-SEL e H-META no walk-forward (treino 6 meses, calibração 1, teste 1, com purga e
  embargo) e grava as operações e as previsões fora da amostra.
- ``consolidar``: junta os ativos, avalia a família de 20 testes (regra normal e pessimista) e
  imprime o relatório honesto, com a frequência de operações.

A etapa confirmatória é recusada antes de ``DATA_MIN_CONFIRMATORIA`` e se o código mudou
(``selecao_meta.etapa_permitida``).
"""

from __future__ import annotations

import argparse
import asyncio
import gc
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from sinais.backtest.precos import SeriePrecos
from sinais.vantagem import selecao_meta as sm

AQUECIMENTO_MESES = 2


def _meses(etapa: str, aquecimento: int = 0) -> list[tuple[int, int]]:
    """Meses de dados da etapa: do início do treino da primeira dobra ao último mês de teste."""
    ds = sm.dobras_etapa(etapa)
    ini = pd.Timestamp(ds[0].treino[0], unit="ms", tz="UTC")
    fim = pd.Timestamp(ds[-1].teste[1] - 1, unit="ms", tz="UTC")
    p = pd.period_range(pd.Period(ini, "M") - aquecimento, pd.Period(fim, "M"), freq="M")
    return [(x.year, x.month) for x in p]


async def _ativo(a: argparse.Namespace) -> None:  # pragma: no cover - rede e dados reais
    import httpx

    from sinais.backtest.historico import baixar_meses
    from sinais.modelos.dados_1s import baixar_mes_1s

    sm.etapa_permitida(a.etapa, datetime.now(UTC).date())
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
    c = np.concatenate(cs)
    precos = SeriePrecos(np.concatenate(ts), c, c, 1000)
    del ts, cs
    ds = sm.dobras_etapa(a.etapa)
    print(f"{a.ativo}: {len(ds)} dobras; contextos causais...", flush=True)
    ctx = sm.calcular_contextos(df_1m)
    print(f"{a.ativo}: {len(ctx.situacoes)} chamadas de situações", flush=True)
    ops_sel = sm.rodar_sel(df_1m, precos, ds, a.ativo, ctx)
    print(f"{a.ativo}: H-SEL {len(ops_sel)} linhas", flush=True)
    ops_meta, prev = sm.rodar_meta(df_1m, precos, ds, a.ativo, ctx)
    print(f"{a.ativo}: H-META {len(ops_meta)} linhas, {len(prev)} previsões", flush=True)
    ops = pd.concat([ops_sel, ops_meta], ignore_index=True)
    ops.to_csv(saida / "operacoes.csv.gz", index=False)
    prev.to_csv(saida / "previsoes.csv.gz", index=False)
    print(ops.groupby(["config", "resultado"]).size().to_string(), flush=True)
    (saida / "lacunas.txt").write_text("\n".join(lacunas) or "nenhuma")
    print(f"{a.ativo}: lacunas: {lacunas or 'nenhuma'}")


def _consolidar(a: argparse.Namespace) -> None:  # pragma: no cover - dados reais
    ops = pd.concat(
        [pd.read_csv(Path(p) / "operacoes.csv.gz") for p in a.entrada], ignore_index=True
    )
    prev = pd.concat(
        [pd.read_csv(Path(p) / "previsoes.csv.gz") for p in a.entrada], ignore_index=True
    )
    ini, fim = sm.periodo_teste_ms(a.etapa)
    dias = (fim - ini) // sm.DIA_MS
    aval = sm.avaliar_familia(ops[ops["hip"] != "BASE"], dias, ini // sm.DIA_MS)
    base = sm.descritivo_base(ops, dias)
    extra = ["", "## Base sem filtro (descritivo, fora da família)", ""]
    extra += ["| Ativo | Config | n | Por semana | Taxa | Taxa pessimista |"]
    extra += ["|---|---|---|---|---|---|"]
    extra += [
        f"| {x['ativo']} | {x['config']} | {x['n']} | {x['por_semana']:.1f} | {x['taxa']:.4f} "
        f"| {x['taxa_pess']:.4f} |"
        for _, x in base.iterrows()
    ]
    extra += sm.calibracao_md(prev)
    texto = sm.relatorio_md(aval, a.etapa, extra)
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
        q.add_argument("--etapa", required=True, choices=sorted(sm.ETAPAS))
        q.add_argument("--saida", type=Path, default=Path("saida"))
    a = p.parse_args()
    if a.modo == "ativo":
        asyncio.run(_ativo(a))
    else:
        _consolidar(a)


if __name__ == "__main__":  # pragma: no cover
    main()
