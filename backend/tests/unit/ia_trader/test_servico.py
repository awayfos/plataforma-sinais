import asyncio
import json
from decimal import Decimal
from typing import Any

from sinais.core.dominio import Direcao, Expiracao
from sinais.ia_trader.armazem import RepositorioIAMemoria
from sinais.ia_trader.servico import FeedMemoria, ServicoIATrader
from sinais.operacoes.liquidacao import ResultadoOperacao
from sinais.operacoes.modelos import NovoSinal
from sinais.operacoes.repositorio import RepositorioSinaisMemoria

from .test_nucleo import T0, M, analise_baixa

DECISAO = T0 + 53 * M


def evento() -> dict[str, str]:
    a = analise_baixa()
    return {"analise": a.model_dump_json(), "simbolo": a.simbolo, "t": str(a.t)}


def montar(ticks: Any = None) -> tuple[Any, Any, Any, Any, Any]:
    repo, sinais, feed = RepositorioIAMemoria(), RepositorioSinaisMemoria(), FeedMemoria()
    relogio = {"t": DECISAO}
    s = ServicoIATrader(repo, sinais, feed, lambda: relogio["t"], ticks)
    return s, repo, sinais, feed, relogio


def test_pensa_abre_papel_em_sombra_e_nao_duplica() -> None:
    async def caso() -> None:
        s, repo, sinais, feed, _ = montar()
        await s.iniciar()
        pens = await s.processar(evento())
        assert pens is not None and pens.decisao == "opera"
        abertos = await sinais.listar("sombra", None, None, None, 10)
        assert {x.estrategia for x in abertos} == {"ia_trader"}
        assert {x.expiracao for x in abertos} == {Expiracao.M15, Expiracao.M5}
        ops = await repo.operacoes(10)
        assert {o.id for o in ops} == {x.id for x in abertos}
        assert all(o.pesos_versao == 0 and o.texto.startswith("03:53 — vou vender") for o in ops)
        assert (await feed.recentes(5))[0]["decisao"] == "opera"
        await s.processar(evento())  # já há operação aberta: não abre outra
        assert len(await sinais.listar("sombra", None, None, None, 10)) == 2
        assert await sinais.listar("publico", None, None, None, 10) == []

    asyncio.run(caso())


def test_evento_ruim_e_ignorado() -> None:
    async def caso() -> None:
        s, *_ = montar()
        assert await s.processar({"analise": "{"}) is None
        assert await s.processar({}) is None

    asyncio.run(caso())


def test_liquidacao_vira_resultado_e_aprendizado_uma_vez() -> None:
    async def caso() -> None:
        s, repo, sinais, _, rel = montar()
        await s.iniciar()
        await s.processar(evento())
        for x in await sinais.listar("sombra", None, None, None, 10):
            await sinais.liquidar(
                x.id, Decimal("47411"), Decimal("47400"), ResultadoOperacao.WIN, DECISAO + 10 * M
            )
        rel["t"] = DECISAO + 20 * M
        await s.ciclo()
        assert {o.resultado for o in await repo.operacoes(10)} == {"WIN"}
        versoes = [p.versao for p in await repo.historico_pesos(10)]
        assert versoes[0] == 2  # duas operações liquidadas → duas versões (além da inicial)
        await s.ciclo()
        assert [p.versao for p in await repo.historico_pesos(10)][0] == 2

    asyncio.run(caso())


def test_preco_de_entrada_vem_do_ultimo_tick_ate_a_entrada_nunca_depois() -> None:
    async def ticks(simbolo: str) -> list[str]:
        def tk(t: int, p: str) -> str:
            return json.dumps(
                {"simbolo": simbolo, "id": t, "preco": p, "qtd": "1", "t": t, "maker": False}
            )

        return [
            tk(DECISAO + 1000, "47410.00"),
            tk(DECISAO + 4000, "47405.50"),
            tk(DECISAO + 60_000, "1.0"),
        ]

    async def caso() -> None:
        s, repo, sinais, _, rel = montar(ticks)
        await s.iniciar()
        await s.processar(evento())
        rel["t"] = DECISAO + 30_000
        await s.ciclo()
        for o in await repo.operacoes(10):
            esperado = "47405.50" if o.entrada_t >= DECISAO + 4000 else "47410.00"
            assert o.preco_entrada_tick == esperado

    asyncio.run(caso())


def test_evento_atrasado_de_backlog_e_ignorado() -> None:
    async def caso() -> None:
        s, repo, sinais, feed, rel = montar()
        await s.iniciar()
        rel["t"] = DECISAO + 6_000  # reinício: evento com mais de ~5 s de atraso
        assert await s.processar(evento()) is None
        assert await feed.recentes(5) == []
        assert await sinais.listar("sombra", None, None, None, 10) == []
        rel["t"] = DECISAO + 4_000  # dentro da tolerância
        assert await s.processar(evento()) is not None

    asyncio.run(caso())


def test_sinal_de_sombra_decidido_depois_nunca_vira_razao() -> None:
    async def caso() -> None:
        s, _, sinais, _, _ = montar()
        await s.iniciar()
        futuro = NovoSinal(
            estrategia="vantagem:T1", simbolo="BTCUSDT", direcao=Direcao.COMPRA,
            expiracao=Expiracao.M15, decisao_t=DECISAO + M, janela_ate=DECISAO + 2 * M,
            preco_referencia=Decimal("47411"), tolerancia=None, vencimento_t=DECISAO + 16 * M,
            modo="sombra", entrada_t=DECISAO + M + 3000,
        )  # fmt: skip
        await sinais.inserir(futuro)
        pens = await s.processar(evento())
        assert pens is not None
        assert not any(r["id"].startswith("sombra_") for r in pens.razoes)

    asyncio.run(caso())
