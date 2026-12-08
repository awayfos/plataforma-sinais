"""Slots e linhas de decisão dentro da janela de compra (Fase 6d).

Um **slot** é um vencimento E da grade da Exnova. As decisões possíveis são os fechamentos de minuto
d com ``vencimento(d) = E`` e ``E − d ≤ grade`` cuja entrada mais tardia (d + 10 s) ainda cabe no
prazo de compra: no 15m, d = E − 15, …, E − 6 min (10 por slot); no 30m (corte de 10 min), E − 30,
…, E − 11.

O rótulo usa a entrada da Fase 6c (decisão + 2..10 s, sorteio por hash do instante) e o vencimento
E: ``alvo`` = 1 se o preço em E supera o da entrada, 0 se fica abaixo, NaN em empate ou sem preço.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from sinais.backtest.precos import SeriePrecos
from sinais.corretoras.regras import RegraVencimento
from sinais.situacoes.parametros import EXECUCAO
from sinais.situacoes.simulacao import deslocamento_entrada, janela_valida

MINUTO_MS = 60_000


def linhas_janela(decisoes: np.ndarray, regra: RegraVencimento) -> pd.DataFrame:
    """Uma linha por decisão válida: ``pos`` (posição em ``decisoes``), ``decisao``, ``slot`` (= E)
    e ``min_restantes``. Ordenado por decisão."""
    d = np.asarray(decisoes, dtype="int64")
    alvo, valida = janela_valida(d, regra)
    cabe = d + 1000 * EXECUCAO.entrada_max_s <= alvo - regra.corte_ms - 1
    ok = valida & cabe
    pos = np.flatnonzero(ok)
    return pd.DataFrame(
        {
            "pos": pos,
            "decisao": d[ok],
            "slot": alvo[ok],
            "min_restantes": (alvo[ok] - d[ok]) // MINUTO_MS,
        }
    )


def rotular(linhas: pd.DataFrame, precos: SeriePrecos) -> pd.DataFrame:
    """Acrescenta ``entrada_t``, ``preco_decisao``, ``preco_entrada``, ``preco_vencimento`` e
    ``alvo``."""
    d = linhas["decisao"].to_numpy(dtype="int64")
    entrada = d + 1000 * deslocamento_entrada(
        d, EXECUCAO.semente, EXECUCAO.entrada_min_s, EXECUCAO.entrada_max_s
    )
    pe = precos.precos_em(entrada)
    pv = precos.precos_em(linhas["slot"].to_numpy(dtype="int64"))
    alvo = np.where(pv > pe, 1.0, np.where(pv < pe, 0.0, np.nan))
    alvo[np.isnan(pe) | np.isnan(pv)] = np.nan
    return linhas.assign(
        entrada_t=entrada,
        preco_decisao=precos.precos_em(d),
        preco_entrada=pe,
        preco_vencimento=pv,
        alvo=alvo,
    )
