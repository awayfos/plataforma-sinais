"""Liquidação ao vivo pela regra da Exnova (design §12.8).

Preço num instante ``t``: fechamento do candle de 1 s mais recente que termina em
``(t − tolerância, t]``; sem ele, só em fronteira de minuto, a abertura do 1m que começa em ``t``
(ou o fechamento do que termina em ``t``). Sem preço: ``SEM_DADO`` (fora das estatísticas de
acerto). Empate devolve o valor e também fica fora da taxa.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from enum import StrEnum

from sinais.core.dominio import Direcao
from sinais.core.tempo import InstanteMs
from sinais.dados.modelos import Candle

TOLERANCIA_MS = 2000
_M = 60_000


class ResultadoOperacao(StrEnum):
    WIN = "WIN"
    LOSS = "LOSS"
    EMPATE = "EMPATE"
    SEM_DADO = "SEM_DADO"


def preco_no_instante(
    velas_1s: Sequence[Candle],
    velas_1m: Sequence[Candle],
    t: InstanteMs,
    tolerancia_ms: int = TOLERANCIA_MS,
) -> Decimal | None:
    melhor: Candle | None = None
    for v in velas_1s:
        fim = v.abertura + v.intervalo_ms
        if t - tolerancia_ms < fim <= t and (melhor is None or v.abertura > melhor.abertura):
            melhor = v
    if melhor is not None:
        return melhor.fechamento
    if t % _M:
        return None
    for v in velas_1m:
        if v.abertura == t:
            return v.abertura_preco
    for v in velas_1m:
        if v.abertura + _M == t:
            return v.fechamento
    return None


def liquidar_operacao(
    direcao: Direcao, entrada: Decimal | None, final: Decimal | None
) -> ResultadoOperacao:
    if entrada is None or final is None:
        return ResultadoOperacao.SEM_DADO
    if final == entrada:
        return ResultadoOperacao.EMPATE
    subiu = final > entrada
    ganhou = subiu if direcao is Direcao.COMPRA else not subiu
    return ResultadoOperacao.WIN if ganhou else ResultadoOperacao.LOSS
