"""Repositório dos derivativos ao vivo no PostgreSQL/TimescaleDB (ver ``repositorio_futuros``)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import Table, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from sinais.core.tempo import InstanteMs, de_datetime, para_datetime
from sinais.persistencia.repositorio_futuros import TIPOS, Tipo, como_dicionario
from sinais.persistencia.tabelas_futuros import (
    futuros_funding,
    futuros_klines_1m,
    futuros_liquidacoes,
    futuros_mark,
    futuros_metricas,
    futuros_oi,
    futuros_premio_1m,
)

_TABELAS: dict[str, Table] = {
    "klines": futuros_klines_1m,
    "premio": futuros_premio_1m,
    "funding": futuros_funding,
    "metricas": futuros_metricas,
    "oi": futuros_oi,
    "mark": futuros_mark,
    "liquidacoes": futuros_liquidacoes,
}
_LOTE = 1000


class RepositorioFuturosPg:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def inserir(self, tipo: Tipo, itens: Sequence[Any]) -> int:
        tabela, campo = _TABELAS[tipo], TIPOS[tipo][1]
        linhas = []
        for it in itens:
            d = como_dicionario(it)
            d[campo] = para_datetime(d[campo])
            linhas.append(d)
        novos = 0
        async with self._engine.begin() as conn:
            for i in range(0, len(linhas), _LOTE):
                stmt = (
                    insert(tabela)
                    .values(linhas[i : i + _LOTE])
                    .on_conflict_do_nothing()
                    .returning(tabela.c.simbolo)
                )
                novos += len((await conn.execute(stmt)).all())
        return novos

    async def ultimo_instante(self, tipo: Tipo, simbolo: str) -> InstanteMs | None:
        tabela, campo = _TABELAS[tipo], TIPOS[tipo][1]
        async with self._engine.connect() as conn:
            valor = await conn.scalar(
                select(func.max(tabela.c[campo])).where(tabela.c.simbolo == simbolo)
            )
        return None if valor is None else de_datetime(valor)

    async def listar(
        self, tipo: Tipo, simbolo: str, inicio: InstanteMs, fim: InstanteMs
    ) -> list[Any]:
        tabela, (classe, campo) = _TABELAS[tipo], TIPOS[tipo]
        stmt = (
            select(tabela)
            .where(
                tabela.c.simbolo == simbolo,
                tabela.c[campo] >= para_datetime(inicio),
                tabela.c[campo] < para_datetime(fim),
            )
            .order_by(tabela.c[campo])
        )
        async with self._engine.connect() as conn:
            linhas = (await conn.execute(stmt)).all()
        saida = []
        for r in linhas:
            d = dict(r._mapping)
            d[campo] = de_datetime(d[campo])
            saida.append(classe(**d))
        return saida
