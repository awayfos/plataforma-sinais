"""Ligação de I/O do Telegram para a API (PostgreSQL e Redis)."""

from __future__ import annotations

import json
import os
from typing import Any

from sinais.core.tempo import RelogioSistema
from sinais.persistencia.limites_redis import ContadorRedis
from sinais.persistencia.repositorio_telegram_pg import RepositorioTelegramPg
from sinais.telegram.fila import FilaRedis
from sinais.telegram.servico_api import CHAVE_STATUS, CHAVE_UPDATES, ServicoTelegramApi


def montar_telegram_api(engine: Any, redis: Any) -> ServicoTelegramApi:  # pragma: no cover - I/O
    async def ler_status() -> dict[str, Any] | None:
        bruto = await redis.get(CHAVE_STATUS)
        return None if bruto is None else dict(json.loads(bruto))

    async def empurrar(corpo: str) -> None:
        await redis.rpush(CHAVE_UPDATES, corpo)
        await redis.ltrim(CHAVE_UPDATES, -1000, -1)

    return ServicoTelegramApi(
        RepositorioTelegramPg(engine),
        ler_status,
        RelogioSistema().agora_ms,
        ContadorRedis(redis).incrementar,
        FilaRedis(redis),
        usuario_bot=os.environ.get("SINAIS_TELEGRAM_BOT_USERNAME") or None,
        webhook_segredo=os.environ.get("SINAIS_TELEGRAM_WEBHOOK_SEGREDO") or None,
        empurrar_update=empurrar,
    )
