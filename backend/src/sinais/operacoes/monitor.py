"""Desligamento automático (design §12.9 e §9b.4 do motor de situações).

Nos últimos ``n`` sinais públicos **decididos** (WIN/LOSS; empate e SEM_DADO não contam):
Wilson 95% superior < p* → desliga a estratégia (volta ao modo sombra) e alerta o admin;
Wilson inferior < p* → só alerta. Antes de ``n`` decididos não há decisão.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from sinais.backtest.metricas import wilson
from sinais.corretoras.regras import ponto_equilibrio
from sinais.operacoes.liquidacao import ResultadoOperacao

N_MONITOR = 100


@dataclass(frozen=True, slots=True)
class DecisaoTrava:
    desligar: bool
    alertar: bool
    n: int
    wilson_inf: float | None
    wilson_sup: float | None
    p_estrela: float


def avaliar_trava(
    resultados: Sequence[ResultadoOperacao], payout: float, n: int = N_MONITOR
) -> DecisaoTrava:
    """``resultados`` em ordem cronológica (o mais novo por último)."""
    decididos = [r for r in resultados if r in (ResultadoOperacao.WIN, ResultadoOperacao.LOSS)]
    ultimos = decididos[-n:]
    p = ponto_equilibrio(payout)
    if len(ultimos) < n:
        return DecisaoTrava(False, False, len(ultimos), None, None, p)
    wins = sum(1 for r in ultimos if r is ResultadoOperacao.WIN)
    inf, sup = wilson(wins, len(ultimos))
    return DecisaoTrava(sup < p, inf < p, len(ultimos), inf, sup, p)
