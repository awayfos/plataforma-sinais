"""Curva acerto × cobertura, faixa incerta, comparações pareadas e BH (Fase 6d)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import binomtest

from sinais.backtest.metricas import benjamini_hochberg, pvalor_acima_equilibrio, wilson
from sinais.corretoras.regras import ponto_equilibrio

N_MIN_SIGNIFICATIVO = 300
MIN_OPS_MES = 10


@dataclass(frozen=True)
class Linha:
    config: str
    ativo: str
    nivel: str
    n: int  # decididas (WIN + LOSS)
    empates: int
    wins: int
    ops_dia: float
    taxa: float
    wilson_inf: float
    wilson_sup: float
    ve: float  # valor esperado por operação liquidada (empate = 0)
    meses_acima: float
    pvalor: float
    frac_incerta: float
    taxa_pessimista: float
    bh: bool = False
    familia: str = ""


def resumo(
    ops: pd.DataFrame,
    payout: float,
    dias: float,
    config: str = "",
    ativo: str = "",
    nivel: str = "",
) -> Linha:
    r = ops["resultado"].to_numpy()
    w, lo, ti = int((r == "WIN").sum()), int((r == "LOSS").sum()), int((r == "TIE").sum())
    n = w + lo
    p_eq = ponto_equilibrio(payout)
    inf, sup = wilson(w, n)
    taxa = w / n if n else math.nan
    ve = (w * payout - lo) / (n + ti) if (n + ti) else math.nan
    meses = []
    if len(ops):
        for _, g in ops.groupby("mes"):
            rg = g["resultado"].to_numpy()
            wg, lg = (rg == "WIN").sum(), (rg == "LOSS").sum()
            if wg + lg >= MIN_OPS_MES:
                meses.append(wg / (wg + lg) > p_eq)
    pv = ops["preco_vencimento"].to_numpy(dtype="float64")
    delta = np.abs(pv - ops["preco_entrada"].to_numpy(dtype="float64"))
    incerta = delta <= ops["banda"].to_numpy(dtype="float64") if len(ops) else np.zeros(0, bool)
    w_fora = int(((r == "WIN") & ~incerta).sum())
    den_pess = n + int(((r == "TIE") & incerta).sum())
    return Linha(
        config=config,
        ativo=ativo,
        nivel=nivel,
        n=n,
        empates=ti,
        wins=w,
        ops_dia=(n + ti) / dias if dias else math.nan,
        taxa=taxa,
        wilson_inf=inf,
        wilson_sup=sup,
        ve=ve,
        meses_acima=float(np.mean(meses)) if meses else math.nan,
        pvalor=pvalor_acima_equilibrio(w, n, p_eq),
        frac_incerta=float(incerta.mean()) if len(ops) else math.nan,
        taxa_pessimista=w_fora / den_pess if den_pess else math.nan,
    )


def dias_dos_meses(meses: Sequence[str]) -> float:
    return float(sum(pd.Period(m, "M").days_in_month for m in set(meses)))


def curva(
    ops: pd.DataFrame,
    payout: float,
    dias: float,
    configs: Sequence[str],
    ativos: Sequence[str],
    somar_ativos: bool = True,
) -> list[Linha]:
    """Uma linha por configuração × ativo × nível (e BTC + ETH somados, se pedido)."""
    saida = []
    grupos = [(a, [a]) for a in ativos] + ([("BTC+ETH", list(ativos))] if somar_ativos else [])
    for cfg in configs:
        oc = ops[ops["config"] == cfg]
        for nivel in pd.unique(oc["nivel"]):
            on = oc[oc["nivel"] == nivel]
            for nome, lista in grupos:
                sel = on[on["ativo"].isin(lista)]
                saida.append(resumo(sel, payout, dias, cfg, nome, str(nivel)))
    return saida


def aplicar_bh(linhas: list[Linha], familia: str, q: float = 0.05) -> list[Linha]:
    """BH sobre as linhas dadas (a família inteira, inclusive as que não têm operações: p = 1)."""
    from dataclasses import replace

    p = [1.0 if math.isnan(x.pvalor) else x.pvalor for x in linhas]
    passa = benjamini_hochberg(p, q) if p else []
    return [replace(x, bh=bool(b), familia=familia) for x, b in zip(linhas, passa, strict=True)]


@dataclass(frozen=True)
class Pareado:
    nome: str
    comuns: int
    taxa_1: float
    taxa_2: float
    discordantes_1: int  # só 1 ganhou
    discordantes_2: int
    pvalor: float  # McNemar exato (bilateral)


def pareado(nome: str, a: pd.DataFrame, b: pd.DataFrame) -> Pareado:
    """Compara duas variantes nos slots em que as duas operaram (mesmo ativo e slot)."""
    chave = ["ativo", "slot"]
    x = a[a["resultado"].isin(["WIN", "LOSS"])][[*chave, "resultado"]]
    y = b[b["resultado"].isin(["WIN", "LOSS"])][[*chave, "resultado"]]
    m = x.merge(y, on=chave, suffixes=("_1", "_2"))
    w1 = (m["resultado_1"] == "WIN").to_numpy()
    w2 = (m["resultado_2"] == "WIN").to_numpy()
    d1, d2 = int((w1 & ~w2).sum()), int((~w1 & w2).sum())
    p = binomtest(d1, d1 + d2, 0.5).pvalue if d1 + d2 else math.nan
    n = len(m)
    return Pareado(
        nome,
        n,
        float(w1.mean()) if n else math.nan,
        float(w2.mean()) if n else math.nan,
        d1,
        d2,
        float(p),
    )


def melhor_celula(linhas: list[Linha], nivel: str | None = None) -> Linha | None:
    """A linha de maior taxa (com ao menos 1 operação), opcionalmente num nível. Escolha depois de
    ver o teste: viés de seleção (Emenda 1, E1.2)."""
    cand = [x for x in linhas if x.n > 0 and (nivel is None or x.nivel == nivel)]
    return max(cand, key=lambda x: (x.taxa, x.n)) if cand else None
