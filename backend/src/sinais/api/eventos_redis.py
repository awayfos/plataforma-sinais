"""Leitura do Redis Streams para o fan-out do WebSocket (uma leitura por processo da API)."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine, Sequence
from typing import Any

from sinais.api.livro_ws import INTERVALO_ENVIO_MS, EstadoLivro
from sinais.api.servicos import Servicos
from sinais.api.sinais_ao_vivo import BuscaCampeao
from sinais.api.velas import GestorVelas
from sinais.api.ws_canais import Distribuidor, traduzir_evento
from sinais.dados.negocios import ErroNegocio, de_payload
from sinais.eventos.contratos import STREAM_ANALISE_ATUALIZADA, STREAM_CANDLE_FECHADO
from sinais.eventos.ticks_recentes import ler_recentes
from sinais.logs import obter_logger

_log = obter_logger(__name__)


def distribuir_resposta(
    resposta: Sequence[tuple[str, Sequence[tuple[str, Any]]]] | None,
    ultimos: dict[str, str],
    distribuidor: Distribuidor,
    campeao: BuscaCampeao | None,
) -> int:
    """Entrega cada entrada de um XREAD; uma entrada ruim é registrada e pulada, nunca
    derruba as outras. Devolve quantas mensagens saíram para os canais."""
    entregues = 0
    for stream, entradas in resposta or []:
        for id_, campos in entradas:
            ultimos[stream] = id_
            try:
                for canal, dados in traduzir_evento(stream, campos, campeao):
                    distribuidor.publicar(canal, dados)
                    entregues += 1
            except Exception as erro:
                _log.error(
                    "api.evento_invalido",
                    extra={"campos": {"stream": stream, "id": id_, "erro": type(erro).__name__}},
                )
    return entregues


async def _ultimo_id(redis: Any, stream: str) -> str:
    """ID da última entrada do stream (``0-0`` se vazio): ponto fixo a partir do qual ler."""
    entradas = await redis.xrevrange(stream, count=1)
    return str(entradas[0][0]) if entradas else "0-0"


class FonteRedis:
    """XREAD contínuo dos streams do fan-out.

    O ponto de leitura é um ID concreto, resolvido uma única vez e guardado entre reinícios da
    supervisão. Com ``$`` a cada chamada, tudo o que entrasse no stream entre uma resposta
    (inclusive a que estoura o ``block``) e o próximo XREAD era perdido. ``pronta`` é sinalizada
    quando o ponto de leitura está fixado: a partir daí nenhum evento publicado se perde."""

    def __init__(self, redis: Any, bloqueio_ms: int = 5000) -> None:
        self._redis = redis
        self._bloqueio_ms = bloqueio_ms
        self._ultimos: dict[str, str] = {}
        self.pronta = asyncio.Event()

    async def _fixar_ponto_de_leitura(self) -> None:
        for stream in (STREAM_CANDLE_FECHADO, STREAM_ANALISE_ATUALIZADA):
            if stream not in self._ultimos:
                self._ultimos[stream] = await _ultimo_id(self._redis, stream)
        self.pronta.set()

    async def __call__(self, s: Servicos) -> None:  # pragma: no cover - CI
        while True:
            try:
                await self._fixar_ponto_de_leitura()
                resposta = await self._redis.xread(
                    self._ultimos, count=500, block=self._bloqueio_ms
                )
            except asyncio.CancelledError:
                raise
            except Exception as erro:
                _log.error("api.eventos_falhou", extra={"campos": {"erro": repr(erro)}})
                await asyncio.sleep(1)
                continue
            distribuir_resposta(resposta, self._ultimos, s.distribuidor, s.campeao)
            if s.velas is not None:
                for stream, entradas in resposta or []:
                    if stream != STREAM_CANDLE_FECHADO:
                        continue
                    for _, campos in entradas:
                        try:
                            await s.velas.ao_fechado(campos)
                        except Exception as erro:
                            _log.error(
                                "api.vela_fechamento_falhou",
                                extra={"campos": {"erro": type(erro).__name__}},
                            )


def fonte_redis(redis: Any, bloqueio_ms: int = 5000) -> FonteRedis:
    return FonteRedis(redis, bloqueio_ms)


async def reproduzir_recentes(
    redis: Any, velas: GestorVelas, livro: EstadoLivro | None = None
) -> int:
    """Relê ``ticks.recentes:{SIMBOLO}`` (minuto atual e anterior) e entrega à vela. Devolve
    quantos negócios foram lidos; repetidos são descartados pela própria vela (id)."""
    lidos = 0
    for simbolo in velas.simbolos:
        try:
            textos = await ler_recentes(redis, simbolo)
        except Exception as erro:
            _log.error(
                "api.ticks_recentes_falhou",
                extra={"campos": {"simbolo": simbolo, "erro": type(erro).__name__}},
            )
            continue
        for texto in textos:
            try:
                s, n = de_payload(texto)
            except ErroNegocio:
                continue
            velas.ao_negocio(s, n)
            if livro is not None:
                livro.adicionar_negocio(s, n)
            lidos += 1
    return lidos


class FonteTicks:
    """Assina ``ticks:*`` no Pub/Sub e entrega cada negócio à vela em formação.

    A cada confirmação de assinatura (subida da API, reconexão do Pub/Sub ou reinício pela
    supervisão) relê os negócios recentes guardados pelo processo de ticks antes de seguir ao
    vivo: o que foi publicado enquanto ninguém ouvia não se perde. ``pronta`` é sinalizada na
    primeira confirmação do servidor: o que for publicado depois dela chega."""

    def __init__(self, redis: Any, velas: GestorVelas, livro: EstadoLivro | None = None) -> None:
        self._redis = redis
        self._velas = velas
        self._livro = livro
        self.pronta = asyncio.Event()

    async def __call__(self) -> None:
        pubsub = self._redis.pubsub()
        await pubsub.psubscribe("ticks:*")
        try:
            async for msg in pubsub.listen():
                tipo = msg.get("type")
                if tipo == "psubscribe":
                    self.pronta.set()
                    lidos = await reproduzir_recentes(self._redis, self._velas, self._livro)
                    _log.info("api.ticks_ressincronizados", extra={"campos": {"n": lidos}})
                    continue
                if tipo != "pmessage":
                    continue
                try:
                    simbolo, n = de_payload(msg["data"])
                except ErroNegocio as erro:
                    _log.error("api.tick_invalido", extra={"campos": {"erro": str(erro)}})
                    continue
                self._velas.ao_negocio(simbolo, n)
                if self._livro is not None:
                    self._livro.adicionar_negocio(simbolo, n)
        finally:
            await pubsub.aclose()


def fonte_ticks(redis: Any, velas: GestorVelas, livro: EstadoLivro | None = None) -> FonteTicks:
    return FonteTicks(redis, velas, livro)


def fonte_livro(
    redis: Any, livro: EstadoLivro, distribuidor: Distribuidor
) -> Callable[[], Coroutine[Any, Any, None]]:  # pragma: no cover - CI
    """Assina ``livro:*`` (publicado a cada 250 ms pelo processo do livro) e entrega aos canais."""

    async def ouvir() -> None:
        pubsub = redis.pubsub()
        await pubsub.psubscribe("livro:*")
        try:
            async for msg in pubsub.listen():
                if msg.get("type") != "pmessage":
                    continue
                lido = livro.definir_livro(msg["data"])
                if lido is None:
                    _log.error("api.livro_invalido")
                    continue
                distribuidor.publicar(f"livro:{lido[0]}", lido[1])
        finally:
            await pubsub.aclose()

    return ouvir


async def enviar_negocios_uma_vez(livro: EstadoLivro, distribuidor: Distribuidor) -> int:
    """Entrega aos canais ``negocios:SIMB`` o que chegou desde o último envio (em lote)."""
    n = 0
    for simbolo, lista in livro.descarregar().items():
        n += distribuidor.publicar(f"negocios:{simbolo}", lista)
    return n


def fonte_negocios(
    livro: EstadoLivro, distribuidor: Distribuidor
) -> Callable[[], Coroutine[Any, Any, None]]:  # pragma: no cover - laço
    async def laco() -> None:
        while True:
            await asyncio.sleep(INTERVALO_ENVIO_MS / 1000)
            await enviar_negocios_uma_vez(livro, distribuidor)

    return laco
