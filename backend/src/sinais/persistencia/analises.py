"""Última análise ao vivo por símbolo (JSON da ``Analise`` do contrato)."""

from __future__ import annotations

from typing import Any, Protocol

CHAVE = "analise:ultima:{simbolo}"
CHAVE_SITUACOES = "situacoes:ultima:{simbolo}"


class ArmazemAnalises(Protocol):
    async def salvar(self, simbolo: str, analise_json: str) -> None: ...

    async def obter(self, simbolo: str) -> str | None: ...


class ArmazemAnalisesMemoria:
    def __init__(self) -> None:
        self._dados: dict[str, str] = {}

    async def salvar(self, simbolo: str, analise_json: str) -> None:
        self._dados[simbolo] = analise_json

    async def obter(self, simbolo: str) -> str | None:
        return self._dados.get(simbolo)


class ArmazemAnalisesRedis:  # pragma: no cover - testado na integração
    def __init__(self, redis: Any, chave: str = CHAVE) -> None:
        self._redis = redis
        self._chave = chave

    async def salvar(self, simbolo: str, analise_json: str) -> None:
        await self._redis.set(self._chave.format(simbolo=simbolo), analise_json)

    async def obter(self, simbolo: str) -> str | None:
        valor = await self._redis.get(self._chave.format(simbolo=simbolo))
        if valor is None:
            return None
        return valor.decode() if isinstance(valor, bytes) else str(valor)
