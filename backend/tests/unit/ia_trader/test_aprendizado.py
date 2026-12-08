import asyncio
from dataclasses import replace

from sinais.core.dominio import Expiracao
from sinais.ia_trader.aprendizado import aprender
from sinais.ia_trader.armazem import RepositorioIAMemoria
from sinais.ia_trader.estatisticas import OperacaoIA, resumo
from sinais.ia_trader.pesos import Pesos


def op(i: int, res: str | None, p: float = 0.6) -> OperacaoIA:
    razoes = [
        {"id": "pressao", "sinal": -1, "forca": 0.8, "texto": "x"},
        {"id": "tendencia_15m", "sinal": -1, "forca": 1.0, "texto": "y"},
    ]
    return OperacaoIA(f"op{i:04d}", "BTCUSDT", -1, Expiracao.M15, razoes, -3.0, p, 0, res,
                      vencimento_t=i * 1000, decisao_t=i * 1000)  # fmt: skip


def test_cada_liquidada_gera_uma_versao_e_so_uma_vez() -> None:
    async def caso() -> None:
        repo = RepositorioIAMemoria()
        for i, r in enumerate(["WIN", "LOSS", "EMPATE", None]):
            await repo.registrar(op(i, r))
        p = await aprender(repo, 5_000)
        assert p.versao == 2 and p.n["pressao"] == 2  # empate e aberta não ensinam
        assert [h.versao for h in await repo.historico_pesos(10)] == [2, 1]
        assert "LOSS" in (await repo.historico_pesos(1))[0].motivo
        assert (await aprender(repo, 6_000)).versao == 2  # nada novo → nada muda

    asyncio.run(caso())


def test_previsao_registrada_nao_muda_depois_do_aprendizado() -> None:
    async def caso() -> None:
        repo = RepositorioIAMemoria()
        antes = [op(i, "WIN" if i % 2 else "LOSS", p=0.61) for i in range(40)]
        for o in antes:
            await repo.registrar(o)
        await aprender(repo, 99)
        depois = {o.id: o for o in await repo.operacoes(100)}
        assert all(
            depois[o.id].p_prevista == 0.61 and depois[o.id].pontuacao == -3.0 for o in antes
        )
        r0 = resumo(antes, 0.86)
        r1 = resumo([replace(o, aprendida=True) for o in depois.values()], 0.86)
        assert (r0.n, r0.wins, r0.brier) == (r1.n, r1.wins, r1.brier)  # acurácia não é retocada

    asyncio.run(caso())


def test_pesos_atuais_retomam_a_ultima_versao() -> None:
    async def caso() -> None:
        repo = RepositorioIAMemoria()
        assert await repo.pesos_atuais() is None
        await repo.salvar_pesos(Pesos(3, {"a": 1.1}, {"a": 4}, 2.5, 7, "m"))
        assert (await repo.pesos_atuais()).versao == 3  # type: ignore[union-attr]

    asyncio.run(caso())


def test_nova_versao_e_marca_de_aprendida_vao_juntas_numa_so_operacao() -> None:
    class Atomico(RepositorioIAMemoria):
        chamadas: list[str]

        async def salvar_pesos(self, p: Pesos) -> None:
            raise AssertionError("salvar_pesos separado: não é atômico")

        async def marcar_aprendida(self, id_: str) -> None:
            raise AssertionError("marcar_aprendida separado: não é atômico")

    async def caso() -> None:
        repo = Atomico()
        await repo.registrar(op(0, "WIN"))
        p = await aprender(repo, 5_000)
        assert p.versao == 1 and (await repo.pendentes_aprendizado()) == []

    asyncio.run(caso())


def test_repo_em_memoria_guarda_o_preco_de_entrada_do_liquidador() -> None:
    async def caso() -> None:
        repo = RepositorioIAMemoria()
        await repo.registrar(op(0, None))
        await repo.sincronizar("op0000", "WIN", "47410.5", "47400")
        (o,) = await repo.operacoes(5)
        assert o.preco_entrada == "47410.5" and o.preco_final == "47400"

    asyncio.run(caso())
