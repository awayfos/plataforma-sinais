"""Leitor dos derivativos ao vivo no PostgreSQL/TimescaleDB para ``GET /api/derivativos``."""

from __future__ import annotations

from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncEngine

from sinais.api.esquemas_derivativos import TotalLiquidacoes
from sinais.core.tempo import InstanteMs, de_datetime, para_datetime
from sinais.dados.futuros import Liquidacao, MarkPrice, Metrica, OiInstantaneo
from sinais.persistencia import tabelas_futuros as tf

liq = tf.futuros_liquidacoes
mark = tf.futuros_mark
metricas = tf.futuros_metricas
oi = tf.futuros_oi


class LeitorDerivativosPg:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def _linhas(self, stmt: Any) -> list[Any]:
        async with self._engine.connect() as conn:
            return list((await conn.execute(stmt)).all())

    async def mark(self, simbolo: str) -> MarkPrice | None:
        stmt = select(mark).where(mark.c.simbolo == simbolo).order_by(mark.c.t.desc()).limit(1)
        linhas = await self._linhas(stmt)
        if not linhas:
            return None
        x = linhas[0]._mapping  # ``Row.t`` é o acessor de tupla: a coluna ``t`` só por mapeamento
        return MarkPrice(
            simbolo,
            de_datetime(x["t"]),
            x["mark"],
            x["indice"],
            x["funding"],
            int(x["proximo_funding"]),
        )

    async def liquidacoes(self, simbolo: str, desde: InstanteMs, limite: int) -> list[Liquidacao]:
        stmt = (
            select(liq)
            .where(liq.c.simbolo == simbolo, liq.c.t >= para_datetime(desde))
            .order_by(liq.c.t.desc(), liq.c.id.desc())
            .limit(limite)
        )
        return [
            Liquidacao(simbolo, de_datetime(x._mapping["t"]), x.lado, x.preco, x.qtd)
            for x in await self._linhas(stmt)
        ]

    async def totais_liquidacoes(
        self, simbolo: str, desde: InstanteMs, ate: InstanteMs
    ) -> TotalLiquidacoes:
        # Ordem SELL liquida um long; BUY liquida um short.
        valor = liq.c.preco * liq.c.qtd
        e_long = liq.c.lado == "SELL"
        stmt = select(
            func.coalesce(func.sum(case((e_long, valor), else_=0.0)), 0.0),
            func.coalesce(func.sum(case((~e_long, valor), else_=0.0)), 0.0),
            func.count(case((e_long, 1))),
            func.count(case((~e_long, 1))),
        ).where(
            liq.c.simbolo == simbolo,
            liq.c.t >= para_datetime(desde),
            liq.c.t <= para_datetime(ate),
        )
        long_usd, short_usd, n_long, n_short = (await self._linhas(stmt))[0]
        return TotalLiquidacoes(
            long_usd=float(long_usd),
            short_usd=float(short_usd),
            n_long=int(n_long),
            n_short=int(n_short),
        )

    async def inicio_coleta(self, simbolo: str, desde: InstanteMs) -> InstanteMs | None:
        stmt = select(func.min(mark.c.t)).where(
            mark.c.simbolo == simbolo, mark.c.t >= para_datetime(desde)
        )
        primeiro = (await self._linhas(stmt))[0][0]
        return de_datetime(primeiro) if primeiro is not None else None

    async def oi_ate(self, simbolo: str, ate: InstanteMs) -> OiInstantaneo | None:
        stmt = (
            select(oi)
            .where(oi.c.simbolo == simbolo, oi.c.t <= para_datetime(ate))
            .order_by(oi.c.t.desc())
            .limit(1)
        )
        linhas = await self._linhas(stmt)
        if not linhas:
            return None
        x = linhas[0]._mapping
        return OiInstantaneo(simbolo, de_datetime(x["t"]), x["oi"])

    async def metrica(self, simbolo: str) -> Metrica | None:
        stmt = (
            select(metricas)
            .where(metricas.c.simbolo == simbolo)
            .order_by(metricas.c.carimbo.desc())
            .limit(1)
        )
        linhas = await self._linhas(stmt)
        if not linhas:
            return None
        x = linhas[0]
        return Metrica(
            simbolo,
            de_datetime(x.carimbo),
            x.oi,
            x.oi_valor,
            x.ls_top_pos,
            x.ls_contas,
            x.taker_ls,
            int(x.observado_em),
        )
