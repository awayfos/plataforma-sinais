"""Histórico diário da Binance (``candles_diarios``) para o 1D e o 1W do gráfico.

O 1D/1W do gráfico eram derivados só de ``candles_1m``; com poucos dias de 1m guardados
(demonstração: 7 dias) só apareciam algumas barras. O coletor baixa os candles diários direto da
Binance (1 requisição cobre 1000 dias) e o gráfico mescla com o que vem dos 1m (barra completa dos
1m ganha do diário).

Revision ID: 0012
Revises: 0011
"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

PRECO = sa.Numeric(28, 12)


def upgrade() -> None:
    op.create_table(
        "candles_diarios",
        sa.Column("simbolo", sa.String(32), primary_key=True),
        sa.Column("abertura", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("abertura_preco", PRECO, nullable=False),
        sa.Column("maxima", PRECO, nullable=False),
        sa.Column("minima", PRECO, nullable=False),
        sa.Column("fechamento", PRECO, nullable=False),
        sa.Column("volume", PRECO, nullable=False),
        sa.Column("volume_cotacao", PRECO, nullable=False),
        sa.Column("negocios", sa.Integer, nullable=False),
        sa.Column("volume_compra_agressora", PRECO, nullable=False),
        sa.Column("fonte", sa.String(32), nullable=False),
        sa.Column(
            "ingerido_em", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )


def downgrade() -> None:
    op.drop_table("candles_diarios")
