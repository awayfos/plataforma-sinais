"""Negócio: pagamentos Pix (refeita; a tabela da 0002 nunca foi usada), eventos de pagamento,
autocadastros (consentimento LGPD e verificação de e-mail) e tokens de conta.

ATENÇÃO ao juntar com outras branches: este arquivo usa o número 0005 e aponta para a 0003
(modo sombra/diário, já em ``main``). A 0004 (área de educação) ainda não está em ``main``:
quando ela entrar, troque ``down_revision`` desta migração para "0004" (senão o Alembic vê
duas "heads" e ``upgrade head`` falha).

Revision ID: 0005
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0005"
down_revision = "0003"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)
STATUS = (
    "'pendente', 'aprovado', 'recusado', 'cancelado', 'expirado', 'estornado', 'contestado', "
    "'em_disputa'"
)


def upgrade() -> None:
    op.drop_table("pagamentos")
    op.create_table(
        "pagamentos",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("referencia", sa.String(64), nullable=False, unique=True),
        sa.Column(
            "usuario_id",
            sa.BigInteger,
            sa.ForeignKey("usuarios.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "plano_id",
            sa.BigInteger,
            sa.ForeignKey("planos.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("valor_centavos", sa.Integer, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("provedor", sa.String(32), nullable=False),
        sa.Column("provedor_id", sa.String(64), nullable=True),
        sa.Column("qr_code", sa.Text, nullable=True),
        sa.Column("qr_code_base64", sa.Text, nullable=True),
        sa.Column("ticket_url", sa.Text, nullable=True),
        sa.Column("expira_em", TS, nullable=True),
        sa.Column("criado_em", TS, nullable=False),
        sa.Column("atualizado_em", TS, nullable=False),
        sa.Column("aprovado_em", TS, nullable=True),
        sa.Column("consultado_em", TS, nullable=True),
        sa.Column(
            "assinatura_id",
            sa.BigInteger,
            sa.ForeignKey("assinaturas.id", ondelete="SET NULL"),
            nullable=True,
            unique=True,
        ),
        sa.CheckConstraint(f"status IN ({STATUS})", name="ck_pagamentos_status"),
        sa.CheckConstraint("valor_centavos > 0", name="ck_pagamentos_valor"),
    )
    op.create_index("ix_pagamentos_usuario", "pagamentos", ["usuario_id", "criado_em"])
    op.create_index(
        "uq_pagamentos_provedor",
        "pagamentos",
        ["provedor", "provedor_id"],
        unique=True,
        postgresql_where=sa.text("provedor_id IS NOT NULL"),
    )
    op.create_table(
        "eventos_pagamento",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column(
            "pagamento_id",
            sa.BigInteger,
            sa.ForeignKey("pagamentos.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("t", TS, nullable=False),
        sa.Column("origem", sa.String(16), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("detalhe", JSONB, nullable=True),
    )
    op.create_table(
        "cadastros",
        sa.Column(
            "usuario_id",
            sa.BigInteger,
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("criado_em", TS, nullable=False),
        sa.Column("email_verificado_em", TS, nullable=True),
        sa.Column("termos_versao", sa.String(32), nullable=False),
        sa.Column("privacidade_versao", sa.String(32), nullable=False),
        sa.Column("consentimento_em", TS, nullable=False),
        sa.Column("consentimento_ip", sa.String(64), nullable=False),
    )
    op.create_index("ix_cadastros_criado_em", "cadastros", ["criado_em"])
    op.create_table(
        "tokens_conta",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column(
            "usuario_id",
            sa.BigInteger,
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("tipo", sa.String(16), nullable=False),
        sa.Column("criado_em", TS, nullable=False),
        sa.Column("expira_em", TS, nullable=False),
        sa.Column("usado_em", TS, nullable=True),
        sa.CheckConstraint("tipo IN ('verificacao', 'redefinicao')", name="ck_tokens_tipo"),
    )


def downgrade() -> None:
    for tabela in ("tokens_conta", "cadastros", "eventos_pagamento", "pagamentos"):
        op.drop_table(tabela)
    # A tabela original da 0002.
    op.create_table(
        "pagamentos",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column(
            "assinatura_id",
            sa.BigInteger,
            sa.ForeignKey("assinaturas.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("valor_centavos", sa.Integer, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("referencia_externa", sa.String(128), nullable=True),
        sa.Column("criado_em", TS, nullable=False, server_default=sa.func.now()),
    )
