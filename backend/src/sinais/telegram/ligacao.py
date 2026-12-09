# ruff: noqa: E501
"""Ligação da conta RAVORA a um chat do Telegram por token de uso único (10 min, guardado em hash)."""

from __future__ import annotations

import hashlib
import re
import secrets

from sinais.telegram.modelos import TokenLigacao
from sinais.telegram.repositorio import RepositorioTelegram

VALIDADE_MS = 10 * 60_000
_FORMATO = re.compile(r"^[A-Za-z0-9_-]{20,64}$")


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def link_profundo(bot: str, token: str) -> str:
    return f"https://t.me/{bot}?start={token}"


class ServicoLigacao:
    def __init__(self, repo: RepositorioTelegram) -> None:
        self._repo = repo

    async def gerar(self, usuario_id: int, agora: int) -> tuple[str, int]:
        token = secrets.token_urlsafe(24)
        expira = agora + VALIDADE_MS
        await self._repo.criar_token(TokenLigacao(hash_token(token), usuario_id, agora, expira))
        return token, expira

    async def concluir(self, token: str, chat_id: int, agora: int) -> int | None:
        """Vincula o chat ao usuário dono do token; ``None`` se inválido, expirado ou usado."""
        if not _FORMATO.match(token):
            return None
        usuario_id = await self._repo.consumir_token(hash_token(token), agora)
        if usuario_id is None:
            return None
        await self._repo.vincular(usuario_id, chat_id, agora)
        return usuario_id
