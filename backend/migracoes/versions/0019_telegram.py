"""Telegram (Fase 19): vínculos, tokens de ligação (em hash), posts do canal, deduplicação de
envios, estado dos varredores e contato com consentimento (LGPD).

Revision ID: 0019
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0019"
down_revision = "0008"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "telegram_vinculos",
        sa.Column("usuario_id", sa.BigInteger, sa.ForeignKey("usuarios.id"), primary_key=True),
        sa.Column("chat_id", sa.BigInteger, nullable=False, unique=True),
        sa.Column("vinculado_em", TS, nullable=False),
        sa.Column("pausado", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("tipos", JSONB, nullable=False),
        sa.Column("silencio_inicio", sa.SmallInteger),
        sa.Column("silencio_fim", sa.SmallInteger),
    )
    op.create_table(
        "telegram_tokens",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("usuario_id", sa.BigInteger, sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("criado_em", TS, nullable=False),
        sa.Column("expira_em", TS, nullable=False),
        sa.Column("usado_em", TS),
    )
    op.create_table(
        "telegram_posts",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("texto", sa.Text, nullable=False),
        sa.Column("agendado_para", TS, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("criado_por", sa.BigInteger, sa.ForeignKey("usuarios.id")),
        sa.Column("criado_em", TS, nullable=False),
        sa.Column("enviado_em", TS),
    )
    op.create_table(
        "telegram_envios",
        sa.Column("chave", sa.String(160), primary_key=True),
        sa.Column("t", TS, nullable=False),
    )
    op.create_table(
        "telegram_estado",
        sa.Column("chave", sa.String(80), primary_key=True),
        sa.Column("valor", sa.Text, nullable=False),
    )
    op.create_table(
        "contatos_usuario",
        sa.Column("usuario_id", sa.BigInteger, sa.ForeignKey("usuarios.id"), primary_key=True),
        sa.Column("telefone", sa.String(20)),
        sa.Column("consentimento", sa.Boolean, nullable=False),
        sa.Column("consentimento_em", TS),
        sa.Column("revogado_em", TS),
        sa.Column("atualizado_em", TS, nullable=False),
    )


def downgrade() -> None:
    for tabela in (
        "contatos_usuario",
        "telegram_estado",
        "telegram_envios",
        "telegram_posts",
        "telegram_tokens",
        "telegram_vinculos",
    ):
        op.drop_table(tabela)
