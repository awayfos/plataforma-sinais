"""Derivativos USD-M ao vivo (Fase 18) e retenção do 1 s.

- ``futuros_klines_1m`` / ``futuros_premio_1m``: velas fechadas de 1m dos futuros e do índice de
  prêmio; ``futuros_funding``; ``futuros_metricas`` (5 min: OI histórico, long/short, taker);
  ``futuros_oi`` (OI instantâneo, 1 min); ``futuros_mark`` (mark price, 1 s);
  ``futuros_liquidacoes``
  (``@forceOrder``, só ao vivo). Todas hypertables.
- Retenção: ``candles_1s`` 30 dias; mark price 7 dias; OI instantâneo 90 dias; liquidações 365 dias.
  As demais (pequenas, entram no ``fs-3``) ficam sem retenção.

Revision ID: 0011
Revises: 0010
"""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)
D = sa.Double


def _tabela(
    nome: str,
    tempo: str,
    *colunas: sa.Column,  # type: ignore[type-arg]
    retencao: str | None = None,
    chave_extra: tuple[str, ...] = (),
) -> None:
    op.create_table(
        nome,
        sa.Column("simbolo", sa.String(32), nullable=False),
        sa.Column(tempo, TS, nullable=False),
        *colunas,
        sa.PrimaryKeyConstraint("simbolo", tempo, *chave_extra),
    )
    op.execute(
        f"SELECT create_hypertable('{nome}', '{tempo}', "
        "chunk_time_interval => INTERVAL '7 days', if_not_exists => TRUE)"
    )
    if retencao:
        op.execute(
            f"SELECT add_retention_policy('{nome}', INTERVAL '{retencao}', if_not_exists => TRUE)"
        )


def _d(*nomes: str) -> list[sa.Column]:  # type: ignore[type-arg]
    return [sa.Column(n, D, nullable=False) for n in nomes]


def upgrade() -> None:
    vela = [*_d("o", "h", "l", "c", "v", "vb"), sa.Column("n", sa.Integer, nullable=False)]
    _tabela("futuros_klines_1m", "abertura", *vela)
    _tabela(
        "futuros_premio_1m", "abertura", *[sa.Column(c.name, c.type, nullable=False) for c in vela]
    )
    _tabela("futuros_funding", "calc_time", *_d("taxa", "intervalo_h"))
    _tabela(
        "futuros_metricas",
        "carimbo",
        *_d("oi", "oi_valor", "ls_top_pos", "ls_contas", "taker_ls"),
        sa.Column("observado_em", sa.BigInteger, nullable=False),
    )
    _tabela("futuros_oi", "t", *_d("oi"), retencao="90 days")
    _tabela(
        "futuros_mark",
        "t",
        *_d("mark", "indice", "funding"),
        sa.Column("proximo_funding", sa.BigInteger, nullable=False),
        retencao="7 days",
    )
    _tabela(
        "futuros_liquidacoes",
        "t",
        sa.Column("id", sa.BigInteger, sa.Identity(), nullable=False),
        sa.Column("lado", sa.String(4), nullable=False),
        sa.Column("preco", D, nullable=False),
        sa.Column("qtd", D, nullable=False),
        retencao="365 days",
        chave_extra=("id",),
    )
    op.execute(
        "SELECT add_retention_policy('candles_1s', INTERVAL '30 days', if_not_exists => TRUE)"
    )


def downgrade() -> None:
    op.execute("SELECT remove_retention_policy('candles_1s', if_exists => TRUE)")
    for nome in (
        "futuros_liquidacoes",
        "futuros_mark",
        "futuros_oi",
        "futuros_metricas",
        "futuros_funding",
        "futuros_premio_1m",
        "futuros_klines_1m",
    ):
        op.drop_table(nome)
