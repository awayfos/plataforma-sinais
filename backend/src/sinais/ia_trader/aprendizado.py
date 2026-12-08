"""Ciclo de aprendizado: cada operação liquidada WIN/LOSS gera UMA versão nova dos pesos, na ordem
do vencimento, usando a previsão registrada antes dela. Empate e dado ausente não ensinam."""

from __future__ import annotations

from datetime import UTC, datetime

from sinais.ia_trader.armazem import RepositorioIA
from sinais.ia_trader.pesos import Pesos, atualizar


def _data(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=UTC).strftime("%Y-%m-%d %H:%M UTC")


async def aprender(repo: RepositorioIA, agora_ms: int) -> Pesos:
    pesos = await repo.pesos_atuais() or Pesos.inicial()
    for op in await repo.pendentes_aprendizado():
        cru = [(r["id"], r["sinal"], r["forca"]) for r in op.razoes]
        pesos = atualizar(
            pesos,
            cru,
            op.direcao,
            op.resultado == "WIN",
            op.p_prevista,
            agora_ms,
            f"{_data(agora_ms)}: {op.resultado} {op.simbolo} {op.expiracao.name} ({op.id[:8]})",
        )
        await repo.salvar_pesos(pesos)
        await repo.marcar_aprendida(op.id)
    return pesos
