"""Estado em memória dos canais ``livro:SIMB`` e ``negocios:SIMB`` na API (Fase 18).

- ``livro``: o último payload recebido do Pub/Sub, entregue como foto a quem assina e reenviado
  a todos os assinantes (o publicador já limita a 250 ms).
- ``negocios``: os últimos ``MAX_RECENTES`` aggTrades por símbolo (foto = lista) e um acumulador
  que o laço de envio esvazia a cada 250 ms, para não mandar um frame por negócio.

Formato dos negócios: ``{"id": 42, "t": ms, "p": "preco", "q": "qtd", "lado": "compra"|"venda"}``;
``lado`` é o do AGRESSOR (``maker`` verdadeiro = comprador era o maker = agressor vendeu).
"""

from __future__ import annotations

import json
from collections import deque
from typing import Any

from sinais.dados.modelos import decimal_texto
from sinais.dados.vela_formacao import Negocio

MAX_RECENTES = 50
INTERVALO_ENVIO_MS = 250


def negocio_json(n: Negocio) -> dict[str, Any]:
    return {
        "id": n.id,
        "t": n.t,
        "p": decimal_texto(n.preco),
        "q": decimal_texto(n.qtd),
        "lado": "venda" if n.comprador_maker else "compra",
    }


class EstadoLivro:
    def __init__(self, simbolos: tuple[str, ...] = ()) -> None:
        self._livros: dict[str, dict[str, Any]] = {}
        self._recentes: dict[str, deque[dict[str, Any]]] = {
            s: deque(maxlen=MAX_RECENTES) for s in simbolos
        }
        self._novos: dict[str, list[dict[str, Any]]] = {}
        self._ids: dict[str, int] = {}

    def definir_livro(self, texto: str) -> tuple[str, dict[str, Any]] | None:
        try:
            d = json.loads(texto)
            simbolo = d["simbolo"]
            livro = {"t": d["t"], "bids": d["bids"], "asks": d["asks"]}
        except (ValueError, KeyError, TypeError):
            return None
        if not isinstance(simbolo, str):
            return None
        self._livros[simbolo] = livro
        return simbolo, livro

    def livro(self, simbolo: str) -> dict[str, Any] | None:
        return self._livros.get(simbolo)

    def adicionar_negocio(self, simbolo: str, n: Negocio) -> None:
        """Repetidos (mesmo id ou anterior ao último) são descartados: a ressincronização do
        processo de ticks republica negócios já vistos."""
        if simbolo not in self._recentes or n.id <= self._ids.get(simbolo, -1):
            return
        self._ids[simbolo] = n.id
        item = negocio_json(n)
        self._recentes[simbolo].append(item)
        self._novos.setdefault(simbolo, []).append(item)

    def recentes(self, simbolo: str) -> list[dict[str, Any]]:
        return list(self._recentes.get(simbolo, ()))

    def descarregar(self) -> dict[str, list[dict[str, Any]]]:
        """Os negócios novos por símbolo desde a última chamada (no máximo ``MAX_RECENTES``)."""
        novos, self._novos = self._novos, {}
        return {s: lista[-MAX_RECENTES:] for s, lista in novos.items() if lista}
