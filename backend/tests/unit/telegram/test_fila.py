import asyncio

import httpx

from sinais.telegram.cliente import ClienteTelegram
from sinais.telegram.fila import (
    LIMITE_GLOBAL_POR_S,
    MAX_TENTATIVAS,
    FilaMemoria,
    Item,
    Remetente,
    backoff_ms,
)

from .apoio import gravado

T = 1_800_000_000_000


def remetente(respostas: list[tuple[int, object]] | None = None):  # type: ignore[no-untyped-def]
    enviados: list[dict] = []  # type: ignore[type-arg]
    fila = FilaMemoria()
    fila_resp = list(respostas or [])
    bloqueados: list[int] = []

    def tratar(req: httpx.Request) -> httpx.Response:
        import json

        enviados.append(json.loads(req.content))
        if fila_resp:
            status, corpo = fila_resp.pop(0)
            return httpx.Response(status, json=corpo)
        return httpx.Response(200, json=gravado("send_message_ok"))

    async def bloquear(chat: int) -> None:
        bloqueados.append(chat)

    cli = ClienteTelegram("1:x", httpx.AsyncClient(transport=httpx.MockTransport(tratar)))
    return Remetente(fila, cli, bloquear), fila, enviados, bloqueados


def test_um_por_segundo_por_chat() -> None:
    async def caso() -> None:
        r, fila, enviados, _ = remetente()
        for i in range(3):
            await fila.empurrar(Item(1, f"m{i}"), T)
        assert await r.rodada(T) == 1
        assert await r.rodada(T + 500) == 0  # mesmo chat, menos de 1 s
        assert await r.rodada(T + 1000) == 1
        assert [e["text"] for e in enviados] == ["m0", "m1"]

    asyncio.run(caso())


def test_limite_global_por_segundo() -> None:
    async def caso() -> None:
        r, fila, enviados, _ = remetente()
        for chat in range(LIMITE_GLOBAL_POR_S + 10):
            await fila.empurrar(Item(chat, "x"), T)
        assert await r.rodada(T) == LIMITE_GLOBAL_POR_S
        assert len(enviados) == LIMITE_GLOBAL_POR_S
        assert await fila.tamanho() == 10
        # o resto fica para o próximo segundo
        assert await r.rodada(T + 1000) == 10

    asyncio.run(caso())


def test_429_pausa_tudo_pelo_retry_after_e_reenfileira() -> None:
    async def caso() -> None:
        r, fila, _, _ = remetente([(429, gravado("send_message_429"))])
        await fila.empurrar(Item(1, "a"), T)
        await fila.empurrar(Item(2, "b"), T)
        assert await r.rodada(T) == 0
        assert await fila.pausado_ate() == T + 7000
        assert await r.rodada(T + 3000) == 0  # em pausa
        assert await r.rodada(T + 7000) == 2

    asyncio.run(caso())


def test_403_descarta_e_avisa_para_desvincular() -> None:
    async def caso() -> None:
        r, fila, _, bloqueados = remetente([(403, gravado("send_message_403"))])
        await fila.empurrar(Item(77, "a"), T)
        await r.rodada(T)
        assert bloqueados == [77] and await fila.tamanho() == 0
        assert fila.mortas[0][1].startswith("403")

    asyncio.run(caso())


def test_400_de_formato_descarta_sem_desvincular() -> None:
    async def caso() -> None:
        r, fila, _, bloqueados = remetente([(400, gravado("send_message_400"))])
        await fila.empurrar(Item(77, "a"), T)
        await r.rodada(T)
        assert bloqueados == [] and len(fila.mortas) == 1

    asyncio.run(caso())


def test_erro_5xx_tem_backoff_exponencial_e_desiste() -> None:
    async def caso() -> None:
        erro = {"ok": False, "error_code": 502, "description": "Bad Gateway"}
        r, fila, _, _ = remetente([(502, erro)] * MAX_TENTATIVAS)
        await fila.empurrar(Item(1, "a"), T)
        agora = T
        for n in range(1, MAX_TENTATIVAS):
            await r.rodada(agora)
            assert fila.itens[0][0] == agora + backoff_ms(n)
            agora = fila.itens[0][0]
        await r.rodada(agora)
        assert await fila.tamanho() == 0 and "desistiu" in fila.mortas[0][1]
        assert backoff_ms(20) == 300_000

    asyncio.run(caso())
