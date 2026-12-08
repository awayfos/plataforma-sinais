"""Tipos de domínio do negócio. Instantes em milissegundos UTC (ADR-13)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from sinais.core.tempo import InstanteMs


class StatusPagamento(StrEnum):
    PENDENTE = "pendente"
    APROVADO = "aprovado"
    RECUSADO = "recusado"
    CANCELADO = "cancelado"
    EXPIRADO = "expirado"
    ESTORNADO = "estornado"
    CONTESTADO = "contestado"
    EM_DISPUTA = "em_disputa"


# Estados dos quais o pagamento não sai mais (salvo estorno/contestação de um aprovado).
FINAIS = frozenset(
    {
        StatusPagamento.RECUSADO,
        StatusPagamento.CANCELADO,
        StatusPagamento.EXPIRADO,
        StatusPagamento.ESTORNADO,
        StatusPagamento.CONTESTADO,
    }
)
# Estados que tiram o acesso pago por aquele pagamento.
REVERTIDOS = frozenset({StatusPagamento.ESTORNADO, StatusPagamento.CONTESTADO})


@dataclass(frozen=True, slots=True)
class Pagamento:
    id: int
    referencia: str  # uuid nosso: external_reference e chave de idempotência no provedor
    usuario_id: int
    plano_id: int
    valor_centavos: int
    status: StatusPagamento
    provedor: str
    provedor_id: str | None
    qr_code: str | None
    qr_code_base64: str | None
    ticket_url: str | None
    expira_em: InstanteMs | None
    criado_em: InstanteMs
    atualizado_em: InstanteMs
    aprovado_em: InstanteMs | None = None
    assinatura_id: int | None = None
    consultado_em: InstanteMs | None = None


@dataclass(frozen=True, slots=True)
class NovoPagamento:
    referencia: str
    usuario_id: int
    plano_id: int
    valor_centavos: int
    provedor: str
    criado_em: InstanteMs


@dataclass(frozen=True, slots=True)
class EventoPagamento:
    id: int
    pagamento_id: int
    t: InstanteMs
    origem: str  # webhook | consulta | checkout | sistema
    status: str
    detalhe: dict[str, Any] | None


@dataclass(frozen=True, slots=True)
class Cadastro:
    """Conta criada pelo próprio cliente. Contas criadas pelo admin não têm linha aqui e contam
    como verificadas."""

    usuario_id: int
    criado_em: InstanteMs
    email_verificado_em: InstanteMs | None
    termos_versao: str
    privacidade_versao: str
    consentimento_em: InstanteMs
    consentimento_ip: str


@dataclass(frozen=True, slots=True)
class TokenConta:
    token_hash: str
    usuario_id: int
    tipo: str  # verificacao | redefinicao
    criado_em: InstanteMs
    expira_em: InstanteMs
    usado_em: InstanteMs | None = None
