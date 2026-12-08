"""LGPD: o vínculo com o Telegram e o contato entram na exportação e saem na anonimização."""

from __future__ import annotations

from typing import Any

from sinais.negocio.lgpd import Apagador, FonteExtra
from sinais.telegram.repositorio import RepositorioTelegram


def lgpd_do_telegram(repo: RepositorioTelegram) -> tuple[list[FonteExtra], list[Apagador]]:
    async def vinculo(uid: int) -> Any:
        v = await repo.vinculo_por_usuario(uid)
        if v is None:
            return None
        return {
            "chat_id": v.chat_id, "vinculado_em": v.vinculado_em, "pausado": v.pausado,
            "tipos": v.tipos, "silencio": list(v.silencio) if v.silencio else None,
        }  # fmt: skip

    async def contato(uid: int) -> Any:
        c = await repo.contato(uid)
        if c is None:
            return None
        return {
            "telefone": c.telefone, "consentimento_mensagens": c.consentimento,
            "consentimento_em": c.consentimento_em, "revogado_em": c.revogado_em,
            "atualizado_em": c.atualizado_em,
        }  # fmt: skip

    return [("telegram_vinculo", vinculo), ("contato_mensagens", contato)], [repo.apagar_usuario]
