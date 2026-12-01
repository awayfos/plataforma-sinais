"""``RepositorioDiario`` no PostgreSQL. Toda consulta de cliente filtra por ``usuario_id``."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import asdict
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, delete, func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from sinais.core.dominio import Direcao, Expiracao
from sinais.core.tempo import InstanteMs, de_datetime, para_datetime
from sinais.diario.modelos import NovaOperacao, Operacao, Preferencias, Print
from sinais.diario.repositorio import CAMPOS_EDITAVEIS
from sinais.operacoes.liquidacao import ResultadoOperacao
from sinais.persistencia.tabelas_operacoes import (
    diario_operacoes,
    diario_preferencias,
    diario_prints,
)

O = diario_operacoes  # noqa: E741
P = diario_prints
_TEMPOS = ("entrada_t", "vencimento_t")


def _dec(x: Any) -> Decimal | None:
    return None if x is None else Decimal(x)


def _operacao(r: Any) -> Operacao:
    return Operacao(
        id=int(r.id), usuario_id=int(r.usuario_id), simbolo=r.simbolo,
        direcao=Direcao(r.direcao), expiracao=Expiracao(int(r.expiracao_s)),
        corretora=r.corretora, entrada_t=de_datetime(r.entrada_t),
        vencimento_t=de_datetime(r.vencimento_t), preco_entrada=_dec(r.preco_entrada),
        valor_centavos=int(r.valor_centavos), payout=float(r.payout), origem=r.origem,
        criado_em=de_datetime(r.criado_em), nota=r.nota, setup=r.setup, sinal_id=r.sinal_id,
        print_id=None if r.print_id is None else int(r.print_id),
        resultado=None if r.resultado is None else ResultadoOperacao(r.resultado),
        resultado_fonte=r.resultado_fonte, preco_entrada_binance=_dec(r.preco_entrada_binance),
        preco_final=_dec(r.preco_final),
    )  # fmt: skip


def _coluna(campo: str, valor: Any) -> tuple[str, Any]:
    if campo in _TEMPOS:
        return campo, para_datetime(valor)
    if campo == "expiracao":
        return "expiracao_s", int(valor)
    if campo == "direcao":
        return "direcao", Direcao(valor).value
    if campo == "resultado":
        return "resultado", None if valor is None else ResultadoOperacao(valor).value
    return campo, valor


def _print(r: Any) -> Print:
    return Print(int(r.id), int(r.usuario_id), r.tipo, int(r.tamanho), de_datetime(r.criado_em))


def _prefs(dados: Mapping[str, Any]) -> Preferencias:
    base = asdict(Preferencias())
    return Preferencias(**{k: dados.get(k, v) for k, v in base.items()})


def _valores(nova: NovaOperacao) -> dict[str, Any]:
    return dict(
        usuario_id=nova.usuario_id, simbolo=nova.simbolo, direcao=nova.direcao.value,
        expiracao_s=int(nova.expiracao), corretora=nova.corretora,
        entrada_t=para_datetime(nova.entrada_t), vencimento_t=para_datetime(nova.vencimento_t),
        preco_entrada=nova.preco_entrada, valor_centavos=nova.valor_centavos,
        payout=nova.payout, origem=nova.origem, nota=nova.nota, setup=nova.setup,
        sinal_id=nova.sinal_id, print_id=nova.print_id,
        resultado=None if nova.resultado is None else nova.resultado.value,
        resultado_fonte=nova.resultado_fonte, criado_em=para_datetime(nova.criado_em),
    )  # fmt: skip


class RepositorioDiarioPg:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def inserir(self, nova: NovaOperacao) -> Operacao:
        async with self._engine.begin() as conn:
            r = (await conn.execute(O.insert().values(**_valores(nova)).returning(*O.c))).one()
        return _operacao(r)

    async def obter(self, usuario_id: int, id_: int) -> Operacao | None:
        stmt = select(O).where(O.c.id == id_, O.c.usuario_id == usuario_id)
        async with self._engine.connect() as conn:
            r = (await conn.execute(stmt)).first()
        return None if r is None else _operacao(r)

    async def listar(
        self, usuario_id: int, inicio: InstanteMs | None = None, fim: InstanteMs | None = None
    ) -> list[Operacao]:
        cond = [O.c.usuario_id == usuario_id]
        if inicio is not None:
            cond.append(O.c.entrada_t >= para_datetime(inicio))
        if fim is not None:
            cond.append(O.c.entrada_t < para_datetime(fim))
        stmt = select(O).where(and_(*cond)).order_by(O.c.entrada_t.desc(), O.c.id.desc())
        async with self._engine.connect() as conn:
            return [_operacao(r) for r in (await conn.execute(stmt)).all()]

    async def atualizar(
        self, usuario_id: int, id_: int, campos: Mapping[str, Any]
    ) -> Operacao | None:
        invalidos = set(campos) - CAMPOS_EDITAVEIS
        if invalidos:
            raise ValueError(f"campos não editáveis: {sorted(invalidos)}")
        valores = dict(_coluna(k, v) for k, v in campos.items())
        stmt = (
            update(O)
            .where(O.c.id == id_, O.c.usuario_id == usuario_id)
            .values(**valores)
            .returning(*O.c)
        )
        async with self._engine.begin() as conn:
            r = (await conn.execute(stmt)).first()
        return None if r is None else _operacao(r)

    async def apagar(self, usuario_id: int, id_: int) -> bool:
        stmt = delete(O).where(O.c.id == id_, O.c.usuario_id == usuario_id).returning(O.c.print_id)
        async with self._engine.begin() as conn:
            r = (await conn.execute(stmt)).first()
            if r is None:
                return False
            if r.print_id is not None:
                usado = select(O.c.id).where(O.c.print_id == r.print_id).exists()
                await conn.execute(
                    delete(P).where(P.c.id == r.print_id, P.c.usuario_id == usuario_id, ~usado)
                )
        return True

    async def inserir_lote_exclusivo(
        self, usuario_id: int, preparar: Callable[[list[Operacao]], list[NovaOperacao]]
    ) -> list[Operacao]:
        async with self._engine.begin() as conn:
            # Trava por usuário até o fim da transação: duas importações não leem o mesmo
            # estado (a dedupe vale) e o lote entra inteiro ou nada.
            await conn.execute(
                text("SELECT pg_advisory_xact_lock(hashtext('diario:' || :u))"),
                {"u": str(usuario_id)},
            )
            existentes = [
                _operacao(r)
                for r in (await conn.execute(select(O).where(O.c.usuario_id == usuario_id))).all()
            ]
            novas = preparar(existentes)
            if not novas:
                return []
            linhas = (
                await conn.execute(O.insert().returning(*O.c), [_valores(n) for n in novas])
            ).all()
        return [_operacao(r) for r in linhas]

    async def apagar_print(self, usuario_id: int, id_: int) -> bool:
        stmt = delete(P).where(P.c.id == id_, P.c.usuario_id == usuario_id).returning(P.c.id)
        async with self._engine.begin() as conn:
            return (await conn.execute(stmt)).first() is not None

    async def uso_prints(self, usuario_id: int) -> tuple[int, int]:
        stmt = select(func.count(), func.coalesce(func.sum(P.c.tamanho), 0)).where(
            P.c.usuario_id == usuario_id
        )
        async with self._engine.connect() as conn:
            n, total = (await conn.execute(stmt)).one()
        return int(n), int(total)

    async def apagar_prints_orfaos(self, antes_de: InstanteMs) -> int:
        usado = select(O.c.id).where(O.c.print_id == P.c.id).exists()
        stmt = delete(P).where(P.c.criado_em < para_datetime(antes_de), ~usado).returning(P.c.id)
        async with self._engine.begin() as conn:
            return len((await conn.execute(stmt)).all())

    async def apagar_tudo(self, usuario_id: int) -> int:
        async with self._engine.begin() as conn:
            n = len(
                (
                    await conn.execute(
                        delete(O).where(O.c.usuario_id == usuario_id).returning(O.c.id)
                    )
                ).all()
            )
            await conn.execute(delete(P).where(P.c.usuario_id == usuario_id))
            await conn.execute(
                delete(diario_preferencias).where(diario_preferencias.c.usuario_id == usuario_id)
            )
        return n

    async def pendentes_binance(self, vencidas_ate: InstanteMs) -> list[Operacao]:
        stmt = (
            select(O)
            .where(O.c.resultado.is_(None), O.c.vencimento_t <= para_datetime(vencidas_ate))
            .order_by(O.c.vencimento_t, O.c.id)
            .limit(1000)
        )
        async with self._engine.connect() as conn:
            return [_operacao(r) for r in (await conn.execute(stmt)).all()]

    async def liquidar(
        self,
        id_: int,
        preco_entrada_binance: Decimal | None,
        preco_final: Decimal | None,
        resultado: ResultadoOperacao,
    ) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                update(O)
                .where(O.c.id == id_, O.c.resultado.is_(None))
                .values(
                    preco_entrada_binance=preco_entrada_binance,
                    preco_final=preco_final,
                    resultado=resultado.value,
                    resultado_fonte="binance",
                )
            )

    async def salvar_print(
        self, usuario_id: int, tipo: str, dados: bytes, agora: InstanteMs
    ) -> Print:
        stmt = (
            P.insert()
            .values(
                usuario_id=usuario_id,
                tipo=tipo,
                tamanho=len(dados),
                dados=dados,
                criado_em=para_datetime(agora),
            )  # fmt: skip
            .returning(P.c.id, P.c.usuario_id, P.c.tipo, P.c.tamanho, P.c.criado_em)
        )
        async with self._engine.begin() as conn:
            return _print((await conn.execute(stmt)).one())

    async def obter_print(self, usuario_id: int, id_: int) -> tuple[Print, bytes] | None:
        stmt = select(P).where(P.c.id == id_, P.c.usuario_id == usuario_id)
        async with self._engine.connect() as conn:
            r = (await conn.execute(stmt)).first()
        return None if r is None else (_print(r), bytes(r.dados))

    async def listar_prints(self, usuario_id: int) -> list[Print]:
        stmt = (
            select(P.c.id, P.c.usuario_id, P.c.tipo, P.c.tamanho, P.c.criado_em)
            .where(P.c.usuario_id == usuario_id)
            .order_by(P.c.id.desc())
        )
        async with self._engine.connect() as conn:
            return [_print(r) for r in (await conn.execute(stmt)).all()]

    async def preferencias(self, usuario_id: int) -> Preferencias:
        T = diario_preferencias  # noqa: N806
        async with self._engine.connect() as conn:
            r = (await conn.execute(select(T.c.dados).where(T.c.usuario_id == usuario_id))).first()
        return Preferencias() if r is None else _prefs(r[0])

    async def salvar_preferencias(self, usuario_id: int, p: Preferencias) -> None:
        T = diario_preferencias  # noqa: N806
        valores = {"dados": asdict(p), "consentimento_dados": p.consentimento_dados,
                   "atualizado_em": func.now()}  # fmt: skip
        stmt = (
            insert(T)
            .values(usuario_id=usuario_id, **valores)
            .on_conflict_do_update(index_elements=["usuario_id"], set_=valores)
        )
        async with self._engine.begin() as conn:
            await conn.execute(stmt)

    async def operacoes_consentidas(self) -> list[Operacao]:
        T = diario_preferencias  # noqa: N806
        stmt = (
            select(O)
            .join(T, T.c.usuario_id == O.c.usuario_id)
            .where(T.c.consentimento_dados.is_(True))
        )
        async with self._engine.connect() as conn:
            return [_operacao(r) for r in (await conn.execute(stmt)).all()]
