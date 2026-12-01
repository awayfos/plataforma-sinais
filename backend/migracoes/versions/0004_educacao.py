"""Educação (Fase 12): progresso nos cursos, certificados por trilha e rodadas do modo treino.

**Numeração:** 0004 porque o PR #21 reserva a 0003 (modo sombra e diário). Enquanto o #21 não
entra em ``main``, esta migração segue a 0002. Na integração, se o #21 entrar antes, basta trocar
``down_revision`` para ``"0003"`` (as tabelas não dependem das dele).

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)
PRECO = sa.Numeric(28, 12)


def _usuario() -> sa.Column:
    return sa.Column(
        "usuario_id",
        sa.BigInteger,
        sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
    )


def upgrade() -> None:
    op.create_table(
        "aprender_progresso",
        _usuario(),
        sa.Column("aula_id", sa.String(80), nullable=False),
        sa.Column("versao", sa.Integer, nullable=False),
        sa.Column("tentativas", sa.Integer, nullable=False),
        sa.Column("melhor_nota", sa.Float, nullable=False),
        sa.Column("concluida_em", TS, nullable=True),
        sa.Column("ultima_tentativa_em", TS, nullable=False),
        sa.PrimaryKeyConstraint("usuario_id", "aula_id"),
        sa.CheckConstraint("melhor_nota >= 0 AND melhor_nota <= 1", name="ck_progresso_nota"),
        sa.CheckConstraint("tentativas >= 1 AND versao >= 1", name="ck_progresso_contagem"),
    )
    op.create_table(
        "aprender_certificados",
        _usuario(),
        sa.Column("trilha", sa.String(16), nullable=False),
        sa.Column("codigo", sa.String(20), nullable=False, unique=True),
        sa.Column("emitido_em", TS, nullable=False),
        sa.PrimaryKeyConstraint("usuario_id", "trilha"),
        sa.CheckConstraint(
            "trilha IN ('iniciante', 'intermediario', 'avancado')", name="ck_certificado_trilha"
        ),
    )
    op.create_table(
        "treino_rodadas",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        _usuario(),
        sa.Column("simbolo", sa.String(32), nullable=False),
        sa.Column("tg", sa.String(4), nullable=False),
        sa.Column("corte_t", TS, nullable=False),
        sa.Column("preco_entrada", PRECO, nullable=False),
        sa.Column("criada_em", TS, nullable=False),
        sa.Column("respondida_em", TS, nullable=True),
        sa.Column("decisao", sa.String(12), nullable=True),
        sa.Column("expiracao", sa.String(4), nullable=True),
        sa.Column("vencimento_t", TS, nullable=True),
        sa.Column("preco_vencimento", PRECO, nullable=True),
        sa.Column("resultado", sa.String(12), nullable=True),
        sa.CheckConstraint("tg IN ('1m', '5m', '15m')", name="ck_treino_tg"),
        sa.CheckConstraint(
            "decisao IS NULL OR decisao IN ('COMPRA', 'VENDA', 'NAO_OPERAR')",
            name="ck_treino_decisao",
        ),
        sa.CheckConstraint(
            "expiracao IS NULL OR expiracao IN ('5m', '15m', '30m')", name="ck_treino_expiracao"
        ),
        sa.CheckConstraint(
            "resultado IS NULL OR resultado IN ('WIN', 'LOSS', 'EMPATE', 'SEM_DADO', 'NAO_OPEROU')",
            name="ck_treino_resultado",
        ),
        # Respondida = decisão, expiração, vencimento e resultado juntos (nunca pela metade).
        sa.CheckConstraint(
            "(respondida_em IS NULL) = (decisao IS NULL)"
            " AND (decisao IS NULL) = (resultado IS NULL)"
            " AND (resultado IS NULL) = (expiracao IS NULL)"
            " AND (expiracao IS NULL) = (vencimento_t IS NULL)",
            name="ck_treino_resposta_completa",
        ),
    )
    op.create_index("ix_treino_rodadas_usuario", "treino_rodadas", ["usuario_id", "respondida_em"])


def downgrade() -> None:
    op.drop_index("ix_treino_rodadas_usuario", table_name="treino_rodadas")
    for tabela in ("treino_rodadas", "aprender_certificados", "aprender_progresso"):
        op.drop_table(tabela)
