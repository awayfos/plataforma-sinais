"""Livro de ofertas ao vivo (Fase 18): ``depth20@100ms`` do spot → Pub/Sub ``livro:{SIMBOLO}``.

Payload JSON (versão 1): ``{"versao": "1", "simbolo": "ETHUSDT", "t": 1795597200123,
"bids": [["preco", "qtd"], ...], "asks": [...]}`` com no máximo 20 níveis por lado, ``bids`` do
maior para o menor preço e ``asks`` do menor para o maior; ``t`` é o instante local de recebimento
(o stream parcial de profundidade não traz horário do evento). Publicação com no máximo uma
mensagem por símbolo a cada 250 ms (``Estrangulador``): a mais recente vence, nunca uma velha.
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Sequence
from decimal import Decimal, InvalidOperation
from typing import Any

from sinais.core.tempo import InstanteMs, Relogio
from sinais.logs import obter_logger

_log = obter_logger(__name__)

NIVEIS = 20
INTERVALO_MS = 250
VERSAO = "1"


class ErroLivro(ValueError):
    """Mensagem de profundidade fora do formato."""


def canal_livro(simbolo: str) -> str:
    return f"livro:{simbolo}"


def _lado(niveis: Any, decrescente: bool) -> list[list[str]]:
    if not isinstance(niveis, list):
        raise ErroLivro("lado do livro não é lista")
    saida: list[list[str]] = []
    for n in niveis[:NIVEIS]:
        try:
            preco, qtd = Decimal(str(n[0])), Decimal(str(n[1]))
        except (TypeError, IndexError, InvalidOperation):
            raise ErroLivro("nível inválido") from None
        if not (preco.is_finite() and qtd.is_finite()) or preco <= 0 or qtd < 0:
            raise ErroLivro("nível fora da faixa")
        saida.append([str(n[0]), str(n[1])])
    precos = [Decimal(p) for p, _ in saida]
    if precos != sorted(precos, reverse=decrescente):
        raise ErroLivro("níveis fora de ordem")
    return saida


def de_depth(texto: str) -> tuple[str, list[list[str]], list[list[str]]] | None:
    """Mensagem do stream combinado ``<simbolo>@depth20@100ms`` → (símbolo, bids, asks).
    Outros streams → ``None``. Livro cruzado (melhor compra ≥ melhor venda) é inválido."""
    try:
        msg = json.loads(texto)
    except ValueError:
        raise ErroLivro("JSON inválido") from None
    if not isinstance(msg, dict) or not isinstance(msg.get("stream"), str):
        raise ErroLivro("mensagem sem stream")
    nome, _, tipo = msg["stream"].partition("@")
    if not tipo.startswith("depth"):
        return None
    dados = msg.get("data")
    if not isinstance(dados, dict):
        raise ErroLivro("mensagem sem dados")
    bids, asks = _lado(dados.get("bids"), True), _lado(dados.get("asks"), False)
    if bids and asks and Decimal(bids[0][0]) >= Decimal(asks[0][0]):
        raise ErroLivro("livro cruzado")
    return nome.upper(), bids, asks


def para_payload(simbolo: str, t: InstanteMs, bids: list[list[str]], asks: list[list[str]]) -> str:
    return json.dumps(
        {"versao": VERSAO, "simbolo": simbolo, "t": t, "bids": bids, "asks": asks},
        separators=(",", ":"),
    )


class Estrangulador:
    """No máximo uma passagem por símbolo a cada ``intervalo_ms``."""

    def __init__(self, intervalo_ms: int = INTERVALO_MS) -> None:
        self._intervalo = intervalo_ms
        self._ultimo: dict[str, InstanteMs] = {}

    def permite(self, simbolo: str, agora: InstanteMs) -> bool:
        antes = self._ultimo.get(simbolo)
        if antes is not None and 0 <= agora - antes < self._intervalo:
            return False
        self._ultimo[simbolo] = agora
        return True


class PublicadorLivro:
    """Lê as mensagens de profundidade e publica o livro (20 níveis, ≤ 1 por 250 ms/símbolo)."""

    def __init__(
        self,
        simbolos: Sequence[str],
        publicar: Callable[[str, str], Awaitable[None]],
        relogio: Relogio,
        estrangulador: Estrangulador | None = None,
    ) -> None:
        self._simbolos = set(simbolos)
        self._publicar = publicar
        self._relogio = relogio
        self._estrangulador = estrangulador or Estrangulador()
        self.descartadas = 0
        self.publicadas = 0

    async def ao_mensagem(self, texto: str) -> None:
        try:
            lido = de_depth(texto)
        except ErroLivro as erro:
            self.descartadas += 1
            _log.warning("livro_vivo.mensagem_invalida", extra={"campos": {"erro": str(erro)}})
            return
        if lido is None or lido[0] not in self._simbolos:
            return
        simbolo, bids, asks = lido
        agora = self._relogio.agora_ms()
        if not self._estrangulador.permite(simbolo, agora):
            return
        await self._publicar(canal_livro(simbolo), para_payload(simbolo, agora, bids, asks))
        self.publicadas += 1


def nomes_streams_livro(simbolos: Sequence[str]) -> list[str]:
    return [f"{s.lower()}@depth20@100ms" for s in simbolos]
