"""``RepositorioSinais`` no PostgreSQL (mesmo contrato do dublê em memória)."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, func, literal, select, true, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from sinais.core.dominio import Direcao, Expiracao
from sinais.core.tempo import InstanteMs, de_datetime, para_datetime
from sinais.operacoes.liquidacao import DECIDIDOS, ResultadoOperacao
from sinais.operacoes.modelos import (
    PUBLICO,
    SOMBRA,
    Alerta,
    Contagem,
    EstadoEstrategia,
    EstatisticaPublica,
    Modo,
    NivelAlerta,
    NovoSinal,
    SinalRegistrado,
    novo_id,
    registrado,
)
from sinais.persistencia.tabelas_operacoes import alertas_admin, estrategias_estado, sinais_ao_vivo

S = sinais_ao_vivo
N_ULTIMOS = 100


def _ms(x: Any) -> int | None:
    return None if x is None else de_datetime(x)


def _sinal(r: Any) -> SinalRegistrado:
    return SinalRegistrado(
        id=r.id, estrategia=r.estrategia, simbolo=r.simbolo, direcao=Direcao(r.direcao),
        expiracao=Expiracao(int(r.expiracao_s)), decisao_t=de_datetime(r.decisao_t),
        janela_ate=de_datetime(r.janela_ate), preco_referencia=Decimal(r.preco_referencia),
        tolerancia=None if r.tolerancia is None else Decimal(r.tolerancia),
        vencimento_t=de_datetime(r.vencimento_t), modo=r.modo,
        entrada_t=de_datetime(r.entrada_t),
        preco_entrada=None if r.preco_entrada is None else Decimal(r.preco_entrada),
        preco_final=None if r.preco_final is None else Decimal(r.preco_final),
        resultado=None if r.resultado is None else ResultadoOperacao(r.resultado),
        liquidado_em=_ms(r.liquidado_em),
    )  # fmt: skip


class RepositorioSinaisPg:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def inserir(self, novo: NovoSinal) -> SinalRegistrado | None:
        r = registrado(novo_id(novo.decisao_t), novo)
        stmt = (
            insert(S)
            .values(
                id=r.id,
                estrategia=r.estrategia,
                simbolo=r.simbolo,
                direcao=r.direcao.value,
                expiracao_s=int(r.expiracao),
                decisao_t=para_datetime(r.decisao_t),
                janela_ate=para_datetime(r.janela_ate),
                preco_referencia=r.preco_referencia,
                tolerancia=r.tolerancia,
                vencimento_t=para_datetime(r.vencimento_t),
                modo=r.modo,
                entrada_t=para_datetime(r.entrada_t),
                resultado=None if r.resultado is None else r.resultado.value,
                liquidado_em=None if r.liquidado_em is None else para_datetime(r.liquidado_em),
            )  # fmt: skip
            # Qualquer índice único parcial (ativo da estratégia, público do ativo × expiração).
            .on_conflict_do_nothing()
            .returning(S.c.id)
        )
        async with self._engine.begin() as conn:
            criado = (await conn.execute(stmt)).first()
        return r if criado is not None else None

    async def publico_ativo(self, simbolo: str, expiracao: Expiracao) -> bool:
        stmt = select(S.c.id).where(
            S.c.resultado.is_(None),
            S.c.modo == PUBLICO,
            S.c.simbolo == simbolo,
            S.c.expiracao_s == int(expiracao),
        )
        async with self._engine.connect() as conn:
            return (await conn.execute(stmt.limit(1))).first() is not None

    async def pendentes(self, entrada_ate: InstanteMs) -> list[SinalRegistrado]:
        stmt = (
            select(S)
            .where(S.c.resultado.is_(None), S.c.entrada_t <= para_datetime(entrada_ate))
            .order_by(S.c.vencimento_t, S.c.id)
            .limit(1000)
        )
        async with self._engine.connect() as conn:
            return [_sinal(r) for r in (await conn.execute(stmt)).all()]

    async def liquidar(
        self,
        id_: str,
        preco_entrada: Decimal | None,
        preco_final: Decimal | None,
        resultado: ResultadoOperacao,
        agora: InstanteMs,
    ) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                update(S)
                .where(S.c.id == id_, S.c.resultado.is_(None))
                .values(
                    preco_entrada=preco_entrada,
                    preco_final=preco_final,
                    resultado=resultado.value,
                    liquidado_em=para_datetime(agora),
                )
            )

    async def listar(
        self,
        modo: Modo | None,
        simbolos: Sequence[str] | None,
        inicio: InstanteMs | None,
        fim: InstanteMs | None,
        limite: int,
    ) -> list[SinalRegistrado]:
        cond = []
        if modo is not None:
            cond.append(S.c.modo == modo)
        if simbolos is not None:
            cond.append(S.c.simbolo.in_(list(simbolos) or ["-"]))
        if inicio is not None:
            cond.append(S.c.decisao_t >= para_datetime(inicio))
        if fim is not None:
            cond.append(S.c.decisao_t < para_datetime(fim))
        stmt = (
            select(S)
            .where(and_(true(), *cond))
            .order_by(S.c.decisao_t.desc(), S.c.id.desc())
            .limit(limite)
        )
        async with self._engine.connect() as conn:
            return [_sinal(r) for r in (await conn.execute(stmt)).all()]

    async def resultados(
        self,
        estrategia: str,
        simbolo: str,
        expiracao: Expiracao,
        modo: Modo,
        n: int,
        desde: InstanteMs | None = None,
    ) -> list[ResultadoOperacao]:
        cond = [
            S.c.estrategia == estrategia,
            S.c.simbolo == simbolo,
            S.c.expiracao_s == int(expiracao),
            S.c.modo == modo,
            S.c.resultado.is_not(None),
        ]
        if desde is not None:
            cond.append(S.c.decisao_t >= para_datetime(desde))
        stmt = (
            select(S.c.resultado)
            .where(*cond)
            .order_by(S.c.vencimento_t.desc(), S.c.id.desc())
            .limit(n)
        )
        async with self._engine.connect() as conn:
            linhas = (await conn.execute(stmt)).all()
        return [ResultadoOperacao(r[0]) for r in reversed(linhas)]

    async def estado(
        self, estrategia: str, simbolo: str, expiracao: Expiracao
    ) -> EstadoEstrategia | None:
        E = estrategias_estado  # noqa: N806
        stmt = select(E).where(
            E.c.estrategia == estrategia, E.c.simbolo == simbolo, E.c.expiracao_s == int(expiracao)
        )
        async with self._engine.connect() as conn:
            r = (await conn.execute(stmt)).first()
        if r is None:
            return None
        return EstadoEstrategia(
            r.estrategia, r.simbolo, Expiracao(int(r.expiracao_s)), bool(r.ligada), r.motivo,
            bool(r.alerta_ativo), de_datetime(r.atualizado_em), _ms(r.rearmado_em),
        )  # fmt: skip

    async def definir_estado(self, estado: EstadoEstrategia) -> None:
        valores = {
            "ligada": estado.ligada,
            "motivo": estado.motivo,
            "alerta_ativo": estado.alerta_ativo,
            "atualizado_em": para_datetime(estado.atualizado_em),
            "rearmado_em": None
            if estado.rearmado_em is None
            else para_datetime(estado.rearmado_em),
        }
        stmt = (
            insert(estrategias_estado)
            .values(
                estrategia=estado.estrategia,
                simbolo=estado.simbolo,
                expiracao_s=int(estado.expiracao),
                **valores,
            )
            .on_conflict_do_update(
                index_elements=["estrategia", "simbolo", "expiracao_s"], set_=valores
            )
        )
        async with self._engine.begin() as conn:
            await conn.execute(stmt)

    async def alertar(
        self,
        t: InstanteMs,
        nivel: NivelAlerta,
        estrategia: str,
        simbolo: str,
        expiracao: Expiracao,
        mensagem: str,
    ) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                alertas_admin.insert().values(
                    t=para_datetime(t),
                    nivel=nivel,
                    estrategia=estrategia,
                    simbolo=simbolo,
                    expiracao_s=int(expiracao),
                    mensagem=mensagem,
                )  # fmt: skip
            )

    async def resumo(self) -> list[Contagem]:
        chave = (S.c.estrategia, S.c.simbolo, S.c.expiracao_s, S.c.modo)
        rotulo = func.coalesce(S.c.resultado, literal("PENDENTE"))
        contagens = select(*chave, rotulo.label("r"), func.count().label("n")).group_by(
            *chave, rotulo
        )
        ordem = (
            func.row_number()
            .over(partition_by=list(chave), order_by=(S.c.vencimento_t.desc(), S.c.id.desc()))
            .label("k")
        )
        decididos = (
            select(*chave, S.c.resultado, ordem)
            .where(S.c.resultado.in_([r.value for r in DECIDIDOS]))
            .subquery()
        )
        d = decididos.c
        ultimos = (
            select(
                d.estrategia,
                d.simbolo,
                d.expiracao_s,
                d.modo,
                func.count().label("n"),
                func.count().filter(d.resultado == "WIN").label("w"),
            )  # fmt: skip
            .where(d.k <= N_ULTIMOS)
            .group_by(d.estrategia, d.simbolo, d.expiracao_s, d.modo)
        )
        async with self._engine.connect() as conn:
            linhas = (await conn.execute(contagens)).all()
            recentes = {
                (r.estrategia, r.simbolo, int(r.expiracao_s), r.modo): (int(r.n), int(r.w))
                for r in (await conn.execute(ultimos)).all()
            }
        por: dict[tuple[str, str, int, str], dict[str, int]] = {}
        for r in linhas:
            por.setdefault((r.estrategia, r.simbolo, int(r.expiracao_s), r.modo), {})[r.r] = int(
                r.n
            )
        return [
            Contagem(
                e,
                s_,
                Expiracao(x),
                PUBLICO if m == PUBLICO else SOMBRA,
                cont,
                *recentes.get((e, s_, x, m), (0, 0)),
            )
            for (e, s_, x, m), cont in sorted(por.items())
        ]

    async def estatisticas_publicas(self) -> list[EstatisticaPublica]:
        stmt = (
            select(
                S.c.simbolo,
                S.c.expiracao_s,
                func.count().label("n"),
                func.count().filter(S.c.resultado == "WIN").label("w"),
                func.min(S.c.decisao_t).label("ini"),
                func.max(S.c.decisao_t).label("fim"),
            )
            .where(S.c.modo == PUBLICO, S.c.resultado.in_([r.value for r in DECIDIDOS]))
            .group_by(S.c.simbolo, S.c.expiracao_s)
            .order_by(S.c.simbolo, S.c.expiracao_s)
        )
        async with self._engine.connect() as conn:
            linhas = (await conn.execute(stmt)).all()
        return [
            EstatisticaPublica(
                r.simbolo,
                Expiracao(int(r.expiracao_s)),
                int(r.n),
                int(r.w),
                de_datetime(r.ini),
                de_datetime(r.fim),
            )  # fmt: skip
            for r in linhas
        ]

    async def alertas(self, limite: int) -> list[Alerta]:
        A = alertas_admin  # noqa: N806
        stmt = select(A).order_by(A.c.t.desc(), A.c.id.desc()).limit(limite)
        async with self._engine.connect() as conn:
            linhas = (await conn.execute(stmt)).all()
        return [
            Alerta(
                int(r.id),
                de_datetime(r._mapping["t"]),
                r.nivel,
                r.estrategia,
                r.simbolo,
                Expiracao(int(r.expiracao_s)),
                r.mensagem,
            )  # fmt: skip
            for r in linhas
        ]
