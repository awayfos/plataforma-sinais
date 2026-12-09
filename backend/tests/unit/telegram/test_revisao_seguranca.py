"""Revisão de segurança da PR #35: envio reconferido, token inválido, 429, conta inativa."""

import asyncio
from typing import Any

import httpx

from sinais.contas.modelos import StatusUsuario
from sinais.core.tempo import RelogioFixo
from sinais.telegram.cliente import ClienteTelegram
from sinais.telegram.fila import MAX_429, Item, Remetente
from sinais.telegram.notificacoes import ConferenciaEnvio
from sinais.telegram.partida import identificar
from sinais.telegram.servico_api import ServicoTelegramApi

from ..contas.dubles import T0
from .apoio import cena, gravado, usuarios
from .test_ligacao_comandos import msg

T = 1_800_000_000_000


def remetente_com(cena_: Any, enviados: list[Any], resposta: tuple[int, Any] | None = None) -> Any:
    def tratar(req: httpx.Request) -> httpx.Response:
        enviados.append(req)
        if resposta:
            return httpx.Response(resposta[0], json=resposta[1])
        return httpx.Response(200, json=gravado("send_message_ok"))

    cli = ClienteTelegram("1:x", httpx.AsyncClient(transport=httpx.MockTransport(tratar)))
    conf = ConferenciaEnvio(cena_.repo, cena_.amb.repo)
    return Remetente(cena_.fila, cli, None, conf)


def test_mensagem_na_fila_e_descartada_se_desvinculou_trocou_de_chat_ou_foi_apagado() -> None:
    async def caso() -> None:
        c = await cena()
        ana, bia = await usuarios(c)
        enviados: list[Any] = []
        r = remetente_com(c, enviados)
        for uid, chat in ((ana, 5), (bia, 6)):
            await c.vincular(uid, chat)
        # 1) tudo certo
        await c.fila.empurrar(Item(5, "ok", usuario_id=ana, tipo="sinais"), T)
        assert await r.rodada(T) == 1
        # 2) desvinculou depois de enfileirar
        await c.fila.empurrar(Item(5, "a", usuario_id=ana, tipo="sinais"), T + 2000)
        await c.repo.desvincular(ana)
        assert await r.rodada(T + 2000) == 0
        # 3) revinculou a OUTRO chat: a mensagem do chat antigo não sai
        await c.repo.vincular(ana, 99, T)
        await c.fila.empurrar(Item(5, "b", usuario_id=ana, tipo="sinais"), T + 4000)
        assert await r.rodada(T + 4000) == 0
        # 4) preferência desligada / pausada depois de enfileirar
        v = await c.repo.vinculo_por_usuario(bia)
        assert v is not None
        await c.fila.empurrar(Item(6, "c", usuario_id=bia, tipo="relatorio"), T + 6000)
        from dataclasses import replace

        await c.repo.salvar_preferencias(replace(v, tipos={**v.tipos, "relatorio": False}))
        assert await r.rodada(T + 6000) == 0
        # 5) conta anonimizada (desativada) ou apagada
        await c.repo.salvar_preferencias(v)
        await c.fila.empurrar(Item(6, "d", usuario_id=bia, tipo="sinais"), T + 8000)
        await c.amb.repo.atualizar_usuario(bia, {"status": StatusUsuario.DESATIVADO})
        assert await r.rodada(T + 8000) == 0
        await c.fila.empurrar(Item(6, "e", usuario_id=9999, tipo="sinais"), T + 10_000)
        assert await r.rodada(T + 10_000) == 0
        assert len(enviados) == 1

    asyncio.run(caso())


def test_admin_canal_e_respostas_do_bot_nao_sao_conferidos() -> None:
    async def caso() -> None:
        c = await cena()
        enviados: list[Any] = []
        r = remetente_com(c, enviados)
        await c.fila.empurrar(Item(4242, "admin"), T)
        await c.fila.empurrar(Item(-100123, "canal"), T)
        assert await r.rodada(T) == 2

    asyncio.run(caso())


def test_notificador_enfileira_com_usuario_e_tipo() -> None:
    async def caso() -> None:
        from .apoio import inserir_sinal

        c = await cena()
        ana, _ = await usuarios(c)
        await c.vincular(ana, 5)
        await c.notificador.varrer_sinais(c.agora)
        c.agora += 1000
        await inserir_sinal(c, "publico", decisao=c.agora)
        await c.notificador.varrer_sinais(c.agora)
        [(_, item)] = c.fila.itens
        assert item.usuario_id == ana and item.tipo == "sinais"

    asyncio.run(caso())


def test_429_repetido_tem_limite_e_descarta() -> None:
    async def caso() -> None:
        c = await cena()
        enviados: list[Any] = []
        r = remetente_com(c, enviados, (429, gravado("send_message_429")))
        await c.fila.empurrar(Item(1, "x"), T)
        agora = T
        for _ in range(MAX_429 + 2):
            await r.rodada(agora)
            if not c.fila.itens:
                break
            agora = c.fila.itens[0][0]
        assert c.fila.itens == [] and "429" in c.fila.mortas[0][1]
        assert len(enviados) == MAX_429

    asyncio.run(caso())


# ---- partida: token inválido e rede ----
class CliFalso:
    def __init__(self, respostas: list[Any]) -> None:
        self.respostas = respostas
        self.chamadas = 0

    async def get_me(self) -> dict[str, Any]:
        self.chamadas += 1
        r = self.respostas.pop(0)
        if isinstance(r, Exception):
            raise r
        return r  # type: ignore[no-any-return]


def test_token_invalido_publica_status_e_fica_ocioso_sem_sair() -> None:
    async def caso() -> None:
        from sinais.telegram.cliente import ErroTelegram

        status: list[dict[str, Any]] = []
        esperas: list[float] = []

        async def publicar(d: dict[str, Any]) -> None:
            status.append(d)

        async def esperar(s: float) -> bool:
            esperas.append(s)
            return len(esperas) >= 3  # depois de 3 ciclos ociosos, "parar"

        cli = CliFalso([ErroTelegram(401, "Unauthorized")])
        assert await identificar(cli, publicar, esperar) is None
        assert cli.chamadas == 1  # não insiste com token inválido
        assert status and all(s == {"ativo": False, "erro": "token_invalido"} for s in status)
        assert len(esperas) == 3

    asyncio.run(caso())


def test_erro_de_rede_tem_backoff_exponencial_com_teto_e_depois_funciona() -> None:
    async def caso() -> None:
        from sinais.telegram.cliente import ErroRede

        esperas: list[float] = []

        async def esperar(s: float) -> bool:
            esperas.append(s)
            return False

        async def publicar(d: dict[str, Any]) -> None: ...

        cli = CliFalso([ErroRede("ConnectError")] * 8 + [{"username": "ravora_bot"}])
        assert await identificar(cli, publicar, esperar, teto_s=30) == "ravora_bot"
        assert esperas == [1, 2, 4, 8, 16, 30, 30, 30]

    asyncio.run(caso())


def test_status_da_api_explica_token_invalido() -> None:
    async def caso() -> None:
        async def ler() -> dict[str, Any] | None:
            return {"ativo": False, "erro": "token_invalido"}

        async def limitar(k: str, j: int) -> int:
            return 1

        s = ServicoTelegramApi(
            __import__("sinais.telegram.repositorio", fromlist=["x"]).RepositorioTelegramMemoria(),
            ler,
            lambda: T0,
            limitar,
        )
        st = await s.status()
        assert st["ativo"] is False and "inválido" in st["aviso"]

    asyncio.run(caso())


# ---- conta inativa nos comandos ----
def test_comandos_de_conta_inativa_respondem_assinatura_inativa() -> None:
    async def caso() -> None:
        c = await cena()
        ana, bia = await usuarios(c, fim=T0 - 1000)  # assinatura já vencida
        await c.vincular(ana, 5)
        for cmd in ("/status", "/alertas", "/relatorio", "/sinais"):
            c.limpar()
            await c.bot.tratar(msg(5, cmd))
            assert "assinatura inativa" in c.textos(5)[0].lower(), cmd
        assert RelogioFixo is not None and bia

    asyncio.run(caso())


def test_assinatura_vencida_nao_recebe_sinais_nem_alertas() -> None:
    async def caso() -> None:
        from .apoio import inserir_sinal

        c = await cena()
        ana, _ = await usuarios(c, fim=T0 - 1000)
        await c.vincular(ana, 5)
        await c.notificador.varrer_sinais(c.agora)
        c.agora += 1000
        await inserir_sinal(c, "publico", decisao=c.agora)
        assert await c.notificador.varrer_sinais(c.agora) == 0

    asyncio.run(caso())
