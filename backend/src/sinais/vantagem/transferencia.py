"""Diagnóstico de transferência para o preço da corretora (revisão do PR #22; sem direito a
aprovação).

Para as operações já liquidadas de uma configuração, recalcula o resultado:

- **spot 1m:** preço na decisão e no vencimento = fechamento do candle de 1m do spot que termina
  nesses instantes (aproximação de minuto, para isolar o efeito da fonte);
- **índice 1m:** o mesmo com o ``indexPriceKlines`` de 1m da Binance (cesta de corretoras, mais
  perto de uma cotação agregada como a de uma corretora de opções);
- **atraso:** entrada em decisão + 30/60/120 s (preço de 1 s, sem tolerância), vencimento igual;
  entrada depois do prazo de compra fica fora;
- **reserva de preço:** fração de entradas e vencimentos cujo preço de 1 s veio do candle de reserva
  (até 2 s antes), não do candle exato.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from sinais.backtest.precos import SeriePrecos
from sinais.situacoes.parametros import EXECUCAO
from sinais.situacoes.simulacao import deslocamento_entrada

ATRASOS_S = (30, 60, 120)
_MINUTO_MS = 60_000


def _taxa(pe: np.ndarray, pv: np.ndarray, direcao: np.ndarray) -> tuple[float, int]:
    m = (pv - pe) * direcao
    ok = np.isfinite(m) & (m != 0)
    n = int(ok.sum())
    return (float((m[ok] > 0).mean()) if n else float("nan")), n


def fechamento_no_fim(df_1m: pd.DataFrame) -> pd.Series:
    """Fechamento indexado pelo instante em que o candle de 1m termina."""
    return pd.Series(
        df_1m["c"].to_numpy(dtype="float64"),
        index=df_1m.index.to_numpy(dtype="int64") + _MINUTO_MS,
    )


def diagnosticar(
    ops: pd.DataFrame,
    precos_1s: SeriePrecos,
    spot_fim: pd.Series,
    indice_fim: pd.Series | None,
    corte_ms: int,
) -> dict[str, float]:
    d = ops["decisao"].to_numpy(dtype="int64")
    venc = ops["slot"].to_numpy(dtype="int64")
    dirc = ops["direcao"].to_numpy(dtype="int64")
    pe = ops["preco_entrada"].to_numpy(dtype="float64")
    pv = ops["preco_vencimento"].to_numpy(dtype="float64")
    saida: dict[str, float] = {}
    saida["taxa_oficial"], saida["n_oficial"] = _taxa(pe, pv, dirc)
    sd = spot_fim.reindex(d).to_numpy()
    sv = spot_fim.reindex(venc).to_numpy()
    saida["taxa_spot_1m"], saida["n_spot_1m"] = _taxa(sd, sv, dirc)
    if indice_fim is not None:
        idd = indice_fim.reindex(d).to_numpy()
        iv = indice_fim.reindex(venc).to_numpy()
        saida["taxa_indice_1m"], saida["n_indice_1m"] = _taxa(idd, iv, dirc)
        with np.errstate(invalid="ignore"):
            lado_ofi = np.sign((pv - pe) * dirc)
            lado_ind = np.sign((iv - idd) * dirc)
        ok = np.isfinite(lado_ofi) & np.isfinite(lado_ind) & (lado_ofi != 0) & (lado_ind != 0)
        saida["frac_lado_diferente_indice"] = float((lado_ofi[ok] != lado_ind[ok]).mean())
    prazo = venc - corte_ms - 1
    for a in ATRASOS_S:
        entrada = d + 1000 * a
        dentro = entrada <= prazo
        p = precos_1s.precos_em(entrada)
        p[~dentro] = np.nan
        saida[f"taxa_atraso_{a}s"], saida[f"n_atraso_{a}s"] = _taxa(p, pv, dirc)
        saida[f"fora_janela_atraso_{a}s"] = float((~dentro).sum())
    entrada_ofi = d + 1000 * deslocamento_entrada(
        d, EXECUCAO.semente, EXECUCAO.entrada_min_s, EXECUCAO.entrada_max_s
    )
    saida["frac_reserva_entrada"] = (
        float((~precos_1s.exatos_em(entrada_ofi)).mean()) if len(d) else 0
    )
    saida["frac_reserva_vencimento"] = float((~precos_1s.exatos_em(venc)).mean()) if len(d) else 0
    return saida


def tabela(
    ops: pd.DataFrame,
    precos_1s: SeriePrecos,
    spot_fim: pd.Series,
    indice_fim: pd.Series | None,
    cortes_ms: dict[str, int],
    configs: tuple[str, ...] = ("B",),
) -> pd.DataFrame:
    """Uma linha por expiração × configuração × nível × conjunto."""
    linhas = []
    sel = ops[ops["config"].isin(configs)]
    for chave, g in sel.groupby(["ativo", "exp", "config", "nivel", "conjunto"]):
        ativo, exp, cfg, nivel, conj = chave
        r = diagnosticar(g, precos_1s, spot_fim, indice_fim, cortes_ms[str(exp)])
        linhas.append(
            {"ativo": ativo, "exp": exp, "config": cfg, "nivel": nivel, "conjunto": conj, **r}
        )
    return pd.DataFrame(linhas)
