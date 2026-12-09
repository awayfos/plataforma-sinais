"""Fila de saída com limites do Telegram (≈30 msg/s no total, 1 msg/s por chat) e backoff.

A fila vive no Redis (``FilaRedis``); os testes usam ``FilaMemoria``. Entrega "no máximo uma vez":
o item sai da fila antes do envio, para nunca duplicar mensagem se o processo cair.
"""

from __future__ import annotations

import json
import secrets
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol

from sinais.logs import obter_logger
from sinais.telegram.cliente import ClienteTelegram, ErroRede, ErroTelegram

_log = obter_logger(__name__)
LIMITE_GLOBAL_POR_S = 25  # margem sobre os ~30/s do Telegram
MAX_TENTATIVAS = 6
MAX_429 = 20  # mesma mensagem barrada pelo limite do Telegram: desiste depois disso
CHAVE_FILA = "telegram:fila"
CHAVE_MORTAS = "telegram:mortas"
CHAVE_PAUSA = "telegram:pausa"

type Teclado = list[list[dict[str, str]]]


@dataclass(slots=True)
class Item:
    chat_id: int | str
    texto: str
    teclado: Teclado | None = None
    tentativas: int = 0
    # Mensagens de usuário levam dono e tipo: o envio reconfere vínculo, conta e preferência.
    usuario_id: int | None = None
    tipo: str | None = None
    limitacoes: int = 0
    id: str = field(default_factory=lambda: secrets.token_hex(6))

    def serializar(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    @staticmethod
    def ler(texto: str) -> Item:
        return Item(**json.loads(texto))


class Fila(Protocol):
    async def empurrar(self, item: Item, quando_ms: int) -> None: ...

    async def retirar(self, agora_ms: int, limite: int) -> list[Item]: ...

    async def reservar_chat(self, chat_id: int | str, agora_ms: int) -> bool: ...

    async def reservar_global(self, agora_ms: int) -> bool: ...

    async def pausar(self, ate_ms: int) -> None: ...

    async def pausado_ate(self) -> int: ...

    async def morta(self, item: Item, motivo: str) -> None: ...

    async def contar_entrada(self, chat_id: int, janela_s: int) -> int: ...

    async def tamanho(self) -> int: ...


class FilaMemoria:
    def __init__(self) -> None:
        self.itens: list[tuple[int, Item]] = []
        self.mortas: list[tuple[Item, str]] = []
        self._chat: dict[str, int] = {}
        self._global: dict[int, int] = {}
        self._pausa = 0
        self._entradas: dict[int, int] = {}

    async def empurrar(self, item: Item, quando_ms: int) -> None:
        self.itens.append((quando_ms, item))

    async def retirar(self, agora_ms: int, limite: int) -> list[Item]:
        devidos = sorted((x for x in self.itens if x[0] <= agora_ms), key=lambda x: x[0])[:limite]
        for x in devidos:
            self.itens.remove(x)
        return [i for _, i in devidos]

    async def reservar_chat(self, chat_id: int | str, agora_ms: int) -> bool:
        if self._chat.get(str(chat_id), 0) > agora_ms:
            return False
        self._chat[str(chat_id)] = agora_ms + 1000
        return True

    async def reservar_global(self, agora_ms: int) -> bool:
        s = agora_ms // 1000
        self._global[s] = self._global.get(s, 0) + 1
        return self._global[s] <= LIMITE_GLOBAL_POR_S

    async def pausar(self, ate_ms: int) -> None:
        self._pausa = max(self._pausa, ate_ms)

    async def pausado_ate(self) -> int:
        return self._pausa

    async def morta(self, item: Item, motivo: str) -> None:
        self.mortas.append((item, motivo))

    async def contar_entrada(self, chat_id: int, janela_s: int) -> int:
        self._entradas[chat_id] = self._entradas.get(chat_id, 0) + 1
        return self._entradas[chat_id]

    async def tamanho(self) -> int:
        return len(self.itens)


class FilaRedis:  # pragma: no cover - testada na integração (Redis real)
    def __init__(self, redis: Any) -> None:
        self._r = redis

    async def empurrar(self, item: Item, quando_ms: int) -> None:
        await self._r.zadd(CHAVE_FILA, {item.serializar(): quando_ms})

    async def retirar(self, agora_ms: int, limite: int) -> list[Item]:
        brutos = await self._r.zrangebyscore(CHAVE_FILA, 0, agora_ms, start=0, num=limite)
        itens = []
        for b in brutos:
            if await self._r.zrem(CHAVE_FILA, b):  # quem remove, possui
                itens.append(Item.ler(b if isinstance(b, str) else b.decode()))
        return itens

    async def reservar_chat(self, chat_id: int | str, agora_ms: int) -> bool:
        return bool(await self._r.set(f"telegram:chat:{chat_id}", "1", nx=True, px=1000))

    async def reservar_global(self, agora_ms: int) -> bool:
        chave = f"telegram:global:{agora_ms // 1000}"
        n = await self._r.incr(chave)
        await self._r.pexpire(chave, 2000)
        return bool(n <= LIMITE_GLOBAL_POR_S)

    async def pausar(self, ate_ms: int) -> None:
        await self._r.set(CHAVE_PAUSA, str(ate_ms), px=3_600_000)

    async def pausado_ate(self) -> int:
        v = await self._r.get(CHAVE_PAUSA)
        return int(v) if v else 0

    async def morta(self, item: Item, motivo: str) -> None:
        await self._r.lpush(CHAVE_MORTAS, json.dumps({"item": asdict(item), "motivo": motivo}))
        await self._r.ltrim(CHAVE_MORTAS, 0, 199)

    async def contar_entrada(self, chat_id: int, janela_s: int) -> int:
        chave = f"telegram:entrada:{chat_id}"
        n = await self._r.incr(chave)
        if n == 1:
            await self._r.expire(chave, janela_s)
        return int(n)

    async def tamanho(self) -> int:
        return int(await self._r.zcard(CHAVE_FILA))


def backoff_ms(tentativas: int) -> int:
    return int(min(2**tentativas, 300) * 1000)


type AoBloquear = Callable[[int], Awaitable[None]]
type Conferencia = Callable[[Item], Awaitable[bool]]


class Remetente:
    def __init__(
        self,
        fila: Fila,
        cliente: ClienteTelegram,
        ao_bloquear: AoBloquear | None = None,
        conferir: Conferencia | None = None,
    ) -> None:
        self._fila, self._cli, self._bloq, self._conferir = fila, cliente, ao_bloquear, conferir

    async def rodada(self, agora_ms: int) -> int:
        """Envia o que está devido respeitando os limites; devolve quantas mensagens saíram."""
        if await self._fila.pausado_ate() > agora_ms:
            return 0
        enviados = 0
        itens = await self._fila.retirar(agora_ms, LIMITE_GLOBAL_POR_S)
        for i, item in enumerate(itens):
            if not await self._fila.reservar_global(agora_ms):
                for resto in itens[i:]:
                    await self._fila.empurrar(resto, agora_ms + 1000 - agora_ms % 1000)
                break
            if not await self._fila.reservar_chat(item.chat_id, agora_ms):
                await self._fila.empurrar(item, agora_ms + 1000)
                continue
            if self._conferir is not None and not await self._conferir(item):
                await self._fila.morta(item, "descartada: vínculo, conta ou preferência mudou")
                continue
            if await self._enviar(item, agora_ms):
                enviados += 1
            if await self._fila.pausado_ate() > agora_ms:  # 429: o resto espera a pausa
                for resto in itens[i + 1 :]:
                    await self._fila.empurrar(resto, agora_ms)
                break
        return enviados

    async def _enviar(self, item: Item, agora_ms: int) -> bool:
        try:
            await self._cli.enviar(item.chat_id, item.texto, item.teclado)
            return True
        except ErroTelegram as e:
            if e.codigo == 429:
                espera = (e.retry_apos or 1) * 1000
                await self._fila.pausar(agora_ms + espera)
                item.limitacoes += 1
                if item.limitacoes >= MAX_429:
                    _log.error("telegram.429_desistiu", extra={"campos": {"item": item.id}})
                    await self._fila.morta(item, "desistiu: 429 repetido")
                else:
                    await self._fila.empurrar(item, agora_ms + espera)
            elif e.codigo in (400, 403, 404):
                _log.warning("telegram.envio_recusado", extra={"campos": {"codigo": e.codigo}})
                await self._fila.morta(item, f"{e.codigo} {e.descricao}")
                if e.codigo in (403, 404) or "chat not found" in e.descricao:
                    if self._bloq is not None and isinstance(item.chat_id, int):
                        await self._bloq(item.chat_id)
            else:
                await self._tentar_de_novo(item, agora_ms, f"{e.codigo}")
        except ErroRede as e:
            await self._tentar_de_novo(item, agora_ms, str(e))
        return False

    async def _tentar_de_novo(self, item: Item, agora_ms: int, motivo: str) -> None:
        item.tentativas += 1
        if item.tentativas >= MAX_TENTATIVAS:
            await self._fila.morta(item, f"desistiu: {motivo}")
            return
        await self._fila.empurrar(item, agora_ms + backoff_ms(item.tentativas))
