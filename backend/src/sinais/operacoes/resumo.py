"""Resumo do modo sombra por estratégia × ativo × expiração × modo a partir das contagens
agregadas no banco: taxa de acerto com Wilson 95% (total e dos últimos 100 decididos) contra o
equilíbrio p* do payout vigente. FORA_DA_JANELA, FORA_DA_TOLERANCIA, SEM_DADO e empates ficam
fora da taxa (regras pré-registradas)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from sinais.backtest.metricas import wilson
from sinais.core.dominio import ROTULOS_EXPIRACAO, Expiracao
from sinais.corretoras.regras import ponto_equilibrio
from sinais.operacoes.modelos import Contagem, Modo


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
    fora_da_janela: int
    fora_da_tolerancia: int
    pendentes: int
    taxa: float | None  # WIN / (WIN + LOSS)
    wilson_inf: float | None
    wilson_sup: float | None
    n_100: int
    taxa_100: float | None
    wilson_inf_100: float | None
    wilson_sup_100: float | None
    p_estrela: float


def _taxa(win: int, n: int) -> tuple[float | None, float | None, float | None]:
    if n == 0:
        return None, None, None
    inf, sup = wilson(win, n)
    return win / n, inf, sup


def resumir_contagens(
    contagens: Sequence[Contagem], payout: Callable[[str, Expiracao], float]
) -> list[LinhaResumo]:
    linhas = []
    for c in contagens:
        p = c.por_resultado
        win, loss, empate = p.get("WIN", 0), p.get("LOSS", 0), p.get("EMPATE", 0)
        taxa, inf, sup = _taxa(win, win + loss)
        taxa_r, inf_r, sup_r = _taxa(c.win_100, c.n_100)
        linhas.append(
            LinhaResumo(
                estrategia=c.estrategia,
                simbolo=c.simbolo,
                expiracao=ROTULOS_EXPIRACAO[c.expiracao],
                modo=c.modo,
                n=win + loss + empate,
                win=win,
                loss=loss,
                empate=empate,
                sem_dado=p.get("SEM_DADO", 0),
                fora_da_janela=p.get("FORA_DA_JANELA", 0),
                fora_da_tolerancia=p.get("FORA_DA_TOLERANCIA", 0),
                pendentes=p.get("PENDENTE", 0),
                taxa=taxa,
                wilson_inf=inf,
                wilson_sup=sup,
                n_100=c.n_100,
                taxa_100=taxa_r,
                wilson_inf_100=inf_r,
                wilson_sup_100=sup_r,
                p_estrela=ponto_equilibrio(payout(c.simbolo, c.expiracao)),
            )  # fmt: skip
        )
    return linhas
