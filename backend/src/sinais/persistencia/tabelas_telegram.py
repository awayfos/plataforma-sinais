"""Tabelas do Telegram (SQLAlchemy Core). A migração 0019 é a fonte da verdade."""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    SmallInteger,
    String,
    Table,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB

from sinais.persistencia.tabelas import metadados

TS = DateTime(timezone=True)

telegram_vinculos = Table(
    "telegram_vinculos",
    metadados,
    Column("usuario_id", BigInteger, ForeignKey("usuarios.id"), primary_key=True),
    Column("chat_id", BigInteger, nullable=False, unique=True),
    Column("vinculado_em", TS, nullable=False),
    Column("pausado", Boolean, nullable=False),
    Column("tipos", JSONB, nullable=False),
    Column("silencio_inicio", SmallInteger),
    Column("silencio_fim", SmallInteger),
)
telegram_tokens = Table(
    "telegram_tokens",
    metadados,
    Column("token_hash", String(64), primary_key=True),
    Column("usuario_id", BigInteger, ForeignKey("usuarios.id"), nullable=False),
    Column("criado_em", TS, nullable=False),
    Column("expira_em", TS, nullable=False),
    Column("usado_em", TS),
)
telegram_posts = Table(
    "telegram_posts",
    metadados,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("texto", Text, nullable=False),
    Column("agendado_para", TS, nullable=False),
    Column("status", String(16), nullable=False),
    Column("criado_por", BigInteger, ForeignKey("usuarios.id")),
    Column("criado_em", TS, nullable=False),
    Column("enviado_em", TS),
)
telegram_envios = Table(
    "telegram_envios",
    metadados,
    Column("chave", String(160), primary_key=True),
    Column("t", TS, nullable=False),
)
telegram_estado = Table(
    "telegram_estado",
    metadados,
    Column("chave", String(80), primary_key=True),
    Column("valor", Text, nullable=False),
)
contatos_usuario = Table(
    "contatos_usuario",
    metadados,
    Column("usuario_id", BigInteger, ForeignKey("usuarios.id"), primary_key=True),
    Column("telefone", String(20)),
    Column("consentimento", Boolean, nullable=False),
    Column("consentimento_em", TS),
    Column("revogado_em", TS),
    Column("atualizado_em", TS, nullable=False),
)
