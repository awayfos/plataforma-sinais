"""Contrato de ``RepositorioDiario`` (dublê e PostgreSQL). Usuários 1 (A) e 2 (B) existem."""

import asyncio
from collections.abc import Awaitable, Callable, Coroutine
from dataclasses import replace
from decimal import Decimal
from typing import Any

from sinais.core.dominio import Direcao, Expiracao
from sinais.diario.modelos import NovaOperacao, Preferencias
from sinais.diario.repositorio import RepositorioDiario
from sinais.operacoes.liquidacao import ResultadoOperacao

T0 = 1796050800000
M = 60_000
A, B = 1, 2
R = ResultadoOperacao
type Fabrica = Callable[[], Awaitable[RepositorioDiario]]
PNG = b"\x89PNG\r\n\x1a\n" + bytes(range(256))


def nova(usuario_id: int = A, i: int = 0, **extra: Any) -> NovaOperacao:
    base = NovaOperacao(
        usuario_id=usuario_id, simbolo="BTCUSDT", direcao=Direcao.COMPRA,
        expiracao=Expiracao.M5, corretora="exnova", entrada_t=T0 + i * M,
        vencimento_t=T0 + i * M + 5 * M, preco_entrada=Decimal("43120.55"),
        valor_centavos=1000, payout=0.86, origem="toque", criado_em=T0 + i * M,
        nota="minha nota", setup="rompimento", sinal_id=None,
    )  # fmt: skip
    return replace(base, **extra)


def _rodar(f: Callable[[], Coroutine[Any, Any, None]]) -> None:
    asyncio.run(f())


def isolamento_entre_usuarios(fabrica: Fabrica) -> None:
    async def caso() -> None:
        repo = await fabrica()
        a = await repo.inserir(nova(A))
        b = await repo.inserir(nova(B, 1))
        assert a.preco_entrada == Decimal("43120.55") and a.payout == 0.86
        assert await repo.obter(A, a.id) == a
        assert await repo.obter(B, a.id) is None
        assert [o.id for o in await repo.listar(A)] == [a.id]
        assert [o.id for o in await repo.listar(B)] == [b.id]
        assert await repo.atualizar(B, a.id, {"nota": "invadido"}) is None
        assert not await repo.apagar(B, a.id)
        assert (await repo.obter(A, a.id)) == a
        p = await repo.salvar_print(A, "image/png", PNG, T0)
        assert await repo.obter_print(B, p.id) is None
        got = await repo.obter_print(A, p.id)
        assert got is not None and got[1] == PNG and got[0].tamanho == len(PNG)
        assert [x.id for x in await repo.listar_prints(A)] == [p.id]
        assert await repo.listar_prints(B) == []

    _rodar(caso)


def atualizar_listar_e_apagar(fabrica: Fabrica) -> None:
    async def caso() -> None:
        repo = await fabrica()
        a = await repo.inserir(nova(A, 0))
        b = await repo.inserir(nova(A, 10, origem="manual", sinal_id="0190-x"))
        assert [o.id for o in await repo.listar(A)] == [b.id, a.id]
        assert [o.id for o in await repo.listar(A, T0 + M, None)] == [b.id]
        assert [o.id for o in await repo.listar(A, None, T0 + 10 * M)] == [a.id]
        e = await repo.atualizar(
            A, a.id, {"nota": "editada", "resultado": R.LOSS, "resultado_fonte": "manual",
                      "direcao": Direcao.VENDA, "expiracao": Expiracao.M15}
        )  # fmt: skip
        assert e is not None and e.nota == "editada" and e.resultado is R.LOSS
        assert e.direcao is Direcao.VENDA and e.expiracao is Expiracao.M15
        assert await repo.obter(A, a.id) == e
        assert b.sinal_id == "0190-x" and b.origem == "manual"
        assert await repo.apagar(A, a.id)
        assert await repo.obter(A, a.id) is None

    _rodar(caso)


def liquidacao_binance_nunca_sobrescreve_o_manual(fabrica: Fabrica) -> None:
    async def caso() -> None:
        repo = await fabrica()
        a = await repo.inserir(nova(A, 0))
        b = await repo.inserir(nova(B, 1, resultado=R.WIN, resultado_fonte="manual"))
        c = await repo.inserir(nova(A, 100))
        assert [o.id for o in await repo.pendentes_binance(T0 + 10 * M)] == [a.id]
        await repo.liquidar(a.id, Decimal("1.5"), Decimal("2.5"), R.WIN)
        await repo.liquidar(b.id, None, None, R.SEM_DADO)
        x = await repo.obter(A, a.id)
        assert x and x.resultado is R.WIN and x.resultado_fonte == "binance"
        assert x.preco_final == Decimal("2.5") and x.preco_entrada_binance == Decimal("1.5")
        y = await repo.obter(B, b.id)
        assert y and y.resultado is R.WIN and y.resultado_fonte == "manual"
        assert [o.id for o in await repo.pendentes_binance(T0 + 999 * M)] == [c.id]

    _rodar(caso)


def preferencias_consentimento_e_apagar_tudo(fabrica: Fabrica) -> None:
    async def caso() -> None:
        repo = await fabrica()
        assert await repo.preferencias(A) == Preferencias()
        p = Preferencias(corretora="polarium", payout=0.9, valor_centavos=500,
                         banca_centavos=100_000, risco_pct=2.0, stop_perda_centavos=3000,
                         stop_ganho_centavos=5000, max_perdas_seguidas=4,
                         consentimento_dados=True, consentimento_em=T0,
                         mapeamentos={"exnova": {"colunas": {"horario": 0}}})  # fmt: skip
        await repo.salvar_preferencias(A, p)
        await repo.salvar_preferencias(A, p)
        assert await repo.preferencias(A) == p
        assert await repo.preferencias(B) == Preferencias()
        a = await repo.inserir(nova(A))
        await repo.inserir(nova(B))
        assert [o.id for o in await repo.operacoes_consentidas()] == [a.id]
        await repo.salvar_print(A, "image/png", PNG, T0)
        assert await repo.apagar_tudo(A) == 1
        assert await repo.listar(A) == [] and await repo.listar_prints(A) == []
        assert await repo.preferencias(A) == Preferencias()
        assert len(await repo.listar(B)) == 1

    _rodar(caso)


def lote_exclusivo_prints_orfaos_e_cota(fabrica: Fabrica) -> None:
    async def caso() -> None:
        repo = await fabrica()
        vistos: list[int] = []

        def preparar(existentes: list) -> list[NovaOperacao]:  # type: ignore[type-arg]
            vistos.append(len(existentes))
            return [nova(A, 10), nova(A, 11)]

        assert len(await repo.inserir_lote_exclusivo(A, preparar)) == 2
        assert len(await repo.inserir_lote_exclusivo(A, preparar)) == 2
        assert vistos == [0, 2]  # a segunda leu o que a primeira gravou
        p = await repo.salvar_print(A, "image/png", PNG, T0)
        p2 = await repo.salvar_print(A, "image/png", PNG, T0 + 1)
        assert await repo.uso_prints(A) == (2, 2 * len(PNG)) and await repo.uso_prints(B) == (0, 0)
        o1 = await repo.inserir(nova(A, 20, print_id=p.id))
        o2 = await repo.inserir(nova(A, 21, print_id=p.id))
        assert await repo.apagar(A, o1.id)
        assert await repo.obter_print(A, p.id) is not None  # o2 ainda usa
        assert await repo.apagar(A, o2.id)
        assert await repo.obter_print(A, p.id) is None  # órfão: apagado junto
        o3 = await repo.inserir(nova(A, 22, print_id=p2.id))
        assert not await repo.apagar_print(B, p2.id)
        assert await repo.apagar_print(A, p2.id)
        x = await repo.obter(A, o3.id)
        assert x is not None and x.print_id is None
        velho = await repo.salvar_print(A, "image/png", PNG, T0)
        novo_p = await repo.salvar_print(A, "image/png", PNG, T0 + 10 * M)
        usado = await repo.salvar_print(A, "image/png", PNG, T0)
        await repo.inserir(nova(A, 30, print_id=usado.id))
        assert await repo.apagar_prints_orfaos(T0 + M) == 1
        assert await repo.obter_print(A, velho.id) is None
        assert await repo.obter_print(A, novo_p.id) is not None
        assert await repo.obter_print(A, usado.id) is not None

    _rodar(caso)


CASOS = [
    lote_exclusivo_prints_orfaos_e_cota,
    isolamento_entre_usuarios,
    atualizar_listar_e_apagar,
    liquidacao_binance_nunca_sobrescreve_o_manual,
    preferencias_consentimento_e_apagar_tudo,
]
