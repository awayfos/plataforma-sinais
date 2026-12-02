"""Relatório da Fase 6d (markdown impresso no log do Actions)."""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import replace
from typing import Any

import pandas as pd

from sinais.backtest.metricas import wilson
from sinais.corretoras.regras import ponto_equilibrio
from sinais.vantagem.cartao import montar_cartao
from sinais.vantagem.curva import (
    N_MIN_SIGNIFICATIVO,
    Linha,
    aplicar_bh,
    curva,
    dias_dos_meses,
    melhor_celula,
    pareado,
    resumo,
)

ATIVOS = ("BTCUSDT", "ETHUSDT")
NIVEIS_FAMILIA = ("20%", "10%", "5%", "2%")
ORDEM_NIVEIS = ("50%", "20%", "10%", "5%", "2%", "1%", "regra", "todos", "celula", "meta 50%")


def _pct(x: float) -> str:
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.2f}%"


def _num(x: float, casas: int = 2) -> str:
    return "—" if math.isnan(x) else f"{x:.{casas}f}"


def _p(x: float) -> str:
    return "—" if math.isnan(x) else (f"{x:.2g}" if x < 0.01 else f"{x:.3f}")


CABECALHO = [
    "| Config | Ativo | Nível | Ops/dia | n | Taxa | Wilson 95% | VE/op | Meses acima | p | BH "
    "| Faixa incerta | Taxa pessimista |",
    "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
]


def linha_md(x: Linha) -> str:
    aviso = "" if x.n >= N_MIN_SIGNIFICATIVO else " ⚠"
    return (
        f"| {x.config} | {x.ativo} | {x.nivel} | {_num(x.ops_dia)} | {x.n}{aviso} | {_pct(x.taxa)} "
        f"| {_pct(x.wilson_inf)}–{_pct(x.wilson_sup)} | {_num(100 * x.ve, 1)}% "
        f"| {_pct(x.meses_acima)} | {_p(x.pvalor)} | {'sim' if x.bh else 'não'} "
        f"| {_pct(x.frac_incerta)} | {_pct(x.taxa_pessimista)} |"
    )


def tabela(linhas: Sequence[Linha]) -> list[str]:
    return [*CABECALHO, *(linha_md(x) for x in linhas)]


def _ordenar(linhas: list[Linha]) -> list[Linha]:
    ordem = {n: i for i, n in enumerate(ORDEM_NIVEIS)}
    return sorted(linhas, key=lambda x: (x.config, ordem.get(x.nivel, 99), x.ativo))


def familia_principal(ops: pd.DataFrame, payout: float, dias: float) -> list[Linha]:
    linhas = [
        x
        for x in curva(ops, payout, dias, ["B", "C", "C2", "R"], ATIVOS, somar_ativos=False)
        if x.nivel in NIVEIS_FAMILIA
    ]
    linhas += curva(ops, payout, dias, ["I"], ATIVOS, somar_ativos=False)
    return aplicar_bh(_ordenar(linhas), "15m principal")


def familia_30m(ops: pd.DataFrame, payout: float, dias: float) -> list[Linha]:
    linhas = [
        x
        for x in curva(ops, payout, dias, ["B", "C"], ATIVOS, somar_ativos=False)
        if x.nivel in NIVEIS_FAMILIA
    ]
    return aplicar_bh(_ordenar(linhas), "30m")


def familia_radar(ops: pd.DataFrame, payout: float, dias: float) -> list[Linha]:
    cfgs = sorted(c for c in ops["config"].unique() if str(c).startswith("radar_"))
    return aplicar_bh(_ordenar(curva(ops, payout, dias, cfgs, ATIVOS, False)), "radar")


def candidatas(familia: list[Linha], p_eq: float) -> tuple[list[Linha], str]:
    passaram = [x for x in familia if x.bh]
    if passaram:
        return passaram[:3], "sobreviveram ao BH"
    elegiveis = [
        x
        for x in familia
        if x.n >= N_MIN_SIGNIFICATIVO
        and x.taxa >= p_eq
        and not math.isnan(x.meses_acima)
        and x.meses_acima >= 0.6
    ]
    elegiveis.sort(key=lambda x: -x.wilson_inf)
    return elegiveis[:3], "melhor aposta, sem significância"


def cartao_exemplo(ops: pd.DataFrame, x: Linha, exp_min: int, corte_min: int) -> str:
    sel = ops[(ops["config"] == x.config) & (ops["nivel"] == x.nivel) & (ops["ativo"] == x.ativo)]
    if sel.empty:
        return "(sem operações)"
    u = sel.sort_values("decisao").iloc[-1]
    c = montar_cartao(
        int(u["direcao"]),
        exp_min,
        corte_min,
        float(u["preco_decisao"]),
        float(u["atr"]),
        int(u["slot"]),
        x.taxa,
        x.n,
        wilson(x.wins, x.n),
        float(u["prob"]) if "prob" in u and pd.notna(u["prob"]) else math.nan,
    )
    return c.texto()


# Pré-registro confirmatório:
# docs/laboratorio/2026-12-01-vantagem-15m-pre-registro-confirmatorio.md
# BH a 0,025: Bonferroni entre esta família e a emenda A da Fase 6b, que também testa ETH 15m/30m
Q_CONFIRMATORIA = 0.025
REGISTRADAS = (
    ("15m", "B", "ETHUSDT", "5%"),
    ("15m", "B", "ETHUSDT", "10%"),
    ("30m", "B", "ETHUSDT", "2%"),
)


def secao_confirmatoria(conf: pd.DataFrame, payout: float) -> list[str]:
    """Família confirmatória em meses novos: as 3 linhas registradas, BH sobre as 3 e os critérios
    do projeto (§13.3)."""
    if conf.empty:
        return []
    p_eq = ponto_equilibrio(payout)
    meses = sorted(conf["mes"].unique().tolist())
    dias = dias_dos_meses(meses)
    linhas = []
    for exp, cfg, ativo, nivel in REGISTRADAS:
        sel = conf[(conf["exp"] == exp) & (conf["config"] == cfg) & (conf["ativo"] == ativo)]
        sel = sel[sel["nivel"] == nivel]
        linhas.append(replace(resumo(sel, payout, dias, cfg, ativo, nivel), familia=exp))
    linhas = aplicar_bh(linhas, "confirmatória", q=Q_CONFIRMATORIA)
    s = [
        "",
        f"## CONFIRMATÓRIA em meses novos ({', '.join(meses)}; {dias:.0f} dias)",
        "",
        *tabela(linhas),
        "",
        "| Linha | n ≥ 300 | Wilson inf. > equilíbrio + 1 p.p. | ≥ 70% dos meses acima | BH "
        "| Passa |",
        "|---|---|---|---|---|---|",
    ]
    for (exp, cfg, ativo, nivel), x in zip(REGISTRADAS, linhas, strict=True):
        c = [
            x.n >= N_MIN_SIGNIFICATIVO,
            x.wilson_inf > p_eq + 0.01,
            not math.isnan(x.meses_acima) and x.meses_acima >= 0.7,
            x.bh,
        ]
        s.append(
            f"| {cfg} {ativo} {exp} {nivel} | "
            + " | ".join("sim" if v else "não" for v in c)
            + f" | **{'sim' if all(c) else 'não'}** |"
        )
    return s


def secao_transferencia(t: pd.DataFrame | None) -> list[str]:
    """Diagnóstico (sem direito a aprovação): mesma operação liquidada com o spot 1m, o índice 1m da
    Binance e entrada atrasada; fração de preços de reserva."""
    if t is None or t.empty:
        return []
    s = [
        "",
        "## Transferência para o preço da corretora (DIAGNÓSTICO, sem direito a aprovação)",
        "",
        "Configuração B. Spot 1m e índice 1m: preço na decisão e no vencimento = fechamento do "
        "candle de 1m que termina no instante (aproximação de minuto). Atraso: entrada em decisão "
        "+ 30/60/120 s no 1 s, sem tolerância. Reserva = preço de 1 s tirado do candle de até 2 s "
        "antes.",
        "",
        "| Ativo | Exp. | Nível | Conjunto | n | Oficial (1 s) | Spot 1m | Índice 1m "
        "| Lado diferente (índice) | +30 s | +60 s | +120 s | Reserva entrada "
        "| Reserva vencimento |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    ordem = {n: i for i, n in enumerate(ORDEM_NIVEIS)}
    t = t.assign(_o=t["nivel"].map(ordem)).sort_values(["exp", "ativo", "conjunto", "_o"])

    def g(linha: pd.Series, col: str) -> float:
        return float(linha[col]) if col in linha and pd.notna(linha[col]) else math.nan

    for _, x in t.iterrows():
        s.append(
            f"| {x['ativo']} | {x['exp']} | {x['nivel']} | {x['conjunto']} | {int(x['n_oficial'])} "
            f"| {_pct(g(x, 'taxa_oficial'))} | {_pct(g(x, 'taxa_spot_1m'))} "
            f"| {_pct(g(x, 'taxa_indice_1m'))} | {_pct(g(x, 'frac_lado_diferente_indice'))} "
            f"| {_pct(g(x, 'taxa_atraso_30s'))} | {_pct(g(x, 'taxa_atraso_60s'))} "
            f"| {_pct(g(x, 'taxa_atraso_120s'))} | {_pct(g(x, 'frac_reserva_entrada'))} "
            f"| {_pct(g(x, 'frac_reserva_vencimento'))} |"
        )
    return s


def tabela_recuo(d: pd.DataFrame, payout: float) -> list[str]:
    """Recuo (C2) contra entrada imediata (C) por **candidato** (1º minuto de C no slot): pulos e
    recusas valem 0. ``nao_entrou`` é gravado por dobra (repetido em cada linha da dobra)."""
    saida = [
        "| Ativo | Nível | C: operações | C: taxa | C: VE/op | C2: operações | C2: não entrou "
        "| C2: taxa | C2: VE por candidato |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for ativo in ATIVOS:
        for nivel in ("50%", "20%", "10%", "5%", "2%", "1%"):
            c = d[(d["config"] == "C") & (d["nivel"] == nivel) & (d["ativo"] == ativo)]
            c2 = d[(d["config"] == "C2") & (d["nivel"] == nivel) & (d["ativo"] == ativo)]
            if c.empty or c2.empty:
                continue
            pulos = 0
            if "nao_entrou" in c2:
                pulos = int(c2.groupby("mes")["nao_entrou"].first().fillna(0).sum())

            def contas(o: pd.DataFrame) -> tuple[int, int, int]:
                r = o["resultado"].to_numpy()
                return int((r == "WIN").sum()), int((r == "LOSS").sum()), int((r == "TIE").sum())

            w, lo, t = contas(c)
            w2, l2, t2 = contas(c2)
            ve_c = (w * payout - lo) / max(1, w + lo + t)
            ve_c2 = (w2 * payout - l2) / max(1, w2 + l2 + t2 + pulos)
            saida.append(
                f"| {ativo} | {nivel} | {w + lo + t} | {_pct(w / max(1, w + lo))} "
                f"| {_num(100 * ve_c, 1)}% | {w2 + l2 + t2} | {pulos} "
                f"| {_pct(w2 / max(1, w2 + l2))} | {_num(100 * ve_c2, 1)}% |"
            )
    return saida


def gerar(
    ops: pd.DataFrame,
    escolhas: list[dict[str, Any]],
    congelados: list[dict[str, Any]],
    payout: float,
    hipoteses: dict[str, str],
    transferencia: pd.DataFrame | None = None,
) -> str:
    p_eq = ponto_equilibrio(payout)
    s: list[str] = ["# Fase 6d — vantagem no 15m: resultado da descoberta", ""]
    s += ["## Hipóteses e fonte", ""] + [f"- **{k}:** {v}" for k, v in hipoteses.items()] + [""]
    if ops.empty:
        return "\n".join([*s, "Sem operações."])
    desc = ops[ops["conjunto"] == "descoberta"]
    vis = ops[ops["conjunto"] == "holdout_visto"]
    secoes: dict[str, list[Linha]] = {}
    for exp, exp_min, corte in (("15m", 15, 5), ("30m", 30, 10)):
        d = desc[desc["exp"] == exp]
        if d.empty:
            continue
        dias = dias_dos_meses(d["mes"].unique().tolist())
        fam = familia_principal(d, payout, dias) if exp == "15m" else familia_30m(d, payout, dias)
        secoes[exp] = fam
        s += [f"## {exp}: família pré-registrada (descoberta, {dias:.0f} dias de teste)", ""]
        s += tabela(fam)
        cands, motivo = candidatas(fam, p_eq)
        s += [
            "",
            f"**Candidatas ({motivo}):** "
            + (", ".join(f"{x.config} {x.ativo} {x.nivel}" for x in cands) or "nenhuma"),
            "",
        ]
        for x in cands:
            s.append(
                f"- Cartão ({'validado' if x.bh else 'exemplo, NÃO validado'}): "
                f"`{cartao_exemplo(d, x, exp_min, corte)}`"
            )
        cfgs = sorted(c for c in d["config"].unique() if not str(c).startswith(("radar_", "sit_")))
        completa = _ordenar(curva(d, payout, dias, cfgs, ATIVOS))
        s += ["", f"### {exp}: curva completa acerto × cobertura (inclui diagnósticos)", ""]
        s += tabela(completa)
        s += ["", f"### {exp}: comparações pareadas (mesmo ativo e slot; McNemar exato)", ""]
        s += [
            "| Comparação | Nível | Slots comuns | Taxa 1 | Taxa 2 | Só 1 ganhou | Só 2 ganhou "
            "| p |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for nome, c1, c2 in (
            ("recuo (C2) vs imediata (C)", "C2", "C"),
            ("C vs B", "C", "B"),
            ("B vs A (fs-3)", "B", "A"),
        ):
            for nivel in ("50%", "20%", "10%", "5%"):
                a = d[(d["config"] == c1) & (d["nivel"] == nivel)]
                b = d[(d["config"] == c2) & (d["nivel"] == nivel)]
                pr = pareado(nome, a, b)
                s.append(
                    f"| {nome} | {nivel} | {pr.comuns} | {_pct(pr.taxa_1)} | {_pct(pr.taxa_2)} "
                    f"| {pr.discordantes_1} | {pr.discordantes_2} | {_p(pr.pvalor)} |"
                )
        s += [
            "",
            "Atenção: o pareado C2 × C condiciona aos slots em que o recuo aconteceu (um fato "
            "posterior à entrada imediata) e favorece C2 por construção. A comparação justa é a "
            "de valor esperado por candidato, abaixo.",
            "",
        ]
        s += tabela_recuo(d, payout)
        if exp == "15m":
            rad = familia_radar(d, payout, dias)
            secoes["radar"] = rad
            s += ["", "## Radar dos últimos 15 minutos — tabela condicional (BH sobre 16)", ""]
            s += tabela(rad)
            soma = curva(d, payout, dias, sorted({x.config for x in rad}), ATIVOS, True)
            s += ["", "BTC + ETH somados (diagnóstico):", ""]
            s += tabela([x for x in soma if x.ativo == "BTC+ETH"])
            sit = d[d["config"].astype(str).str.startswith("sit_")]
            if not sit.empty:
                s += [
                    "",
                    "## Situações + meta-rotulagem (ativos e espelhos juntos; diagnóstico)",
                    "",
                ]
                s += tabela(
                    _ordenar(
                        [
                            x
                            for x in curva(
                                sit, payout, dias, sorted(sit["config"].unique()), ATIVOS, True
                            )
                            if x.ativo == "BTC+ETH"
                        ]
                    )
                )
        if not vis[vis["exp"] == exp].empty:
            v = vis[vis["exp"] == exp]
            dv = dias_dos_meses(v["mes"].unique().tolist())
            s += [
                "",
                f"### {exp}: holdout JÁ VISTO 2026-08..10 (reportado uma vez; sem uso em escolhas)",
                "",
            ]
            cf = [c for c in ("B", "C", "C2", "R", "I") if c in set(v["config"])]
            s += tabela([x for x in _ordenar(curva(v, payout, dv, cf, ATIVOS)) if x.nivel != "50%"])
    s += secao_transferencia(transferencia)
    s += secao_confirmatoria(ops[ops["conjunto"] == "confirmatoria"], payout)
    todas = [x for k in ("15m", "30m") for x in secoes.get(k, [])]
    s += [
        "",
        "## Melhor célula fora da amostra (escolhida DEPOIS de ver o teste: viés de seleção)",
        "",
    ]
    niveis_melhor: tuple[tuple[str, str | None], ...] = (
        ("no nível de 1%", "1%"),
        ("em toda a curva", None),
    )
    for rotulo, nivel_m in niveis_melhor:
        d15 = desc[desc["exp"] == "15m"]
        dias15 = dias_dos_meses(d15["mes"].unique().tolist()) if len(d15) else 0
        cfgs = sorted(c for c in d15["config"].unique() if not str(c).startswith("sit_"))
        m = melhor_celula(curva(d15, payout, dias15, cfgs, ATIVOS), nivel_m)
        if m is not None:
            aviso = (
                "" if m.n >= N_MIN_SIGNIFICATIVO else " — **n pequeno demais para significar algo**"
            )
            s.append(
                f"- 15m {rotulo}: {m.config} {m.ativo} {m.nivel}: {_pct(m.taxa)} "
                f"(n = {m.n}, Wilson {_pct(m.wilson_inf)}–{_pct(m.wilson_sup)}){aviso}"
            )
    if todas:
        s.append(f"- Linhas da família com taxa ≥ 70%: {sum(x.taxa >= 0.7 for x in todas if x.n)}")
    s += ["", "## Escolhas por dobra (só treino/calibração)", ""]
    s += [
        "| Ativo | Exp. | Mês de teste | Recuo escolhido | Células de regime | Regra I "
        "| Finalistas I |",
        "|---|---|---|---|---|---|---|",
    ]
    for e in escolhas:
        s.append(
            f"| {e['ativo']} | {e['exp']} | {e['mes']} | {e['recuo']} | {len(e['celulas_regime'])} "
            f"| {e['regra_I']} | {', '.join(e['finalistas_I'])} |"
        )
    s += ["", "## Modelos congelados para o primeiro mês novo (limiares numéricos)", ""]
    for c in congelados:
        s.append(
            f"- {c.get('ativo')} {c.get('exp')} ({c.get('mes')}): recuo = {c.get('recuo')}; "
            f"regra I = {c.get('regra_I')}; limiares = {json.dumps(c.get('limiares'))}"
        )
    return "\n".join(s) + "\n"
