"""Estatística prequencial honesta: cada operação foi pontuada pelos pesos de ANTES dela, então a
taxa abaixo é fora da amostra por construção. Wilson contra o equilíbrio do payout."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations
from typing import Any

from sinais.backtest.metricas import wilson
from sinais.core.dominio import Expiracao

DECIDIDAS = ("WIN", "LOSS")


@dataclass(frozen=True, slots=True)
class OperacaoIA:
    id: str
    simbolo: str
    direcao: int  # +1 compra, −1 venda (papel)
    expiracao: Expiracao
    razoes: list[dict[str, Any]]  # {id, sinal, forca, texto, peso?}
    pontuacao: float
    p_prevista: float
    pesos_versao: int
    resultado: str | None = None
    texto: str = ""
    decisao_t: int = 0
    entrada_t: int = 0
    vencimento_t: int = 0
    preco_referencia: str = ""
    # Preço do último negócio ao vivo até ``entrada_t`` (regra de entrada pré-registrada).
    preco_entrada_tick: str | None = None
    preco_final: str | None = None
    preco_entrada: str | None = None  # do liquidador (só o repositório em memória o guarda)
    aprendida: bool = False


@dataclass(frozen=True, slots=True)
class LinhaRazao:
    razao: str
    n: int
    wins: int
    taxa: float


@dataclass(frozen=True, slots=True)
class LinhaCombinacao:
    razoes: tuple[str, ...]
    n: int
    wins: int
    taxa: float


@dataclass(frozen=True, slots=True)
class Resumo:
    n: int
    wins: int
    taxa: float
    wilson_inf: float
    wilson_sup: float
    equilibrio: float
    brier: float
    abertas: int
    empates: int
    por_razao: list[LinhaRazao]
    por_combinacao: list[LinhaCombinacao]


def _taxa(w: int, n: int) -> float:
    return w / n if n else math.nan


def resumo(ops: Sequence[OperacaoIA], payout: float, minimo_combinacao: int = 5) -> Resumo:
    decididas = [o for o in ops if o.resultado in DECIDIDAS]
    wins = sum(1 for o in decididas if o.resultado == "WIN")
    n = len(decididas)
    lo, hi = wilson(wins, n)
    brier = (
        sum((o.p_prevista - (1.0 if o.resultado == "WIN" else 0.0)) ** 2 for o in decididas) / n
        if n
        else math.nan
    )
    por: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    comb: dict[tuple[str, ...], list[int]] = defaultdict(lambda: [0, 0])
    for o in decididas:
        ganhou = 1 if o.resultado == "WIN" else 0
        ids = sorted({r["id"] for r in o.razoes if r["sinal"] * o.direcao > 0})  # as que apoiaram
        for i in ids:
            por[i][0] += 1
            por[i][1] += ganhou
        for par in combinations(ids, 2):
            comb[par][0] += 1
            comb[par][1] += ganhou
    return Resumo(
        n=n,
        wins=wins,
        taxa=_taxa(wins, n),
        wilson_inf=lo,
        wilson_sup=hi,
        equilibrio=1.0 / (1.0 + payout),
        brier=brier,
        abertas=sum(1 for o in ops if o.resultado is None),
        empates=sum(1 for o in ops if o.resultado == "EMPATE"),
        por_razao=sorted(
            (LinhaRazao(k, v[0], v[1], _taxa(v[1], v[0])) for k, v in por.items()),
            key=lambda x: (-x.n, x.razao),
        ),
        por_combinacao=sorted(
            (
                LinhaCombinacao(k, v[0], v[1], _taxa(v[1], v[0]))
                for k, v in comb.items()
                if v[0] >= minimo_combinacao
            ),
            key=lambda x: (-x.n, x.razoes),
        ),
    )
