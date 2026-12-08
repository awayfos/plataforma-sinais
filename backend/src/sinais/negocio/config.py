"""Configuração do negócio (variáveis ``SINAIS_*``). Erros nunca citam valores."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

from sinais.core.config import ErroConfiguracao
from sinais.negocio.email import EnviadorEmail, carregar_enviador


@dataclass(frozen=True, slots=True)
class ConfiguracaoNegocio:
    url_publica: str
    mp_access_token: str | None
    mp_webhook_segredo: str | None
    mp_api_url: str
    email: EnviadorEmail | None
    backup_status: str
    versao: str


def carregar_configuracao_negocio(env: Mapping[str, str] | None = None) -> ConfiguracaoNegocio:
    fonte = os.environ if env is None else env
    prod = fonte.get("SINAIS_AMBIENTE", "dev") == "prod"
    url = fonte.get("SINAIS_URL_PUBLICA", "http://localhost:3000").rstrip("/")
    if prod and not url.startswith("https://"):
        raise ErroConfiguracao(
            "configuração inválida: SINAIS_URL_PUBLICA (só https:// em produção)"
        )
    token = fonte.get("SINAIS_MP_ACCESS_TOKEN") or None
    segredo = fonte.get("SINAIS_MP_WEBHOOK_SEGREDO") or None
    if token and not segredo:
        raise ErroConfiguracao(
            "configuração inválida: SINAIS_MP_WEBHOOK_SEGREDO (obrigatória com o Mercado Pago)"
        )
    return ConfiguracaoNegocio(
        url_publica=url,
        mp_access_token=token,
        mp_webhook_segredo=segredo,
        mp_api_url=fonte.get("SINAIS_MP_API_URL", "https://api.mercadopago.com"),
        email=carregar_enviador(fonte),
        backup_status=fonte.get("SINAIS_BACKUP_STATUS", "/backups/ultimo.json"),
        versao=fonte.get("SINAIS_VERSAO", "desconhecida"),
    )
