"""Partida do bot: identifica-se no Telegram sem nunca derrubar o processo.

Token inválido: registra uma vez, publica o estado "token inválido" e fica ocioso (reiniciar o
contêiner em laço não adianta). Erro de rede: tenta de novo com espera exponencial limitada.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Protocol

from sinais.logs import obter_logger
from sinais.telegram.cliente import ErroRede, ErroTelegram

_log = obter_logger(__name__)
ESTADO_TOKEN_INVALIDO = {"ativo": False, "erro": "token_invalido"}
OCIOSO_S = 30.0


class _TemGetMe(Protocol):
    async def get_me(self) -> dict[str, Any]: ...


async def identificar(
    cli: _TemGetMe,
    publicar: Callable[[dict[str, Any]], Awaitable[None]],
    esperar: Callable[[float], Awaitable[bool]],
    teto_s: float = 60.0,
) -> str | None:
    """Usuário do bot, ou ``None`` se o token é inválido e o processo foi parado ocioso.

    ``esperar(segundos)`` dorme e devolve ``True`` quando o processo deve encerrar.
    """
    espera = 1.0
    while True:
        try:
            return str((await cli.get_me()).get("username", ""))
        except ErroTelegram as erro:
            if erro.codigo not in (401, 404):
                _log.error("telegram.get_me_falhou", extra={"campos": {"codigo": erro.codigo}})
            else:
                _log.error("telegram.token_invalido", extra={"campos": {"codigo": erro.codigo}})
                while True:  # ocioso, mantendo o estado visível para o admin
                    await publicar(dict(ESTADO_TOKEN_INVALIDO))
                    if await esperar(OCIOSO_S):
                        return None
        except ErroRede as erro:
            _log.warning("telegram.rede_indisponivel", extra={"campos": {"erro": str(erro)}})
        if await esperar(espera):
            return None
        espera = min(espera * 2, teto_s)
