"""Resumo do modo sombra por estratégia × ativo × expiração × modo: taxa de acerto com Wilson
95% (total e dos últimos 100 decididos) contra o equilíbrio p* do payout vigente."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from sinais.backtest.metricas import wilson
from sinais.core.dominio import ROTULOS_EXPIRACAO, Expiracao
from sinais.corretoras.regras import ponto_equilibrio
from sinais.operacoes.liquidacao import ResultadoOperacao
from sinais.operacoes.modelos import Modo, SinalRegistrado

R = ResultadoOperacao
N_RECENTES = 100


@dataclass(frozen=True, slots=True)
class LinhaResumo:
    estrategia: str
    simbolo: str
    expiracao: str
    modo: Modo
    n: int  # liquidados com dado (WIN + LOSS + EMPATE)
    win: int
    loss: int
    empate: int
    sem_dado: int
    pendentes: int
    taxa: float | None  # WIN / (WIN + LOSS)
    wilson_inf: float | None
    wilson_sup: float | None
    n_100: int
    taxa_100: float | None
    wilson_inf_100: float | None
    wilson_sup_100: float | None
    p_estrela: float


def _taxa(decididos: Sequence[R]) -> tuple[float | None, float | None, float | None]:
    if not decididos:
        return None, None, None
    w = sum(1 for r in decididos if r is R.WIN)
    inf, sup = wilson(w, len(decididos))
    return w / len(decididos), inf, sup


def resumir_sinais(
    sinais: Sequence[SinalRegistrado], payout: Callable[[str, Expiracao], float]
) -> list[LinhaResumo]:
    grupos: dict[tuple[str, str, Expiracao, Modo], list[SinalRegistrado]] = {}
    for s in sinais:
        grupos.setdefault((s.estrategia, s.simbolo, s.expiracao, s.modo), []).append(s)
    linhas = []
    for (estrategia, simbolo, expiracao, modo), lista in sorted(grupos.items()):
        lista.sort(key=lambda s: (s.vencimento_t, s.id))
        rs = [s.resultado for s in lista]
        decididos = [r for r in rs if r in (R.WIN, R.LOSS)]
        taxa, inf, sup = _taxa(decididos)
        recentes = decididos[-N_RECENTES:]
        taxa_r, inf_r, sup_r = _taxa(recentes)
        linhas.append(
            LinhaResumo(
                estrategia=estrategia,
                simbolo=simbolo,
                expiracao=ROTULOS_EXPIRACAO[expiracao],
                modo=modo,
                n=sum(1 for r in rs if r in (R.WIN, R.LOSS, R.EMPATE)),
                win=rs.count(R.WIN),
                loss=rs.count(R.LOSS),
                empate=rs.count(R.EMPATE),
                sem_dado=rs.count(R.SEM_DADO),
                pendentes=rs.count(None),
                taxa=taxa,
                wilson_inf=inf,
                wilson_sup=sup,
                n_100=len(recentes),
                taxa_100=taxa_r,
                wilson_inf_100=inf_r,
                wilson_sup_100=sup_r,
                p_estrela=ponto_equilibrio(payout(simbolo, expiracao)),
            )
        )
    return linhas
