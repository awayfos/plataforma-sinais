"""Feed de pensamentos num stream do Redis com tamanho limitado (``ia.pensamentos``)."""

from __future__ import annotations

import json
from typing import Any

STREAM = "ia.pensamentos"
MAXIMO = 5000


class FeedRedis:  # pragma: no cover - testado na integração
    def __init__(self, redis: Any) -> None:
        self._redis = redis

    async def publicar(self, pensamento: dict[str, Any]) -> None:
        await self._redis.xadd(
            STREAM,
            {"p": json.dumps(pensamento, ensure_ascii=False)},
            maxlen=MAXIMO,
            approximate=True,
        )

    async def recentes(self, n: int, simbolo: str | None = None) -> list[dict[str, Any]]:
        saida: list[dict[str, Any]] = []
        for _, campos in await self._redis.xrevrange(STREAM, count=MAXIMO if simbolo else n):
            p = json.loads(campos["p"])
            if simbolo in (None, p["simbolo"]):
                saida.append(p)
                if len(saida) >= n:
                    break
        return saida
