"""Contrato de ``RepositorioSinais``: os mesmos casos valem para o dublê e para o PostgreSQL."""

import asyncio
from collections.abc import Awaitable, Callable, Coroutine
from typing import Any
from decimal import Decimal

from sinais.core.dominio import Direcao, Expiracao
from sinais.operacoes.liquidacao import ResultadoOperacao
from sinais.operacoes.modelos import PUBLICO, SOMBRA, EstadoEstrategia, Modo, NovoSinal
from sinais.operacoes.repositorio import RepositorioSinais

T0 = 1795575600000
M = 60_000
type Fabrica = Callable[[], Awaitable[RepositorioSinais]]
R = ResultadoOperacao


def novo(
    i: int = 0,
    estrategia: str = "situacao:S1:topo",
    simbolo: str = "BTCUSDT",
    expiracao: Expiracao = Expiracao.M15,
    modo: Modo = SOMBRA,
) -> NovoSinal:
    d = T0 + i * M
    return NovoSinal(
        estrategia=estrategia,
        simbolo=simbolo,
        direcao=Direcao.VENDA,
        expiracao=expiracao,
        decisao_t=d,
        janela_ate=d + 5 * M,
        preco_referencia=Decimal("43120.55"),
        tolerancia=Decimal("12.5"),
        vencimento_t=d + 15 * M,
        modo=modo,
    )


def _rodar(f: Callable[[], Coroutine[Any, Any, None]]) -> None:
    asyncio.run(f())


def um_ativo_por_combinacao(fabrica: Fabrica) -> None:
    async def caso() -> None:
        repo = await fabrica()
        a = await repo.inserir(novo(0))
        assert a is not None and a.resultado is None and a.preco_referencia == Decimal("43120.55")
        assert await repo.inserir(novo(1)) is None
        assert await repo.inserir(novo(1, estrategia="situacao:S2:topo")) is not None
        assert await repo.inserir(novo(1, expiracao=Expiracao.M5)) is not None
        await repo.liquidar(a.id, Decimal("1"), Decimal("2"), R.LOSS, T0 + 16 * M)
        assert await repo.inserir(novo(20)) is not None

    _rodar(caso)


def pendentes_e_liquidacao(fabrica: Fabrica) -> None:
    async def caso() -> None:
        repo = await fabrica()
        a = await repo.inserir(novo(0))
        b = await repo.inserir(novo(10, estrategia="outra"))
        assert a and b
        assert [s.id for s in await repo.pendentes(T0 + 15 * M)] == [a.id]
        assert {s.id for s in await repo.pendentes(T0 + 60 * M)} == {a.id, b.id}
        await repo.liquidar(a.id, Decimal("10.5"), Decimal("10.25"), R.WIN, T0 + 15 * M + 3000)
        [s] = await repo.listar(None, None, T0, T0 + 1, 10)
        assert s.resultado is R.WIN and s.preco_final == Decimal("10.25")
        assert s.preco_entrada == Decimal("10.5") and s.liquidado_em == T0 + 15 * M + 3000
        # liquidar de novo não muda nada
        await repo.liquidar(a.id, None, None, R.SEM_DADO, T0 + 99 * M)
        [s] = await repo.listar(None, None, T0, T0 + 1, 10)
        assert s.resultado is R.WIN
        assert [x.id for x in await repo.pendentes(T0 + 60 * M)] == [b.id]

    _rodar(caso)


def listar_filtra_por_modo_simbolo_e_periodo(fabrica: Fabrica) -> None:
    async def caso() -> None:
        repo = await fabrica()
        await repo.inserir(novo(0))
        await repo.inserir(novo(1, estrategia="p", modo=PUBLICO))
        await repo.inserir(novo(2, estrategia="e", simbolo="ETHUSDT"))
        assert [s.decisao_t for s in await repo.listar(None, None, None, None, 10)] == [
            T0 + 2 * M,
            T0 + M,
            T0,
        ]
        assert [s.estrategia for s in await repo.listar(PUBLICO, None, None, None, 10)] == ["p"]
        assert len(await repo.listar(None, ["ETHUSDT"], None, None, 10)) == 1
        assert len(await repo.listar(None, [], None, None, 10)) == 0
        assert len(await repo.listar(None, None, T0 + M, T0 + 2 * M, 10)) == 1
        assert len(await repo.listar(None, None, None, None, 2)) == 2
        assert await repo.publico_ativo("BTCUSDT", Expiracao.M15)
        assert not await repo.publico_ativo("ETHUSDT", Expiracao.M15)
        assert not await repo.publico_ativo("BTCUSDT", Expiracao.M5)

    _rodar(caso)


def resultados_em_ordem_e_estado_e_alertas(fabrica: Fabrica) -> None:
    async def caso() -> None:
        repo = await fabrica()
        for i, r in enumerate([R.WIN, R.LOSS, R.EMPATE]):
            s = await repo.inserir(novo(i * 20, modo=PUBLICO))
            assert s
            await repo.liquidar(s.id, Decimal(1), Decimal(1), r, T0 + i * 20 * M + 15 * M)
        await repo.inserir(novo(100, modo=PUBLICO))  # pendente: fora
        rs = await repo.resultados("situacao:S1:topo", "BTCUSDT", Expiracao.M15, PUBLICO, 10)
        assert rs == [R.WIN, R.LOSS, R.EMPATE]
        assert await repo.resultados("situacao:S1:topo", "BTCUSDT", Expiracao.M15, PUBLICO, 2) == [
            R.LOSS,
            R.EMPATE,
        ]
        assert await repo.resultados("situacao:S1:topo", "BTCUSDT", Expiracao.M15, SOMBRA, 9) == []
        assert await repo.estado("x", "BTCUSDT", Expiracao.M1) is None
        e = EstadoEstrategia("x", "BTCUSDT", Expiracao.M1, False, "desligada", True, T0)
        await repo.definir_estado(e)
        await repo.definir_estado(e)
        assert await repo.estado("x", "BTCUSDT", Expiracao.M1) == e
        await repo.alertar(T0, "aviso", "x", "BTCUSDT", Expiracao.M1, "primeiro")
        await repo.alertar(T0 + 1, "desligamento", "x", "BTCUSDT", Expiracao.M1, "segundo")
        [a, b] = await repo.alertas(10)
        assert (a.mensagem, a.nivel, b.mensagem) == ("segundo", "desligamento", "primeiro")
        assert a.expiracao is Expiracao.M1

    _rodar(caso)


CASOS = [
    um_ativo_por_combinacao,
    pendentes_e_liquidacao,
    listar_filtra_por_modo_simbolo_e_periodo,
    resultados_em_ordem_e_estado_e_alertas,
]
