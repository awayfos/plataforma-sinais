"""Agregados contínuos do TimescaleDB para o gráfico: 5m, 15m, 30m, 1h, 4h, 1d e 1w.

Cada visão agrega ``candles_1m`` com os minutos que existem (mesma regra do REST e do WS) e
guarda ``n``, o número de minutos de 1m na barra (``n`` menor que o esperado = barra parcial).
Agregação em tempo real (``materialized_only = false``): o que ainda não foi materializado sai
direto de ``candles_1m``. A política re-materializa o que mudou (inclusive lacunas preenchidas
depois pelo backfill). Atraso de materialização: dados de backfill (e qualquer correção
retroativa) só entram nos agregados materializados no próximo ciclo da política, ou seja, em
até o intervalo dela (1 a 60 minutos, conforme o agregado). Até lá, barras antigas já
materializadas não mostram o dado novo (a agregação em tempo real só cobre o que está depois da
última materialização). A semana começa segunda 00:00 UTC (origem padrão do ``time_bucket``).

Número 0006: 0004/0005 estão reservados para ramos abertos (educação, produção); se entrarem
depois, renumerar e acertar ``down_revision``.

Revision ID: 0006
Revises: 0003
"""

from alembic import op

revision = "0006"
down_revision = "0003"
branch_labels = None
depends_on = None

# rótulo → (intervalo do bucket, fim da janela de refresh, frequência da política)
AGREGADOS = {
    "5m": ("5 minutes", "5 minutes", "1 minute"),
    "15m": ("15 minutes", "15 minutes", "5 minutes"),
    "30m": ("30 minutes", "30 minutes", "5 minutes"),
    "1h": ("1 hour", "1 hour", "15 minutes"),
    "4h": ("4 hours", "4 hours", "30 minutes"),
    "1d": ("1 day", "1 day", "1 hour"),
    "1w": ("7 days", "7 days", "1 hour"),
}


def upgrade() -> None:
    for rotulo, (intervalo, fim, frequencia) in AGREGADOS.items():
        bucket = f"time_bucket(INTERVAL '{intervalo}', abertura)"
        # Dentro da transação da migração o agregado precisa ser criado WITH NO DATA; a
        # política preenche, e até lá a agregação em tempo real responde direto do 1m.
        op.execute(
            f"""
            CREATE MATERIALIZED VIEW candles_{rotulo}
            WITH (timescaledb.continuous, timescaledb.materialized_only = false) AS
            SELECT simbolo,
                   {bucket} AS abertura,
                   first(abertura_preco, abertura) AS abertura_preco,
                   max(maxima) AS maxima,
                   min(minima) AS minima,
                   last(fechamento, abertura) AS fechamento,
                   sum(volume) AS volume,
                   sum(volume_cotacao) AS volume_cotacao,
                   sum(negocios) AS negocios,
                   sum(volume_compra_agressora) AS volume_compra_agressora,
                   count(*) AS n
            FROM candles_1m
            GROUP BY simbolo, {bucket}
            WITH NO DATA
            """  # noqa: S608 - rótulos e intervalos fixos deste arquivo
        )
        op.execute(
            f"SELECT add_continuous_aggregate_policy('candles_{rotulo}', "
            f"start_offset => NULL, end_offset => INTERVAL '{fim}', "
            f"schedule_interval => INTERVAL '{frequencia}')"
        )


def downgrade() -> None:
    for rotulo in reversed(AGREGADOS):
        op.execute(f"DROP MATERIALIZED VIEW IF EXISTS candles_{rotulo}")
