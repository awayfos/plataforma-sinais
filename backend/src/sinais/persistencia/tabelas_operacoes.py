"""Tabelas do modo sombra e do diário (SQLAlchemy Core). A migração 0003 é a fonte da verdade."""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Table,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB

from sinais.persistencia.tabelas import PRECO, metadados

TS = DateTime(timezone=True)

sinais_ao_vivo = Table(
    "sinais_ao_vivo",
    metadados,
    Column("id", String(36), primary_key=True),
    Column("estrategia", String(80), nullable=False),
    Column("simbolo", String(32), nullable=False),
    Column("direcao", String(8), nullable=False),
    Column("expiracao_s", Integer, nullable=False),
    Column("decisao_t", TS, nullable=False),
    Column("janela_ate", TS, nullable=False),
    Column("preco_referencia", PRECO, nullable=False),
    Column("tolerancia", PRECO),
    Column("vencimento_t", TS, nullable=False),
    Column("modo", String(8), nullable=False),
    Column("entrada_t", TS, nullable=False),
    Column("preco_entrada", PRECO),
    Column("preco_final", PRECO),
    Column("resultado", String(20)),
    Column("liquidado_em", TS),
)

estrategias_estado = Table(
    "estrategias_estado",
    metadados,
    Column("estrategia", String(80), primary_key=True),
    Column("simbolo", String(32), primary_key=True),
    Column("expiracao_s", Integer, primary_key=True),
    Column("ligada", Boolean, nullable=False),
    Column("motivo", Text, nullable=False),
    Column("alerta_ativo", Boolean, nullable=False),
    Column("atualizado_em", TS, nullable=False),
    Column("rearmado_em", TS),
)

alertas_admin = Table(
    "alertas_admin",
    metadados,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("t", TS, nullable=False),
    Column("nivel", String(16), nullable=False),
    Column("estrategia", String(80), nullable=False),
    Column("simbolo", String(32), nullable=False),
    Column("expiracao_s", Integer, nullable=False),
    Column("mensagem", Text, nullable=False),
)

diario_prints = Table(
    "diario_prints",
    metadados,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("usuario_id", BigInteger, ForeignKey("usuarios.id"), nullable=False),
    Column("tipo", String(16), nullable=False),
    Column("tamanho", Integer, nullable=False),
    Column("dados", LargeBinary, nullable=False),
    Column("criado_em", TS, nullable=False),
)

diario_operacoes = Table(
    "diario_operacoes",
    metadados,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("usuario_id", BigInteger, ForeignKey("usuarios.id"), nullable=False),
    Column("simbolo", String(32), nullable=False),
    Column("direcao", String(8), nullable=False),
    Column("expiracao_s", Integer, nullable=False),
    Column("corretora", String(32), nullable=False),
    Column("entrada_t", TS, nullable=False),
    Column("vencimento_t", TS, nullable=False),
    Column("preco_entrada", PRECO),
    Column("valor_centavos", BigInteger, nullable=False),
    Column("payout", Numeric(5, 4), nullable=False),
    Column("origem", String(10), nullable=False),
    Column("nota", String(500), nullable=False),
    Column("setup", String(60), nullable=False),
    Column("sinal_id", String(36)),
    Column("print_id", BigInteger, ForeignKey("diario_prints.id")),
    Column("resultado", String(10)),
    Column("resultado_fonte", String(10)),
    Column("preco_entrada_binance", PRECO),
    Column("preco_final", PRECO),
    Column("criado_em", TS, nullable=False),
)

diario_preferencias = Table(
    "diario_preferencias",
    metadados,
    Column("usuario_id", BigInteger, ForeignKey("usuarios.id"), primary_key=True),
    Column("dados", JSONB, nullable=False),
    Column("consentimento_dados", Boolean, nullable=False),
    Column("atualizado_em", TS, nullable=False),
)

# ---------------------------------------------- Fase 14: alertas e trader mental (migração 0007)
alertas_usuario = Table(
    "alertas_usuario",
    metadados,
    Column("id", String(36), primary_key=True),
    Column("usuario_id", BigInteger, ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False),
    Column("simbolo", String(32), nullable=False),
    Column("tipo", String(16), nullable=False),
    Column("parametros", JSONB, nullable=False),
    Column("ativo", Boolean, nullable=False),
    Column("criado_em", BigInteger, nullable=False),
    Column("disparado_em", BigInteger),
)

ia_trader_operacoes = Table(
    "ia_trader_operacoes",
    metadados,
    Column("sinal_id", String(36), ForeignKey("sinais_ao_vivo.id"), primary_key=True),
    Column("simbolo", String(32), nullable=False),
    Column("direcao", Integer, nullable=False),
    Column("expiracao_s", Integer, nullable=False),
    Column("decisao_t", BigInteger, nullable=False),
    Column("entrada_t", BigInteger, nullable=False),
    Column("vencimento_t", BigInteger, nullable=False),
    Column("preco_referencia", String(40), nullable=False),
    Column("preco_entrada_tick", String(40)),
    Column("razoes", JSONB, nullable=False),
    Column("pontuacao", Numeric(12, 6), nullable=False),
    Column("p_prevista", Numeric(8, 6), nullable=False),
    Column("pesos_versao", Integer, nullable=False),
    Column("texto", Text, nullable=False),
    Column("resultado", String(20)),
    Column("preco_final", String(40)),
    Column("aprendida", Boolean, nullable=False),
)

ia_trader_pesos = Table(
    "ia_trader_pesos",
    metadados,
    Column("versao", Integer, primary_key=True, autoincrement=False),
    Column("criado_em", BigInteger, nullable=False),
    Column("valores", JSONB, nullable=False),
    Column("n", JSONB, nullable=False),
    Column("limiar", Numeric(12, 6), nullable=False),
    Column("motivo", Text, nullable=False),
)
