# ruff: noqa: E501
"""Configuração do Telegram (variáveis ``SINAIS_TELEGRAM_*``). Sem token, o serviço fica desligado."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

from sinais.core.config import ErroConfiguracao


@dataclass(frozen=True, slots=True)
class ConfiguracaoTelegram:
    token: str = ""
    canal_id: str | None = None
    admin_chat_id: int | None = None
    webhook_url: str | None = None
    webhook_segredo: str | None = None
    api_url: str = "https://api.telegram.org"

    def __repr__(self) -> str:  # nunca vaza o token em logs
        return "ConfiguracaoTelegram(...)"

    @property
    def modo(self) -> str:
        return "webhook" if self.webhook_url else "polling"


def carregar_configuracao_telegram(
    env: Mapping[str, str] | None = None,
) -> ConfiguracaoTelegram | None:
    """``None`` quando ``SINAIS_TELEGRAM_TOKEN`` não está definido (serviço desligado)."""
    fonte = os.environ if env is None else env
    token = (fonte.get("SINAIS_TELEGRAM_TOKEN") or "").strip()
    if not token:
        return None
    admin = (fonte.get("SINAIS_TELEGRAM_ADMIN_CHAT_ID") or "").strip()
    try:
        admin_id = int(admin) if admin else None
    except ValueError:
        raise ErroConfiguracao(
            "configuração inválida: SINAIS_TELEGRAM_ADMIN_CHAT_ID (valor inválido)"
        ) from None
    url = (fonte.get("SINAIS_TELEGRAM_WEBHOOK_URL") or "").strip() or None
    segredo = (fonte.get("SINAIS_TELEGRAM_WEBHOOK_SEGREDO") or "").strip() or None
    if url and (not url.startswith("https://") or not segredo):
        raise ErroConfiguracao(
            "configuração inválida: SINAIS_TELEGRAM_WEBHOOK_URL (https e "
            "SINAIS_TELEGRAM_WEBHOOK_SEGREDO obrigatórios)"
        )
    return ConfiguracaoTelegram(
        token=token,
        canal_id=(fonte.get("SINAIS_TELEGRAM_CANAL_ID") or "").strip() or None,
        admin_chat_id=admin_id,
        webhook_url=url,
        webhook_segredo=segredo,
        api_url=fonte.get("SINAIS_TELEGRAM_API_URL", "https://api.telegram.org").rstrip("/"),
    )
