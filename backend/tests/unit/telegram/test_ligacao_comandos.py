import asyncio
from typing import Any

from sinais.telegram.ligacao import VALIDADE_MS, ServicoLigacao, hash_token, link_profundo
from sinais.telegram.repositorio import RepositorioTelegramMemoria

from ..contas.dubles import T0
from .apoio import cena, gravado, inserir_sinal, usuarios


def msg(chat: int, texto: str) -> dict[str, Any]:
    return {
        "update_id": 1,
        "message": {"message_id": 1, "chat": {"id": chat, "type": "private"}, "text": texto},
    }


def cb(chat: int, dados: str) -> dict[str, Any]:
    return {
        "update_id": 2,
        "callback_query": {
            "id": "1",
            "data": dados,
            "message": {"message_id": 1, "chat": {"id": chat, "type": "private"}},
        },
    }


def test_token_guardado_em_hash_uso_unico_e_expira_em_10_minutos() -> None:
    async def caso() -> None:
        repo = RepositorioTelegramMemoria()
        s = ServicoLigacao(repo)
        token, expira = await s.gerar(7, T0)
        assert expira == T0 + VALIDADE_MS == T0 + 600_000
        assert token not in repo._tokens and hash_token(token) in repo._tokens
        assert await s.concluir(token, 555, T0 + 1000) == 7
        assert (await repo.vinculo_por_chat(555)).usuario_id == 7  # type: ignore[union-attr]
        assert await s.concluir(token, 556, T0 + 2000) is None  # já usado
        t2, _ = await s.gerar(7, T0)
        assert await s.concluir(t2, 555, T0 + VALIDADE_MS) is None  # expirou
        assert await s.concluir("curto", 1, T0) is None
        assert link_profundo("bot", "tk") == "https://t.me/bot?start=tk"

    asyncio.run(caso())


def test_novo_token_invalida_o_anterior_e_chat_novo_substitui_vinculo() -> None:
    async def caso() -> None:
        repo = RepositorioTelegramMemoria()
        s = ServicoLigacao(repo)
        a, _ = await s.gerar(1, T0)
        b, _ = await s.gerar(1, T0)
        assert await s.concluir(a, 10, T0) is None
        assert await s.concluir(b, 10, T0) == 1
        c, _ = await s.gerar(2, T0)
        assert await s.concluir(c, 10, T0) == 2  # o mesmo chat passa para a outra conta
        assert await repo.vinculo_por_usuario(1) is None

    asyncio.run(caso())


def test_start_mostra_aviso_de_risco_sem_pedir_senha() -> None:
    async def caso() -> None:
        c = await cena()
        assert await c.bot.tratar(msg(5, "/start")) == "start"
        t = c.textos(5)[0]
        assert "risco" in t.lower() and "Conectar Telegram" in t
        assert "nunca" in t and "senha" in t  # promete não pedir senha
        assert "garant" not in t.lower().replace("não garantem", "")

    asyncio.run(caso())


def test_start_com_token_liga_e_token_invalido_orienta() -> None:
    async def caso() -> None:
        c = await cena()
        ana, _ = await usuarios(c)
        token, _ = await c.bot._d.ligacao.gerar(ana, c.agora)
        await c.bot.tratar(msg(5, f"/start {token}"))
        assert (await c.repo.vinculo_por_chat(5)).usuario_id == ana  # type: ignore[union-attr]
        assert "Conta conectada" in c.textos(5)[0]
        c.limpar()
        await c.bot.tratar(msg(6, "/start " + "x" * 30))
        assert "expirou" in c.textos(6)[0] and await c.repo.vinculo_por_chat(6) is None

    asyncio.run(caso())


def test_nao_vinculado_so_ve_start_e_ajuda() -> None:
    async def caso() -> None:
        c = await cena()
        for cmd in ("/status", "/alertas", "/sinais", "/relatorio", "/parar"):
            assert await c.bot.tratar(msg(9, cmd)) == "nao_conectado"
        assert await c.bot.tratar(msg(9, "/ajuda")) == "ajuda"
        # grupos e texto livre são ignorados
        grupo = msg(9, "/status")
        grupo["message"]["chat"]["type"] = "group"
        assert await c.bot.tratar(grupo) is None
        assert await c.bot.tratar(msg(9, "oi")) is None

    asyncio.run(caso())


def test_status_alertas_toggle_e_parar() -> None:
    async def caso() -> None:
        c = await cena()
        ana, bia = await usuarios(c)
        await c.vincular(ana, 5)
        await c.vincular(bia, 6)
        from sinais.alertas.repositorio import Alerta

        await c.alertas.inserir(
            Alerta("a1", ana, "BTCUSDT", "preco", {"nivel": 1, "sentido": "acima"}, True, 0)
        )
        await c.alertas.inserir(
            Alerta("s1", bia, "BTCUSDT", "situacao", {"variacao": None}, False, 0)
        )
        await c.bot.tratar(msg(5, "/status"))
        assert "Alertas ativos: 1" in c.textos(5)[0] and "Vence em" in c.textos(5)[0]
        c.limpar()
        await c.bot.tratar(msg(5, "/alertas"))
        assert "BTCUSDT" in c.textos(5)[0]
        await c.bot.tratar(cb(5, "al:a1"))
        assert not (await c.alertas.obter(ana, "a1")).ativo  # type: ignore[union-attr]
        # plano sem modo avançado não liga alerta de situação
        await c.bot.tratar(cb(6, "al:s1"))
        assert not (await c.alertas.obter(bia, "s1")).ativo  # type: ignore[union-attr]
        # alerta de outro usuário não é tocado
        await c.bot.tratar(cb(6, "al:a1"))
        assert not (await c.alertas.obter(ana, "a1")).ativo  # type: ignore[union-attr]
        await c.bot.tratar(msg(5, "/parar"))
        assert (await c.repo.vinculo_por_usuario(ana)).pausado  # type: ignore[union-attr]
        await c.bot.tratar(cb(5, "p:retomar"))
        assert not (await c.repo.vinculo_por_usuario(ana)).pausado  # type: ignore[union-attr]

    asyncio.run(caso())


def test_preferencias_silencio_e_desvincular() -> None:
    async def caso() -> None:
        c = await cena()
        ana, _ = await usuarios(c)
        await c.vincular(ana, 5)
        await c.bot.tratar(cb(5, "t:sinais"))
        await c.bot.tratar(cb(5, "s:on"))
        v = await c.repo.vinculo_por_usuario(ana)
        assert v is not None and v.tipos["sinais"] is False and v.silencio == (22, 7)
        await c.bot.tratar(cb(5, "t:inexistente"))
        await c.bot.tratar(msg(5, "/desvincular"))
        assert await c.repo.vinculo_por_usuario(ana) is not None  # pede confirmação
        await c.bot.tratar(cb(5, "d:sim"))
        assert await c.repo.vinculo_por_usuario(ana) is None

    asyncio.run(caso())


def test_sinais_mostra_esperar_com_motivo_e_so_publicos() -> None:
    async def caso() -> None:
        c = await cena()
        ana, bia = await usuarios(c)
        await c.vincular(ana, 5)
        await c.vincular(bia, 6)
        await inserir_sinal(
            c, "sombra", exp=__import__("sinais.core.dominio", fromlist=["x"]).Expiracao.M15
        )
        await c.bot.tratar(msg(5, "/sinais"))
        t = c.textos(5)[0]
        assert "ESPERAR - Nenhum modelo validado" in t and "COMPRA" not in t
        c.limpar()
        await inserir_sinal(c, "publico", decisao=c.agora - 1000)
        await c.bot.tratar(msg(5, "/sinais"))
        assert "5m: <b>COMPRA</b>" in c.textos(5)[0]
        await c.bot.tratar(msg(6, "/sinais"))  # plano só BTC e 1m/5m
        assert "ETHUSDT" not in c.textos(6)[0] and "15m" not in c.textos(6)[0]

    asyncio.run(caso())


def test_limite_de_comandos_por_minuto() -> None:
    async def caso() -> None:
        c = await cena()
        ret = [await c.bot.tratar(msg(5, "/ajuda")) for _ in range(25)]
        assert ret.count("ajuda") == 20 and ret.count("limitado") == 5
        assert sum("Muitos comandos" in t for t in c.textos(5)) == 1

    asyncio.run(caso())


def test_updates_gravados_sao_tratados() -> None:
    async def caso() -> None:
        c = await cena()
        res = [await c.bot.tratar(u) for u in gravado("get_updates")["result"]]
        assert res[0] == "start" and res[1] is None  # callback sem vínculo só orienta

    asyncio.run(caso())
