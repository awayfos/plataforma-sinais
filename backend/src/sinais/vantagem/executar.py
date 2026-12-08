"""Rodadas reais da Fase 6d (GitHub Actions).

- ``ativo``: baixa spot 1m/1 s e os derivativos de um ativo, monta ``fs-2``, ``fs-3``, radar, regras
  de indicadores e situações, roda o walk-forward de 15m e 30m e grava as operações em ``--saida``.
- ``consolidar``: junta as saídas dos ativos, avalia as situações com meta-rotulagem (ativos juntos)
  e imprime o relatório.

``--fumaca`` não imprime nenhuma taxa: só contagens, tempo e memória (o pré-registro permite uma
única rodada rotulada com leitura de resultado).
"""

from __future__ import annotations

import argparse
import asyncio
import gc
import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from sinais.core.dominio import Expiracao
from sinais.corretoras.regras import EXNOVA

BANDA_USD_BTC = 5.0
INICIO_PADRAO = "2024-11"
FIM_PADRAO = "2026-10"


def _ms(mes: str) -> int:
    return int(pd.Timestamp(f"{mes}-01", tz="UTC").value // 1_000_000)


def _meses(inicio: str, fim: str) -> list[tuple[int, int]]:
    return [(p.year, p.month) for p in pd.period_range(inicio, fim, freq="M")]


def _memoria_mb() -> float:  # pragma: no cover
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


class _Relogio:  # pragma: no cover
    def __init__(self) -> None:
        self.t0 = time.monotonic()

    def __call__(self, msg: str) -> None:
        dt = (time.monotonic() - self.t0) / 60
        print(f"[{dt:6.1f} min | pico {_memoria_mb():6.0f} MB] {msg}", flush=True)


async def _ativo(a: argparse.Namespace) -> None:  # pragma: no cover - rede e dados reais
    import httpx

    from sinais.analise.indicadores import atr as calcular_atr
    from sinais.backtest.historico import baixar_meses
    from sinais.backtest.precos import SeriePrecos
    from sinais.dados import derivativos as dv
    from sinais.features.fs2 import combinar_fs2
    from sinais.features.fs3 import FontesDerivativos, montar_fs3
    from sinais.features.microestrutura import AgregadorMicro, features_microestrutura
    from sinais.features.radar import celulas_radar, montar_radar
    from sinais.modelos.blocos import montar_snapshot_em_blocos
    from sinais.modelos.dados_1s import baixar_mes_1s
    from sinais.modelos.treino import colunas_modelo
    from sinais.situacoes.motor import detectar_todas
    from sinais.vantagem.avaliacao import (
        DadosAtivo,
        _x,
        avaliar,
        dobra_congelada,
        dobras_fase,
        preparar_linhas,
    )
    from sinais.vantagem.indicadores import sinais_regras
    from sinais.vantagem.politicas import imediata
    from sinais.vantagem.situacoes_meta import flags_situacoes

    log = _Relogio()
    periodo = _meses(a.inicio, a.fim)
    saida: Path = a.saida
    saida.mkdir(parents=True, exist_ok=True)
    lacunas: list[str] = []
    async with httpx.AsyncClient() as http:
        df_1m, lac = await baixar_meses(http, a.ativo, "1m", periodo)
        lacunas += lac
        log(f"{a.ativo}: {len(df_1m)} candles de 1m")
        agregador = AgregadorMicro()
        ts, cs = [], []
        for ano, mes in periodo:
            df_1s = await baixar_mes_1s(http, a.ativo, ano, mes)
            if df_1s is None:
                lacunas.append(f"{a.ativo} 1s {ano:04d}-{mes:02d}")
                continue
            agregador.adicionar(df_1s)
            ts.append(df_1s.index.to_numpy(dtype="int64"))
            cs.append(df_1s["c"].to_numpy(dtype="float64"))
            del df_1s
            gc.collect()
        log(f"{a.ativo}: 1 s lido ({sum(len(x) for x in ts)} segundos)")
        t1s, c1s = np.concatenate(ts), np.concatenate(cs)
        del ts, cs
        micro = features_microestrutura(agregador.resultado())
        del agregador
        fs1 = montar_snapshot_em_blocos(df_1m)
        snap = combinar_fs2(fs1, micro)
        del fs1, micro
        nomes_fs2 = colunas_modelo(snap)
        x_fs2 = snap[nomes_fs2].to_numpy(dtype="float32")
        n_fs2 = x_fs2.shape[1]
        del snap
        gc.collect()
        log(f"{a.ativo}: fs-2 {x_fs2.shape}")
        fut, l1 = await dv.baixar_mensal(
            http, "klines", a.ativo, periodo, dv.ler_klines_futuros, "1m"
        )
        prem, l2 = await dv.baixar_mensal(
            http, "premiumIndexKlines", a.ativo, periodo, dv.ler_klines_futuros, "1m"
        )
        fund, l3 = await dv.baixar_mensal(http, "fundingRate", a.ativo, periodo, dv.ler_funding)
        met, l4 = await dv.baixar_diario(http, "metrics", a.ativo, periodo, dv.ler_metrics)
        livro, l5 = await dv.baixar_diario(http, "bookDepth", a.ativo, periodo, dv.ler_book_depth)
        indice, l6 = await dv.baixar_mensal(
            http, "indexPriceKlines", a.ativo, periodo, dv.ler_klines_futuros, "1m"
        )
        lacunas += l1 + l2 + l3 + l4 + l5 + l6
        log(f"{a.ativo}: derivativos lidos; lacunas: {l1 + l2 + l3 + l4 + l5 + l6 or 'nenhuma'}")
        fs3 = montar_fs3(df_1m, FontesDerivativos(fut, prem, fund, met, livro))
        del fut, prem, fund, met, livro
        nomes_fs3 = list(fs3.columns)
        x_fs3 = fs3.to_numpy(dtype="float32")
        cobertura_fs3 = fs3.notna().mean().round(3).to_dict()
        n_fs3 = x_fs3.shape[1]
        del fs3
        radar = montar_radar(df_1m)
        celulas = celulas_radar(radar)
        x_radar = radar.to_numpy(dtype="float32")
        del radar
        regras_df = sinais_regras(df_1m)
        nomes_regras = list(regras_df.columns)
        regras = regras_df.to_numpy(dtype="int8")
        del regras_df
        eventos = detectar_todas(df_1m)
        decisoes = df_1m.index.to_numpy(dtype="int64") + 60_000
        x_sit = flags_situacoes(decisoes, eventos, 15 * 60_000)
        log(f"{a.ativo}: fs-3 {x_fs3.shape}, radar {x_radar.shape}, regras {regras.shape}, "
            f"eventos {len(eventos)}")  # fmt: skip
        c = df_1m["c"].to_numpy(dtype="float64")
        if a.ativo == "BTCUSDT":
            banda = np.full(len(c), BANDA_USD_BTC)
        else:
            btc, _ = await baixar_meses(http, "BTCUSDT", "1m", periodo)
            cb = btc["c"].reindex(df_1m.index).ffill().to_numpy(dtype="float64")
            banda = BANDA_USD_BTC * c / cb
            del btc
    gc.collect()
    dados = DadosAtivo(
        ativo=a.ativo, df_1m=df_1m, x_fs2=x_fs2, x_fs3=x_fs3, x_radar=x_radar, x_sit=x_sit,
        celulas=celulas, regras=regras, nomes_regras=nomes_regras,
        precos=SeriePrecos(t1s, c1s, c1s, 1000),
        atr=calcular_atr(df_1m).to_numpy(dtype="float64"), banda_incerta=banda,
        nomes_fs2=nomes_fs2, nomes_fs3=nomes_fs3,
    )  # fmt: skip
    if a.exportar_modelo is not None:
        _exportar_modelo(a, dados, log)
    inicio_ms, fim_ms = _ms(a.inicio), _ms(a.fim) + 0
    fim_excl = int(pd.Timestamp(f"{a.fim}-01", tz="UTC").to_period("M").end_time.value // 10**6) + 1
    dobras_ = [d for d in dobras_fase(inicio_ms, fim_excl) if d.teste[0] >= _ms(a.testes_desde)]
    congelar = dobra_congelada(_ms(a.congelar)) if a.congelar else None
    holdout = _ms(a.holdout_desde)
    novos = _ms(a.novos_desde) if a.novos_desde else None
    meses_teste = [pd.Timestamp(d.teste[0], unit="ms").strftime("%Y-%m") for d in dobras_]
    log(f"{len(dobras_)} dobras de teste: {meses_teste}; congelada: {a.congelar or 'nenhuma'}")
    del fim_ms
    todas_ops, escolhas, congelados = [], [], []
    for nome, exp in (("15m", Expiracao.M15), ("30m", Expiracao.M30)):
        if nome not in a.expiracoes:
            continue
        r = avaliar(
            dados, EXNOVA.regras[exp], nome, a.payout, dobras_, congelar, holdout, log, novos
        )
        todas_ops += r.operacoes
        escolhas += r.escolhas
        if r.congelado:
            congelados.append(r.congelado)
        gc.collect()
    if a.verificar_limiares:
        from sinais.vantagem.protocolo import LIMIARES_REGISTRADOS, verificar_limiares

        registrados = {k: v for k, v in LIMIARES_REGISTRADOS.items() if k[0] == a.ativo}
        if not LIMIARES_REGISTRADOS:
            problemas = ["nenhum limiar registrado no código"]
        else:
            problemas = verificar_limiares(congelados, registrados) if registrados else []
        if problemas:
            print("REPRODUÇÃO FALHOU: limiares diferentes dos registrados:", *problemas, sep="\n")
            raise SystemExit(2)
        log(f"{a.ativo}: limiares do mês-canário reproduzidos ({len(registrados)} valores)")
    # situações (15m): tabela de eventos para a meta-rotulagem na consolidação
    regra15 = EXNOVA.regras[Expiracao.M15]
    linhas = preparar_linhas(dados, regra15)
    ev = eventos[~eventos["conflito"].to_numpy()]
    por_decisao = pd.Series(np.arange(len(linhas.q)), index=linhas.q["decisao"].to_numpy())
    idx_ev = por_decisao.reindex(ev["decisao"].to_numpy()).to_numpy()
    ok = ~np.isnan(idx_ev)
    ev, idx = ev[ok], idx_ev[ok].astype("int64")
    pos = linhas.pos[idx]
    x_ev = np.hstack([_x(dados, linhas, idx, True), x_radar[pos], x_sit[pos]]).astype("float32")
    atr_serie = pd.Series(dados.atr, index=decisoes)
    q_ev = linhas.q.iloc[idx].reset_index(drop=True)
    meta = imediata(
        q_ev.assign(direcao=ev["direcao"].to_numpy()), dados.precos, regra15, atr_serie
    ).assign(ativo=a.ativo, familia=ev["situacao"].to_numpy(), exp="15m")
    cols_meta = ["ativo", "familia", "exp", "decisao", "slot", "direcao", "alvo", "resultado",
                 "preco_decisao", "preco_entrada", "preco_vencimento", "banda", "atr",
                 "min_restantes"]  # fmt: skip
    meta[cols_meta].to_csv(saida / "situacoes_meta.csv.gz", index=False)
    np.savez_compressed(saida / "situacoes_x.npz", x=x_ev)
    ops = pd.concat(todas_ops, ignore_index=True) if todas_ops else pd.DataFrame()
    ops.to_csv(saida / "operacoes.csv.gz", index=False)
    if len(ops):
        from sinais.vantagem.transferencia import fechamento_no_fim
        from sinais.vantagem.transferencia import tabela as tabela_transferencia

        cortes = {n: EXNOVA.regras[e].corte_ms for n, e in (("15m", Expiracao.M15),
                                                           ("30m", Expiracao.M30))}  # fmt: skip
        transf = tabela_transferencia(
            ops, dados.precos, fechamento_no_fim(df_1m),
            None if indice is None else fechamento_no_fim(indice), cortes,
        )  # fmt: skip
        transf.to_csv(saida / "transferencia.csv", index=False)
        log(f"{a.ativo}: diagnóstico de transferência com {len(transf)} linhas")
    info: dict[str, Any] = {
        "ativo": a.ativo, "lacunas": lacunas, "colunas_fs2": n_fs2, "colunas_fs3": n_fs3,
        "cobertura_fs3": cobertura_fs3, "eventos_situacoes": int(len(meta)),
        "escolhas": escolhas, "congelados": congelados,
    }  # fmt: skip
    (saida / "info.json").write_text(json.dumps(info, default=str, ensure_ascii=False))
    log(f"{a.ativo}: {len(ops)} operações gravadas; {len(meta)} eventos de situação")
    if a.fumaca:
        cont = ops.groupby(["exp", "config", "nivel"]).size() if len(ops) else "vazio"
        print("FUMAÇA (sem taxas):", cont, sep="\n")
        print("cobertura fs-3:", cobertura_fs3)


def _exportar_modelo(a: argparse.Namespace, dados: Any, log: Any) -> None:  # pragma: no cover
    """Treina o primário B das candidatas T1–T3 (treino 6 meses + calibração 1 mês terminando em
    ``--congelar``) e grava no registro: ``<pasta>/<ativo>/<exp>/vantagem-vivo``."""
    from sinais.modelos.registro import Registro
    from sinais.vantagem.avaliacao import dobra_congelada
    from sinais.vantagem.vivo import VERSAO_ARTEFATO, treinar_artefato

    registro = Registro(a.exportar_modelo)
    for nome, exp in (("15m", Expiracao.M15), ("30m", Expiracao.M30)):
        if nome not in a.expiracoes:
            continue
        art = treinar_artefato(
            dados, EXNOVA.regras[exp], dobra_congelada(_ms(a.congelar)),
            dados.nomes_fs2, dados.nomes_fs3,
        )  # fmt: skip
        registro.salvar(
            dados.ativo, nome, VERSAO_ARTEFATO, art, {**art["meta"], "limiares": art["limiares"]}
        )
        log(f"{dados.ativo} {nome}: artefato ao vivo gravado ({art['meta']['linhas_treino']} lin.)")


def _consolidar(a: argparse.Namespace) -> None:  # pragma: no cover - dados reais
    from sinais.vantagem.avaliacao import dobras_fase, rotulo_conjunto
    from sinais.vantagem.relatorio import gerar
    from sinais.vantagem.situacoes_meta import avaliar_familias

    log = _Relogio()
    ops, metas, xs, escolhas, congelados, infos = [], [], [], [], [], []
    transf: list[pd.DataFrame] = []
    for pasta in a.entrada:
        p = Path(pasta)
        ops.append(pd.read_csv(p / "operacoes.csv.gz"))
        metas.append(pd.read_csv(p / "situacoes_meta.csv.gz"))
        xs.append(np.load(p / "situacoes_x.npz")["x"])
        info = json.loads((p / "info.json").read_text())
        escolhas += info.pop("escolhas")
        congelados += info.pop("congelados")
        infos.append(info)
        if (p / "transferencia.csv").exists():
            transf.append(pd.read_csv(p / "transferencia.csv"))
    todas = pd.concat(ops, ignore_index=True)
    meta = pd.concat(metas, ignore_index=True)
    x = np.vstack(xs)
    fim_excl = int(pd.Timestamp(f"{a.fim}-01", tz="UTC").to_period("M").end_time.value // 10**6) + 1
    dobras_ = [d for d in dobras_fase(_ms(a.inicio), fim_excl) if d.teste[0] >= _ms(a.testes_desde)]
    mes_de = {d.teste[0]: pd.Timestamp(d.teste[0], unit="ms").strftime("%Y-%m") for d in dobras_}
    sit = avaliar_familias(meta, x, dobras_, mes_de)
    if not sit.empty:
        novos = _ms(a.novos_desde) if a.novos_desde else None
        sit["conjunto"] = [
            rotulo_conjunto(int(t), _ms(a.holdout_desde), novos)
            for t in sit["mes"].map(lambda m: _ms(str(m)))
        ]
        todas = pd.concat([todas, sit], ignore_index=True)
    log(f"consolidação: {len(todas)} registros")
    if a.fumaca:
        print("FUMAÇA (sem taxas):", todas.groupby(["exp", "config", "nivel"]).size(), sep="\n")
        for i in infos:
            print(json.dumps(i, ensure_ascii=False)[:2000])
        return
    hip = {
        "fonte": "data.binance.vision: spot 1m e 1 s; USD-M klines 1m, premiumIndexKlines 1m, "
        f"fundingRate, metrics (5 min), bookDepth; {a.inicio} a {a.fim}",
        "pré-registro": "docs/laboratorio/2026-11-29-vantagem-15m-pre-registro.md "
        "(+ emendas 1 e 2)",
        "execução": "entrada decisão + 2..10 s (hash), tolerância 0,5 × ATR, vencimento da Exnova, "
        "preço de 1 s, uma operação por slot; payout " + str(a.payout),
        "lacunas e cobertura": json.dumps(infos, ensure_ascii=False, default=str),
    }
    texto = gerar(
        todas, escolhas, congelados, a.payout, hip,
        pd.concat(transf, ignore_index=True) if transf else None,
    )  # fmt: skip
    saida: Path = a.saida
    saida.mkdir(parents=True, exist_ok=True)
    (saida / "relatorio.md").write_text(texto, encoding="utf-8")
    print(texto)


def main() -> None:  # pragma: no cover
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="modo", required=True)
    pa = sub.add_parser("ativo")
    pa.add_argument("--ativo", required=True)
    pc = sub.add_parser("consolidar")
    pc.add_argument("--entrada", nargs="+", required=True)
    for q in (pa, pc):
        q.add_argument("--inicio", default=INICIO_PADRAO)
        q.add_argument("--fim", default=FIM_PADRAO)
        q.add_argument("--holdout-desde", default="2026-08")
        q.add_argument("--novos-desde", default="2026-11", help="meses novos (confirmatória)")
        q.add_argument("--payout", type=float, default=0.86)
        q.add_argument("--saida", type=Path, default=Path("saida"))
        q.add_argument("--fumaca", action="store_true")
        q.add_argument(
            "--testes-desde", default="2000-01", help="só dobras com teste a partir daqui"
        )
    pa.add_argument(
        "--exportar-modelo", type=Path, default=None,
        help="pasta do registro: grava o artefato ao vivo (T1–T3) treinado até --congelar",
    )  # fmt: skip
    pa.add_argument("--congelar", default="2026-11")
    pa.add_argument("--expiracoes", nargs="+", default=["15m", "30m"])
    pa.add_argument(
        "--verificar-limiares",
        action="store_true",
        help="para a rodada se os limiares do mês-canário diferirem dos registrados",
    )
    a = p.parse_args()
    if a.modo == "ativo":
        asyncio.run(_ativo(a))
    else:
        _consolidar(a)


if __name__ == "__main__":  # pragma: no cover
    main()
