"""Tabelas dos derivativos USD-M ao vivo (Fase 18). Migração 0009 é a fonte da verdade."""

from __future__ import annotations

from sqlalchemy import BigInteger, Column, DateTime, Double, Identity, Integer, String, Table

from sinais.persistencia.tabelas import metadados


def _t(nome: str, tempo: str, *colunas: Column) -> Table:  # type: ignore[type-arg]
    return Table(
        nome,
        metadados,
        Column("simbolo", String(32), primary_key=True),
        Column(tempo, DateTime(timezone=True), primary_key=True),
        *colunas,
    )


def _d(*nomes: str) -> list[Column]:  # type: ignore[type-arg]
    return [Column(n, Double, nullable=False) for n in nomes]


def _vela() -> list[Column]:  # type: ignore[type-arg]
    return [*_d("o", "h", "l", "c", "v", "vb"), Column("n", Integer, nullable=False)]


futuros_klines_1m = _t("futuros_klines_1m", "abertura", *_vela())
futuros_premio_1m = _t("futuros_premio_1m", "abertura", *_vela())
futuros_funding = _t("futuros_funding", "calc_time", *_d("taxa", "intervalo_h"))
futuros_metricas = _t(
    "futuros_metricas",
    "carimbo",
    *_d("oi", "oi_valor", "ls_top_pos", "ls_contas", "taker_ls"),
    Column("observado_em", BigInteger, nullable=False),
)
futuros_oi = _t("futuros_oi", "t", *_d("oi"))
futuros_mark = _t(
    "futuros_mark",
    "t",
    *_d("mark", "indice", "funding"),
    Column("proximo_funding", BigInteger, nullable=False),
)
futuros_liquidacoes = _t(
    "futuros_liquidacoes",
    "t",
    # O evento não traz id próprio: ``id`` (identidade) evita fundir duas liquidações iguais
    # no mesmo milissegundo.
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("lado", String(4), nullable=False),
    Column("preco", Double, nullable=False),
    Column("qtd", Double, nullable=False),
)
