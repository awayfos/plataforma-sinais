"""Regras puras do modo treino: vencimento pela regra da Exnova, liquidação e estatísticas.

- **Entrada simulada**: ``corte + LATENCIA_MS`` (a decisão nunca entra no próprio instante do
  fechamento, design §13.1). O preço de entrada é o fechamento do último candle de 1m visível.
- **Vencimento**: alinhado ao relógio com prazo de compra (``EXNOVA.regras``). 15 min confirmado
  pelo cliente (compra até 5 min antes); 5 e 30 min seguem a hipótese cadastrada.
- **Preço no vencimento**: fechamento do candle de 1m que termina no vencimento (resolução de
  1 minuto: o histórico do treino é ``candles_1m``).
- **Resultado**: WIN, LOSS, EMPATE (devolve o valor), SEM_DADO (sem o candle) ou NAO_OPEROU.
- **Estatísticas**: taxa = vitórias / (vitórias + derrotas), intervalo de Wilson 95% e ponto de
  equilíbrio ``1 / (1 + payout)``.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from sinais.core.dominio import EXPIRACAO_POR_ROTULO
from sinais.core.tempo import InstanteMs
from sinais.corretoras.regras import EXNOVA, ponto_equilibrio

type DecisaoTreino = Literal["COMPRA", "VENDA", "NAO_OPERAR"]
type ResultadoTreino = Literal["WIN", "LOSS", "EMPATE", "SEM_DADO", "NAO_OPEROU"]
type ExpiracaoTreino = Literal["5m", "15m", "30m"]
type TempoTreino = Literal["1m", "5m", "15m"]

EXPIRACOES_TREINO: tuple[ExpiracaoTreino, ...] = ("5m", "15m", "30m")
TEMPOS_TREINO: tuple[TempoTreino, ...] = ("1m", "5m", "15m")
LATENCIA_MS = 2_000
PAYOUT_PADRAO = 0.86  # menor payout informado pelo cliente para a Exnova (86% a 89%)
AMOSTRA_MINIMA = 30
_Z95 = 1.959964


def vencimento(expiracao: ExpiracaoTreino, corte: InstanteMs) -> InstanteMs:
    regra = EXNOVA.regras[EXPIRACAO_POR_ROTULO[expiracao]]
    return regra.vencimento_para(corte + LATENCIA_MS)


def vencimentos(corte: InstanteMs) -> dict[ExpiracaoTreino, InstanteMs]:
    return {e: vencimento(e, corte) for e in EXPIRACOES_TREINO}


def liquidar(decisao: DecisaoTreino, entrada: Decimal, final: Decimal | None) -> ResultadoTreino:
    if decisao == "NAO_OPERAR":
        return "NAO_OPEROU"
    if final is None:
        return "SEM_DADO"
    if final == entrada:
        return "EMPATE"
    subiu = final > entrada
    return "WIN" if subiu == (decisao == "COMPRA") else "LOSS"


def wilson(acertos: int, n: int, z: float = _Z95) -> tuple[float | None, float | None]:
    if n == 0:
        return None, None
    p = acertos / n
    den = 1 + z * z / n
    centro = (p + z * z / (2 * n)) / den
    margem = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, centro - margem), min(1.0, centro + margem)


@dataclass(frozen=True, slots=True)
class Estatisticas:
    rodadas: int
    operadas: int
    vitorias: int
    derrotas: int
    empates: int
    sem_dado: int
    nao_operar: int
    taxa: float | None
    wilson_inf: float | None
    wilson_sup: float | None
    payout: float
    equilibrio: float
    valor_esperado: float | None
    sequencia_atual: int
    melhor_sequencia: int
    veredito: Literal["sem_dados", "amostra_pequena", "acima", "abaixo", "inconclusivo"]


def estatisticas(resultados: Sequence[ResultadoTreino], payout: float) -> Estatisticas:
    """``resultados`` em ordem cronológica de resposta."""
    v = sum(r == "WIN" for r in resultados)
    d = sum(r == "LOSS" for r in resultados)
    e = sum(r == "EMPATE" for r in resultados)
    decididas = v + d
    taxa = v / decididas if decididas else None
    inf, sup = wilson(v, decididas)
    p_eq = ponto_equilibrio(payout)
    seq = melhor = 0
    for r in resultados:
        if r == "WIN":
            seq += 1
            melhor = max(melhor, seq)
        elif r == "LOSS":
            seq = 0
    if decididas == 0:
        veredito: Literal["sem_dados", "amostra_pequena", "acima", "abaixo", "inconclusivo"] = (
            "sem_dados"
        )
    elif decididas < AMOSTRA_MINIMA:
        veredito = "amostra_pequena"
    elif inf is not None and inf > p_eq:
        veredito = "acima"
    elif sup is not None and sup < p_eq:
        veredito = "abaixo"
    else:
        veredito = "inconclusivo"
    return Estatisticas(
        rodadas=len(resultados),
        operadas=v + d + e,
        vitorias=v,
        derrotas=d,
        empates=e,
        sem_dado=sum(r == "SEM_DADO" for r in resultados),
        nao_operar=sum(r == "NAO_OPEROU" for r in resultados),
        taxa=taxa,
        wilson_inf=inf,
        wilson_sup=sup,
        payout=payout,
        equilibrio=p_eq,
        valor_esperado=None if taxa is None else taxa * payout - (1 - taxa),
        sequencia_atual=seq,
        melhor_sequencia=melhor,
        veredito=veredito,
    )
