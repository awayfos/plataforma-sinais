"""Payout vigente cadastrado pelo admin (fração), com o padrão do perfil da corretora quando
não há cadastro. Usado pelo liquidador (p* do monitor) e pelo diário (payout do "Entrei")."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from sinais.contas.repositorio import RepositorioContas
from sinais.core.dominio import ROTULOS_EXPIRACAO, Expiracao
from sinais.core.tempo import Relogio
from sinais.corretoras.regras import PERFIS


def payout_vigente(
    repo: RepositorioContas, relogio: Relogio
) -> Callable[[str, str, Expiracao], Awaitable[float | None]]:
    async def buscar(corretora: str, simbolo: str, e: Expiracao) -> float | None:
        rotulo = ROTULOS_EXPIRACAO[e]
        for item in await repo.payouts_vigentes(corretora, relogio.agora_ms()):
            if item.simbolo == simbolo and item.expiracao == rotulo:
                return item.payout
        return None

    return buscar


def payout_exnova(
    repo: RepositorioContas, relogio: Relogio
) -> Callable[[str, Expiracao], Awaitable[float]]:
    """Para o monitor dos sinais (liquidação pela regra da Exnova)."""
    buscar = payout_vigente(repo, relogio)

    async def payout(simbolo: str, e: Expiracao) -> float:
        valor = await buscar("exnova", simbolo, e)
        return valor if valor is not None else PERFIS["exnova"].payout[e]

    return payout
