"""Alertas do usuário e trader mental no PostgreSQL (mesmo contrato dos dublês em memória)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncEngine

from sinais.alertas.repositorio import Alerta
from sinais.core.dominio import Expiracao
from sinais.ia_trader.estatisticas import OperacaoIA
from sinais.ia_trader.pesos import Pesos
from sinais.persistencia.tabelas_operacoes import (
    alertas_usuario,
    ia_trader_operacoes,
    ia_trader_pesos,
)

A = alertas_usuario
OP = ia_trader_operacoes
P = ia_trader_pesos


def _alerta(r: Any) -> Alerta:
    return Alerta(
        r.id, int(r.usuario_id), r.simbolo, r.tipo, dict(r.parametros), bool(r.ativo),
        int(r.criado_em), None if r.disparado_em is None else int(r.disparado_em),
    )  # fmt: skip


class RepositorioAlertasPg:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def inserir(self, a: Alerta) -> None:
        async with self._engine.begin() as c:
            await c.execute(
                insert(A).values(
                    id=a.id,
                    usuario_id=a.usuario_id,
                    simbolo=a.simbolo,
                    tipo=a.tipo,
                    parametros=a.parametros,
                    ativo=a.ativo,
                    criado_em=a.criado_em,
                    disparado_em=a.disparado_em,
                )  # fmt: skip
            )

    async def listar(self, usuario_id: int) -> list[Alerta]:
        async with self._engine.connect() as c:
            rs = await c.execute(
                select(A).where(A.c.usuario_id == usuario_id).order_by(A.c.criado_em, A.c.id)
            )
            return [_alerta(r) for r in rs]

    async def obter(self, usuario_id: int, id_: str) -> Alerta | None:
        async with self._engine.connect() as c:
            r = (
                await c.execute(select(A).where(A.c.id == id_, A.c.usuario_id == usuario_id))
            ).first()
            return None if r is None else _alerta(r)

    async def atualizar(self, a: Alerta) -> None:
        async with self._engine.begin() as c:
            await c.execute(
                update(A)
                .where(A.c.id == a.id, A.c.usuario_id == a.usuario_id)
                .values(ativo=a.ativo, disparado_em=a.disparado_em)
            )

    async def remover(self, usuario_id: int, id_: str) -> bool:
        async with self._engine.begin() as c:
            r = await c.execute(delete(A).where(A.c.id == id_, A.c.usuario_id == usuario_id))
            return bool(r.rowcount)


def _op(r: Any) -> OperacaoIA:
    return OperacaoIA(
        id=r.sinal_id, simbolo=r.simbolo, direcao=int(r.direcao),
        expiracao=Expiracao(int(r.expiracao_s)), razoes=list(r.razoes),
        pontuacao=float(r.pontuacao), p_prevista=float(r.p_prevista),
        pesos_versao=int(r.pesos_versao), resultado=r.resultado, texto=r.texto,
        decisao_t=int(r.decisao_t), entrada_t=int(r.entrada_t), vencimento_t=int(r.vencimento_t),
        preco_referencia=r.preco_referencia, preco_entrada_tick=r.preco_entrada_tick,
        preco_final=r.preco_final, aprendida=bool(r.aprendida),
    )  # fmt: skip


class RepositorioIAPg:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def registrar(self, op: OperacaoIA) -> None:
        async with self._engine.begin() as c:
            await c.execute(
                insert(OP).values(
                    sinal_id=op.id,
                    simbolo=op.simbolo,
                    direcao=op.direcao,
                    expiracao_s=int(op.expiracao),
                    decisao_t=op.decisao_t,
                    entrada_t=op.entrada_t,
                    vencimento_t=op.vencimento_t,
                    preco_referencia=op.preco_referencia,
                    preco_entrada_tick=op.preco_entrada_tick,
                    razoes=op.razoes,
                    pontuacao=op.pontuacao,
                    p_prevista=op.p_prevista,
                    pesos_versao=op.pesos_versao,
                    texto=op.texto,
                    resultado=op.resultado,
                    preco_final=op.preco_final,
                    aprendida=False,
                )  # fmt: skip
            )

    async def _consulta(
        self, *condicoes: Any, limite: int = 1000, ordem: Any = None
    ) -> list[OperacaoIA]:
        async with self._engine.connect() as c:
            q = (
                select(OP)
                .where(*condicoes)
                .order_by(ordem if ordem is not None else OP.c.decisao_t.desc())
                .limit(limite)
            )
            return [_op(r) for r in await c.execute(q)]

    async def operacoes(self, limite: int) -> list[OperacaoIA]:
        return await self._consulta(limite=limite)

    async def abertas(self) -> list[OperacaoIA]:
        return await self._consulta(OP.c.resultado.is_(None))

    async def fixar_entrada_tick(self, id_: str, preco: str) -> None:
        async with self._engine.begin() as c:
            await c.execute(update(OP).where(OP.c.sinal_id == id_).values(preco_entrada_tick=preco))

    async def sincronizar(
        self, id_: str, resultado: str, preco_entrada: str | None, preco_final: str | None
    ) -> None:
        async with self._engine.begin() as c:
            await c.execute(
                update(OP)
                .where(OP.c.sinal_id == id_)
                .values(resultado=resultado, preco_final=preco_final)
            )

    async def pendentes_aprendizado(self) -> list[OperacaoIA]:
        return await self._consulta(
            OP.c.resultado.in_(("WIN", "LOSS")), OP.c.aprendida.is_(False), ordem=OP.c.vencimento_t
        )

    async def registrar_aprendizado(self, p: Pesos, id_: str) -> None:
        async with self._engine.begin() as c:  # uma transação: ou as duas coisas, ou nenhuma
            await c.execute(insert(P).values(**self._valores(p)))
            await c.execute(update(OP).where(OP.c.sinal_id == id_).values(aprendida=True))

    async def marcar_aprendida(self, id_: str) -> None:
        async with self._engine.begin() as c:
            await c.execute(update(OP).where(OP.c.sinal_id == id_).values(aprendida=True))

    async def pesos_atuais(self) -> Pesos | None:
        h = await self.historico_pesos(1)
        return h[0] if h else None

    async def salvar_pesos(self, p: Pesos) -> None:
        async with self._engine.begin() as c:
            await c.execute(insert(P).values(**self._valores(p)))

    @staticmethod
    def _valores(p: Pesos) -> dict[str, Any]:
        return {
            "versao": p.versao, "criado_em": p.criado_em, "valores": dict(p.valores),
            "n": dict(p.n), "limiar": p.limiar, "motivo": p.motivo,
        }  # fmt: skip

    async def historico_pesos(self, limite: int) -> list[Pesos]:
        async with self._engine.connect() as c:
            rs = await c.execute(select(P).order_by(P.c.versao.desc()).limit(limite))
            return [
                Pesos(
                    int(r.versao),
                    dict(r.valores),
                    dict(r.n),
                    float(r.limiar),
                    int(r.criado_em),
                    r.motivo,
                )
                for r in rs
            ]
