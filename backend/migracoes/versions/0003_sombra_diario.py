"""Modo sombra (sinais ao vivo, trava por estratégia, alertas do admin), diário de operações
(operações, prints, preferências) e o perfil da Polarium.

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)
PRECO = sa.Numeric(28, 12)
EXPIRACOES = "(60, 300, 900, 1800, 3600)"
RESULTADOS = "('WIN', 'LOSS', 'EMPATE', 'SEM_DADO')"
RESULTADOS_SINAL = "('WIN', 'LOSS', 'EMPATE', 'SEM_DADO', 'FORA_DA_JANELA', 'FORA_DA_TOLERANCIA')"


def upgrade() -> None:
    op.create_table(
        "sinais_ao_vivo",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("estrategia", sa.String(80), nullable=False),
        sa.Column("simbolo", sa.String(32), nullable=False),
        sa.Column("direcao", sa.String(8), nullable=False),
        sa.Column("expiracao_s", sa.Integer, nullable=False),
        sa.Column("decisao_t", TS, nullable=False),
        sa.Column("janela_ate", TS, nullable=False),
        sa.Column("preco_referencia", PRECO, nullable=False),
        sa.Column("tolerancia", PRECO, nullable=True),
        sa.Column("vencimento_t", TS, nullable=False),
        sa.Column("modo", sa.String(8), nullable=False),
        # Entrada simulada: decisão + 2..10 s (hash da decisão), regra pré-registrada §9b.1.
        sa.Column("entrada_t", TS, nullable=False),
        sa.Column("preco_entrada", PRECO, nullable=True),
        sa.Column("preco_final", PRECO, nullable=True),
        sa.Column("resultado", sa.String(20), nullable=True),
        sa.Column("liquidado_em", TS, nullable=True),
        sa.Column("criado_em", TS, nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("direcao IN ('BUY', 'SELL')", name="ck_sinais_direcao"),
        sa.CheckConstraint(f"expiracao_s IN {EXPIRACOES}", name="ck_sinais_expiracao"),
        sa.CheckConstraint("modo IN ('sombra', 'publico')", name="ck_sinais_modo"),
        sa.CheckConstraint(
            f"resultado IS NULL OR resultado IN {RESULTADOS_SINAL}", name="ck_sinais_resultado"
        ),
        sa.CheckConstraint(
            "janela_ate >= decisao_t AND janela_ate < vencimento_t", name="ck_sinais_janela"
        ),
        sa.CheckConstraint("vencimento_t > decisao_t", name="ck_sinais_vencimento"),
        sa.CheckConstraint(
            "entrada_t > decisao_t AND entrada_t < vencimento_t", name="ck_sinais_entrada"
        ),
    )
    # Um sinal ativo (não liquidado) por estratégia × ativo × expiração (design §12.7).
    op.execute(
        "CREATE UNIQUE INDEX uq_sinais_ativo ON sinais_ao_vivo (estrategia, simbolo, expiracao_s)"
        " WHERE resultado IS NULL"
    )
    # No máximo um sinal público ativo por ativo × expiração (design §12.7).
    op.execute(
        "CREATE UNIQUE INDEX uq_sinais_publico_ativo ON sinais_ao_vivo (simbolo, expiracao_s)"
        " WHERE resultado IS NULL AND modo = 'publico'"
    )
    op.execute(
        "CREATE INDEX ix_sinais_pendentes ON sinais_ao_vivo (entrada_t) WHERE resultado IS NULL"
    )
    op.create_index("ix_sinais_decisao", "sinais_ao_vivo", ["decisao_t"])
    op.create_index("ix_sinais_modo_simbolo", "sinais_ao_vivo", ["modo", "simbolo", "decisao_t"])
    op.create_index(
        "ix_sinais_estrategia",
        "sinais_ao_vivo",
        ["estrategia", "simbolo", "expiracao_s", "modo", "vencimento_t"],
    )
    op.create_table(
        "estrategias_estado",
        sa.Column("estrategia", sa.String(80), primary_key=True),
        sa.Column("simbolo", sa.String(32), primary_key=True),
        sa.Column("expiracao_s", sa.Integer, primary_key=True),
        sa.Column("ligada", sa.Boolean, nullable=False),
        sa.Column("motivo", sa.Text, nullable=False, server_default=""),
        sa.Column("alerta_ativo", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("atualizado_em", TS, nullable=False),
        sa.Column("rearmado_em", TS, nullable=True),
    )
    op.create_table(
        "alertas_admin",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("t", TS, nullable=False),
        sa.Column("nivel", sa.String(16), nullable=False),
        sa.Column("estrategia", sa.String(80), nullable=False),
        sa.Column("simbolo", sa.String(32), nullable=False),
        sa.Column("expiracao_s", sa.Integer, nullable=False),
        sa.Column("mensagem", sa.Text, nullable=False),
        sa.CheckConstraint("nivel IN ('aviso', 'desligamento')", name="ck_alertas_nivel"),
    )
    op.create_index("ix_alertas_t", "alertas_admin", ["t"])

    op.create_table(
        "diario_prints",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column(
            "usuario_id",
            sa.BigInteger,
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("tipo", sa.String(16), nullable=False),
        sa.Column("tamanho", sa.Integer, nullable=False),
        sa.Column("dados", sa.LargeBinary, nullable=False),
        sa.Column("criado_em", TS, nullable=False),
        sa.CheckConstraint("tipo IN ('image/png', 'image/jpeg')", name="ck_prints_tipo"),
        sa.CheckConstraint(
            "tamanho > 0 AND tamanho <= 2097152 AND octet_length(dados) = tamanho",
            name="ck_prints_tamanho",
        ),
    )
    op.create_index("ix_prints_usuario", "diario_prints", ["usuario_id"])
    op.create_table(
        "diario_operacoes",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column(
            "usuario_id",
            sa.BigInteger,
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("simbolo", sa.String(32), nullable=False),
        sa.Column("direcao", sa.String(8), nullable=False),
        sa.Column("expiracao_s", sa.Integer, nullable=False),
        sa.Column("corretora", sa.String(32), nullable=False),
        sa.Column("entrada_t", TS, nullable=False),
        sa.Column("vencimento_t", TS, nullable=False),
        sa.Column("preco_entrada", PRECO, nullable=True),
        sa.Column("valor_centavos", sa.BigInteger, nullable=False),
        sa.Column("payout", sa.Numeric(5, 4), nullable=False),
        sa.Column("origem", sa.String(10), nullable=False),
        sa.Column("nota", sa.String(500), nullable=False, server_default=""),
        sa.Column("setup", sa.String(60), nullable=False, server_default=""),
        sa.Column("sinal_id", sa.String(36), nullable=True),
        sa.Column(
            "print_id",
            sa.BigInteger,
            sa.ForeignKey("diario_prints.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("resultado", sa.String(10), nullable=True),
        sa.Column("resultado_fonte", sa.String(10), nullable=True),
        sa.Column("preco_entrada_binance", PRECO, nullable=True),
        sa.Column("preco_final", PRECO, nullable=True),
        sa.Column("criado_em", TS, nullable=False),
        sa.CheckConstraint("direcao IN ('BUY', 'SELL')", name="ck_diario_direcao"),
        sa.CheckConstraint(f"expiracao_s IN {EXPIRACOES}", name="ck_diario_expiracao"),
        sa.CheckConstraint("corretora IN ('exnova', 'polarium')", name="ck_diario_corretora"),
        sa.CheckConstraint("valor_centavos >= 0", name="ck_diario_valor"),
        sa.CheckConstraint("payout > 0 AND payout <= 1", name="ck_diario_payout"),
        sa.CheckConstraint("origem IN ('toque', 'manual', 'importado')", name="ck_diario_origem"),
        sa.CheckConstraint(
            f"resultado IS NULL OR resultado IN {RESULTADOS}", name="ck_diario_resultado"
        ),
        sa.CheckConstraint(
            "resultado_fonte IS NULL OR resultado_fonte IN ('binance', 'manual')",
            name="ck_diario_fonte",
        ),
    )
    op.create_index("ix_diario_usuario_entrada", "diario_operacoes", ["usuario_id", "entrada_t"])
    op.create_index("ix_diario_print", "diario_operacoes", ["print_id"])
    op.execute(
        "CREATE INDEX ix_diario_pendentes ON diario_operacoes (vencimento_t) "
        "WHERE resultado IS NULL"
    )
    op.create_table(
        "diario_preferencias",
        sa.Column(
            "usuario_id",
            sa.BigInteger,
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("dados", JSONB, nullable=False),
        sa.Column("consentimento_dados", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("atualizado_em", TS, nullable=False, server_default=sa.func.now()),
    )
    # Seed idempotente (rodar de novo não duplica).
    op.execute(
        "INSERT INTO corretoras (nome, notas) VALUES ('polarium', "
        "'Mesmas regras da Exnova como hipótese (a confirmar)') ON CONFLICT (nome) DO NOTHING"
    )
    op.execute(
        "INSERT INTO corretora_ativos (corretora_id, simbolo, simbolo_corretora, expiracoes_s) "
        "SELECT c.id, s.simbolo, s.simbolo_corretora, '[60, 300, 900, 1800, 3600]'::jsonb "
        "FROM corretoras c, (VALUES ('BTCUSDT', 'BTC/USDT'), ('ETHUSDT', 'ETH/USDT')) "
        "AS s(simbolo, simbolo_corretora) WHERE c.nome = 'polarium' AND NOT EXISTS ("
        "SELECT 1 FROM corretora_ativos ca WHERE ca.corretora_id = c.id "
        "AND ca.simbolo = s.simbolo)"
    )


def downgrade() -> None:
    for tabela in (
        "diario_preferencias",
        "diario_operacoes",
        "diario_prints",
        "alertas_admin",
        "estrategias_estado",
        "sinais_ao_vivo",
    ):
        op.drop_table(tabela)
    op.execute("DELETE FROM corretoras WHERE nome = 'polarium'")
