"""Fase 14: alertas do usuário (avaliados no navegador) e trader mental da IA (operações de
papel com raciocínio e versões dos pesos).

Número 0007: a maior em ``origin/main`` é a 0006 (0004/0005 seguem reservadas a ramos abertos).
Uma cabeça só: ``down_revision = "0006"``.

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "alertas_usuario",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "usuario_id",
            sa.BigInteger,
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("simbolo", sa.String(32), nullable=False),
        sa.Column("tipo", sa.String(16), nullable=False),
        sa.Column("parametros", JSONB, nullable=False),
        sa.Column("ativo", sa.Boolean, nullable=False),
        sa.Column("criado_em", sa.BigInteger, nullable=False),
        sa.Column("disparado_em", sa.BigInteger),
        sa.CheckConstraint(
            "tipo IN ('preco', 'situacao', 'regiao', 'rompimento')", name="ck_alertas_tipo"
        ),
    )
    op.create_index("ix_alertas_usuario", "alertas_usuario", ["usuario_id", "criado_em"])
    op.create_table(
        "ia_trader_operacoes",
        sa.Column("sinal_id", sa.String(36), sa.ForeignKey("sinais_ao_vivo.id"), primary_key=True),
        sa.Column("simbolo", sa.String(32), nullable=False),
        sa.Column("direcao", sa.Integer, nullable=False),
        sa.Column("expiracao_s", sa.Integer, nullable=False),
        sa.Column("decisao_t", sa.BigInteger, nullable=False),
        sa.Column("entrada_t", sa.BigInteger, nullable=False),
        sa.Column("vencimento_t", sa.BigInteger, nullable=False),
        sa.Column("preco_referencia", sa.String(40), nullable=False),
        sa.Column("preco_entrada_tick", sa.String(40)),
        sa.Column("razoes", JSONB, nullable=False),
        sa.Column("pontuacao", sa.Numeric(12, 6), nullable=False),
        sa.Column("p_prevista", sa.Numeric(8, 6), nullable=False),
        sa.Column("pesos_versao", sa.Integer, nullable=False),
        sa.Column("texto", sa.Text, nullable=False),
        sa.Column("resultado", sa.String(20)),
        sa.Column("preco_final", sa.String(40)),
        sa.Column("aprendida", sa.Boolean, nullable=False),
        sa.CheckConstraint("direcao IN (-1, 1)", name="ck_ia_direcao"),
    )
    op.create_index("ix_ia_operacoes_decisao", "ia_trader_operacoes", ["decisao_t"])
    op.create_table(
        "ia_trader_pesos",
        sa.Column("versao", sa.Integer, primary_key=True, autoincrement=False),
        sa.Column("criado_em", sa.BigInteger, nullable=False),
        sa.Column("valores", JSONB, nullable=False),
        sa.Column("n", JSONB, nullable=False),
        sa.Column("limiar", sa.Numeric(12, 6), nullable=False),
        sa.Column("motivo", sa.Text, nullable=False),
    )


def downgrade() -> None:
    for tabela in ("ia_trader_pesos", "ia_trader_operacoes", "alertas_usuario"):
        op.drop_table(tabela)
