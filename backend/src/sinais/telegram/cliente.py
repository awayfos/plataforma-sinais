"""Cliente mínimo da Bot API oficial do Telegram sobre httpx. Nunca registra nem repete o token."""

from __future__ import annotations

from typing import Any

import httpx


class ErroTelegram(Exception):
    def __init__(self, codigo: int, descricao: str, retry_apos: int | None = None) -> None:
        super().__init__(f"telegram {codigo}: {descricao}")
        self.codigo = codigo
        self.descricao = descricao
        self.retry_apos = retry_apos


class ErroRede(Exception):
    """Falha de transporte (sem URL, que contém o token)."""


class ClienteTelegram:
    def __init__(
        self, token: str, http: httpx.AsyncClient, api_url: str = "https://api.telegram.org"
    ) -> None:
        self._base = f"{api_url}/bot{token}"
        self._http = http

    async def chamar(self, metodo: str, dados: dict[str, Any] | None = None) -> Any:
        try:
            r = await self._http.post(f"{self._base}/{metodo}", json=dados or {}, timeout=60)
        except httpx.HTTPError as erro:
            raise ErroRede(type(erro).__name__) from None
        try:
            corpo = r.json()
        except ValueError:
            raise ErroTelegram(r.status_code, "resposta inválida") from None
        if not corpo.get("ok"):
            params = corpo.get("parameters") or {}
            raise ErroTelegram(
                int(corpo.get("error_code", r.status_code)),
                str(corpo.get("description", "")),
                params.get("retry_after"),
            )
        return corpo["result"]

    async def get_me(self) -> dict[str, Any]:
        return dict(await self.chamar("getMe"))

    async def get_updates(self, offset: int | None, timeout_s: int = 30) -> list[dict[str, Any]]:
        dados: dict[str, Any] = {
            "timeout": timeout_s,
            "allowed_updates": ["message", "callback_query"],
        }
        if offset is not None:
            dados["offset"] = offset
        return list(await self.chamar("getUpdates", dados))

    async def enviar(
        self, chat_id: int | str, texto: str, teclado: list[list[dict[str, str]]] | None = None
    ) -> dict[str, Any]:
        dados: dict[str, Any] = {
            "chat_id": chat_id,
            "text": texto,
            "parse_mode": "HTML",
            "link_preview_options": {"is_disabled": True},
        }
        if teclado:
            dados["reply_markup"] = {"inline_keyboard": teclado}
        return dict(await self.chamar("sendMessage", dados))

    async def responder_callback(self, callback_id: str, texto: str = "") -> None:
        await self.chamar("answerCallbackQuery", {"callback_query_id": callback_id, "text": texto})

    async def editar(
        self, chat_id: int, message_id: int, texto: str, teclado: list[list[dict[str, str]]] | None
    ) -> None:
        dados: dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": texto,
            "parse_mode": "HTML",
            "reply_markup": {"inline_keyboard": teclado or []},
        }
        await self.chamar("editMessageText", dados)

    async def definir_comandos(self, comandos: list[tuple[str, str]]) -> None:
        await self.chamar(
            "setMyCommands",
            {"commands": [{"command": c, "description": d} for c, d in comandos]},
        )

    async def definir_webhook(self, url: str, segredo: str) -> None:
        await self.chamar(
            "setWebhook",
            {
                "url": url,
                "secret_token": segredo,
                "allowed_updates": ["message", "callback_query"],
                "drop_pending_updates": False,
            },
        )

    async def remover_webhook(self) -> None:
        await self.chamar("deleteWebhook", {"drop_pending_updates": False})
