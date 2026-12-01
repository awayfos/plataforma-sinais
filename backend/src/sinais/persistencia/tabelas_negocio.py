"""Tabelas do negócio (SQLAlchemy Core). A migração 0005 é a fonte da verdade."""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    String,
    Table,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB

from sinais.persistencia.tabelas import metadados

TS = DateTime(timezone=True)

pagamentos = Table(
    "pagamentos",
    metadados,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("referencia", String(64), nullable=False, unique=True),
    Column("usuario_id", BigInteger, ForeignKey("usuarios.id"), nullable=False),
    Column("plano_id", BigInteger, ForeignKey("planos.id"), nullable=False),
    Column("valor_centavos", Integer, nullable=False),
    Column("status", String(16), nullable=False),
    Column("provedor", String(32), nullable=False),
    Column("provedor_id", String(64)),
    Column("qr_code", Text),
    Column("qr_code_base64", Text),
    Column("ticket_url", Text),
    Column("expira_em", TS),
    Column("criado_em", TS, nullable=False),
    Column("atualizado_em", TS, nullable=False),
    Column("aprovado_em", TS),
    Column("consultado_em", TS),
    Column("assinatura_id", BigInteger, ForeignKey("assinaturas.id")),
)

eventos_pagamento = Table(
    "eventos_pagamento",
    metadados,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("pagamento_id", BigInteger, ForeignKey("pagamentos.id"), nullable=False),
    Column("t", TS, nullable=False),
    Column("origem", String(16), nullable=False),
    Column("status", String(32), nullable=False),
    Column("detalhe", JSONB),
)

cadastros = Table(
    "cadastros",
    metadados,
    Column("usuario_id", BigInteger, ForeignKey("usuarios.id"), primary_key=True),
    Column("criado_em", TS, nullable=False),
    Column("email_verificado_em", TS),
    Column("termos_versao", String(32), nullable=False),
    Column("privacidade_versao", String(32), nullable=False),
    Column("consentimento_em", TS, nullable=False),
    Column("consentimento_ip", String(64), nullable=False),
)

tokens_conta = Table(
    "tokens_conta",
    metadados,
    Column("token_hash", String(64), primary_key=True),
    Column("usuario_id", BigInteger, ForeignKey("usuarios.id"), nullable=False),
    Column("tipo", String(16), nullable=False),
    Column("criado_em", TS, nullable=False),
    Column("expira_em", TS, nullable=False),
    Column("usado_em", TS),
)
