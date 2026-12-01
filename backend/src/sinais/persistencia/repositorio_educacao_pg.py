"""Progresso dos cursos e rodadas do treino no PostgreSQL (migração 0004).

Mesmos contratos de ``RepositorioProgressoMemoria`` e ``RepositorioTreinoMemoria``: toda consulta
filtra pelo ``usuario_id`` recebido da sessão.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    Float,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    func,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from sinais.aprender.progresso import Certificado, RegistroAula
from sinais.core.tempo import InstanteMs, de_datetime, para_datetime
from sinais.treino.servico import NovaRodada, Resposta, Rodada

TS = DateTime(timezone=True)
PRECO = Numeric(28, 12)
_meta = MetaData()

aprender_progresso = Table(
    "aprender_progresso",
    _meta,
    Column("usuario_id", BigInteger, primary_key=True),
    Column("aula_id", String(80), primary_key=True),
    Column("versao", Integer, nullable=False),
    Column("tentativas", Integer, nullable=False),
    Column("melhor_nota", Float, nullable=False),
    Column("concluida_em", TS),
    Column("ultima_tentativa_em", TS, nullable=False),
)
aprender_certificados = Table(
    "aprender_certificados",
    _meta,
    Column("usuario_id", BigInteger, primary_key=True),
    Column("trilha", String(16), primary_key=True),
    Column("codigo", String(20), nullable=False),
    Column("emitido_em", TS, nullable=False),
)
treino_rodadas = Table(
    "treino_rodadas",
    _meta,
    Column("id", BigInteger, primary_key=True),
    Column("usuario_id", BigInteger, nullable=False),
    Column("simbolo", String(32), nullable=False),
    Column("tg", String(4), nullable=False),
    Column("corte_t", TS, nullable=False),
    Column("preco_entrada", PRECO, nullable=False),
    Column("criada_em", TS, nullable=False),
    Column("respondida_em", TS),
    Column("decisao", String(12)),
    Column("expiracao", String(4)),
    Column("vencimento_t", TS),
    Column("preco_vencimento", PRECO),
    Column("resultado", String(12)),
)


def _ms(dt: Any) -> InstanteMs | None:
    return None if dt is None else de_datetime(dt)


def _registro(r: Any) -> RegistroAula:
    return RegistroAula(
        r.usuario_id,
        r.aula_id,
        r.versao,
        r.tentativas,
        float(r.melhor_nota),
        _ms(r.concluida_em),
        de_datetime(r.ultima_tentativa_em),
    )


def _certificado(r: Any) -> Certificado:
    return Certificado(r.usuario_id, r.trilha, r.codigo, de_datetime(r.emitido_em))


class RepositorioProgressoPg:  # pragma: no cover - testado na integração
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def progresso(self, usuario_id: int) -> list[RegistroAula]:
        t = aprender_progresso
        stmt = select(t).where(t.c.usuario_id == usuario_id).order_by(t.c.aula_id)
        async with self._engine.connect() as conn:
            return [_registro(r) for r in (await conn.execute(stmt)).all()]

    async def registrar_tentativa(
        self, usuario_id: int, aula_id: str, versao: int, nota: float, aprovada: bool, agora: int
    ) -> RegistroAula:
        t = aprender_progresso
        quando = para_datetime(agora)
        concluida = quando if aprovada else None
        stmt = (
            insert(t)
            .values(
                usuario_id=usuario_id,
                aula_id=aula_id,
                versao=versao,
                tentativas=1,
                melhor_nota=nota,
                concluida_em=concluida,
                ultima_tentativa_em=quando,
            )
            .on_conflict_do_update(
                index_elements=[t.c.usuario_id, t.c.aula_id],
                set_={
                    "versao": versao,
                    "tentativas": t.c.tentativas + 1,
                    "melhor_nota": func.greatest(t.c.melhor_nota, nota),
                    "concluida_em": func.coalesce(t.c.concluida_em, concluida),
                    "ultima_tentativa_em": quando,
                },
            )
            .returning(*t.c)
        )
        async with self._engine.begin() as conn:
            return _registro((await conn.execute(stmt)).one())

    async def certificados(self, usuario_id: int) -> list[Certificado]:
        t = aprender_certificados
        stmt = select(t).where(t.c.usuario_id == usuario_id).order_by(t.c.emitido_em)
        async with self._engine.connect() as conn:
            return [_certificado(r) for r in (await conn.execute(stmt)).all()]

    async def emitir_certificado(
        self, usuario_id: int, trilha: str, codigo: str, agora: int
    ) -> tuple[Certificado, bool]:
        t = aprender_certificados
        stmt = (
            insert(t)
            .values(
                usuario_id=usuario_id, trilha=trilha, codigo=codigo, emitido_em=para_datetime(agora)
            )
            .on_conflict_do_nothing(index_elements=[t.c.usuario_id, t.c.trilha])
            .returning(*t.c)
        )
        async with self._engine.begin() as conn:
            nova = (await conn.execute(stmt)).one_or_none()
            if nova is not None:
                return _certificado(nova), True
            existente = (
                await conn.execute(
                    select(t).where(t.c.usuario_id == usuario_id, t.c.trilha == trilha)
                )
            ).one()
            return _certificado(existente), False


def _rodada(r: Any) -> Rodada:
    return Rodada(
        id=r.id,
        usuario_id=r.usuario_id,
        simbolo=r.simbolo,
        tg=r.tg,
        corte_t=de_datetime(r.corte_t),
        preco_entrada=Decimal(r.preco_entrada),
        criada_em=de_datetime(r.criada_em),
        respondida_em=_ms(r.respondida_em),
        decisao=r.decisao,
        expiracao=r.expiracao,
        vencimento_t=_ms(r.vencimento_t),
        preco_vencimento=None if r.preco_vencimento is None else Decimal(r.preco_vencimento),
        resultado=r.resultado,
    )


class RepositorioTreinoPg:  # pragma: no cover - testado na integração
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def criar(self, nova: NovaRodada) -> Rodada:
        t = treino_rodadas
        stmt = (
            insert(t)
            .values(
                usuario_id=nova.usuario_id,
                simbolo=nova.simbolo,
                tg=nova.tg,
                corte_t=para_datetime(nova.corte_t),
                preco_entrada=nova.preco_entrada,
                criada_em=para_datetime(nova.criada_em),
            )
            .returning(*t.c)
        )
        async with self._engine.begin() as conn:
            return _rodada((await conn.execute(stmt)).one())

    async def obter(self, usuario_id: int, rodada_id: int) -> Rodada | None:
        t = treino_rodadas
        stmt = select(t).where(t.c.id == rodada_id, t.c.usuario_id == usuario_id)
        async with self._engine.connect() as conn:
            linha = (await conn.execute(stmt)).one_or_none()
        return None if linha is None else _rodada(linha)

    async def responder(self, usuario_id: int, rodada_id: int, r: Resposta) -> Rodada | None:
        t = treino_rodadas
        stmt = (
            update(t)
            .where(t.c.id == rodada_id, t.c.usuario_id == usuario_id, t.c.respondida_em.is_(None))
            .values(
                respondida_em=para_datetime(r.respondida_em),
                decisao=r.decisao,
                expiracao=r.expiracao,
                vencimento_t=para_datetime(r.vencimento_t),
                preco_vencimento=r.preco_vencimento,
                resultado=r.resultado,
            )
            .returning(*t.c)
        )
        async with self._engine.begin() as conn:
            linha = (await conn.execute(stmt)).one_or_none()
        return None if linha is None else _rodada(linha)

    async def resultados(self, usuario_id: int) -> list[Any]:
        t = treino_rodadas
        stmt = (
            select(t.c.resultado)
            .where(t.c.usuario_id == usuario_id, t.c.resultado.is_not(None))
            .order_by(t.c.respondida_em, t.c.id)
        )
        async with self._engine.connect() as conn:
            return [r.resultado for r in (await conn.execute(stmt)).all()]


class LimitesHistoricoPg:  # pragma: no cover - testado na integração
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def limites(self, simbolo: str) -> tuple[InstanteMs, InstanteMs] | None:
        from sinais.persistencia.tabelas import candles_1m

        t = candles_1m
        stmt = select(func.min(t.c.abertura), func.max(t.c.abertura)).where(t.c.simbolo == simbolo)
        async with self._engine.connect() as conn:
            primeiro, ultimo = (await conn.execute(stmt)).one()
        if primeiro is None or ultimo is None:
            return None
        return de_datetime(primeiro), de_datetime(ultimo)
