"""Janela de entrada de um sinal (design §12.6): vencimento alinhado ao relógio da corretora e
prazo de compra menos uma margem de segurança de latência."""

from __future__ import annotations

from dataclasses import dataclass

from sinais.core.dominio import Expiracao
from sinais.core.tempo import InstanteMs
from sinais.corretoras.regras import RegraVencimento

MARGEM_LATENCIA_MS = 2000


@dataclass(frozen=True, slots=True)
class Janela:
    vencimento_t: InstanteMs
    janela_ate: InstanteMs


def janela_do_sinal(
    decisao_t: InstanteMs,
    expiracao: Expiracao,
    regra: RegraVencimento,
    margem_ms: int = MARGEM_LATENCIA_MS,
) -> Janela | None:
    """Vencimento de uma compra feita na decisão e último instante seguro para entrar.
    ``None`` quando a margem não deixa tempo para comprar."""
    del expiracao  # a regra já é a da expiração; o parâmetro documenta a chamada
    vencimento = regra.vencimento_para(decisao_t)
    ate = regra.prazo_compra(vencimento) - margem_ms
    if ate < decisao_t:
        return None
    return Janela(vencimento_t=vencimento, janela_ate=ate)
