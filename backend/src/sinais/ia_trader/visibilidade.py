"""Quem pode ver o trader mental e suas operações de papel.

São sinais **não validados**: ficam só para o administrador. Abrir para clientes exigiria uma
estratégia aprovada no registro (Fase 6/11) e uma mudança explícita aqui; hoje a constante
``PUBLICO_APROVADO`` é falsa e nenhuma configuração a altera."""

from __future__ import annotations

from sinais.contas.contexto import Contexto

PUBLICO_APROVADO = False


def pode_ver(ctx: Contexto) -> bool:
    return ctx.admin or PUBLICO_APROVADO
