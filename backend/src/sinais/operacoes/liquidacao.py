"""Liquidação ao vivo pela regra da Exnova (design §12.8), igual à simulação pré-registrada.

- Preço de entrada e da decisão: ``preco_tolerante`` = a regra de ``SeriePrecos`` de 1 s
  (fechamento do 1 s mais recente que termina entre ``t − 2 s`` e ``t``).
- Preço do vencimento: ``preco_vencimento`` espera até 60 s pelo 1 s **exato** (abertura + 1 s =
  vencimento); só depois cai para o fechamento do 1m que termina no vencimento, o 1 s tolerante e
  a abertura do 1m que começa nele. Nunca usa um 1 s defasado enquanto o exato pode chegar.
- ``resultado_sinal``: SEM_DADO (sem preço de entrada ou de vencimento) > FORA_DA_TOLERANCIA
  (|entrada − decisão| > 0,5 × ATR14 de 1m) > WIN/LOSS/EMPATE, como ``simular_eventos``.
  FORA_DA_JANELA sai do plano de entrada. Só WIN/LOSS entram na taxa; empate devolve o valor.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from enum import StrEnum

from sinais.core.dominio import Direcao
from sinais.core.tempo import InstanteMs
from sinais.dados.modelos import Candle

TOLERANCIA_MS = 2000
ESPERA_EXATO_MS = 60_000
_M = 60_000


class ResultadoOperacao(StrEnum):
    WIN = "WIN"
    LOSS = "LOSS"
    EMPATE = "EMPATE"
    SEM_DADO = "SEM_DADO"
    FORA_DA_JANELA = "FORA_DA_JANELA"
    FORA_DA_TOLERANCIA = "FORA_DA_TOLERANCIA"


DECIDIDOS = (ResultadoOperacao.WIN, ResultadoOperacao.LOSS)
COM_DADO = (ResultadoOperacao.WIN, ResultadoOperacao.LOSS, ResultadoOperacao.EMPATE)


def preco_tolerante(
    velas_1s: Sequence[Candle], t: InstanteMs, tolerancia_ms: int = TOLERANCIA_MS
) -> Decimal | None:
    melhor: Candle | None = None
    for v in velas_1s:
        fim = v.abertura + v.intervalo_ms
        if t - tolerancia_ms <= fim <= t and (melhor is None or v.abertura > melhor.abertura):
            melhor = v
    return None if melhor is None else melhor.fechamento


def preco_vencimento(
    velas_1s: Sequence[Candle],
    velas_1m: Sequence[Candle],
    t: InstanteMs,
    agora: InstanteMs,
    espera_ms: int = ESPERA_EXATO_MS,
) -> tuple[Decimal | None, bool]:
    """(preço, definitivo). ``definitivo = False``: ainda vale esperar o 1 s exato."""
    for v in velas_1s:
        if v.abertura + v.intervalo_ms == t:
            return v.fechamento, True
    if agora < t + espera_ms:
        return None, False
    if t % _M == 0:
        for v in velas_1m:
            if v.abertura + _M == t:
                return v.fechamento, True
    tolerante = preco_tolerante(velas_1s, t)
    if tolerante is not None:
        return tolerante, True
    if t % _M == 0:
        for v in velas_1m:
            if v.abertura == t:
                return v.abertura_preco, True
    return None, True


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


def recusa_tolerancia(
    p_dec: Decimal | None, p_ent: Decimal | None, tolerancia: Decimal | None
) -> bool:
    if p_dec is None or p_ent is None or tolerancia is None:
        return False
    return abs(p_ent - p_dec) > tolerancia


def resultado_sinal(
    direcao: Direcao,
    p_dec: Decimal | None,
    p_ent: Decimal | None,
    p_venc: Decimal | None,
    tolerancia: Decimal | None,
) -> ResultadoOperacao:
    if p_ent is None or p_venc is None:
        return ResultadoOperacao.SEM_DADO
    if recusa_tolerancia(p_dec, p_ent, tolerancia):
        return ResultadoOperacao.FORA_DA_TOLERANCIA
    return liquidar_operacao(direcao, p_ent, p_venc)
