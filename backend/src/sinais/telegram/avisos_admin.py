# ruff: noqa: E501
"""DMs só para o admin: Mente da IA, alertas do modo sombra e saúde dos serviços.

Este é o único caminho do conteúdo de sombra/IA: ``enviar`` usa SEMPRE o chat do admin.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from sinais.core.dominio import ROTULOS_EXPIRACAO
from sinais.ia_trader.armazem import RepositorioIA
from sinais.operacoes.repositorio import RepositorioSinais
from sinais.telegram import textos as t
from sinais.telegram.fila import Fila, Item
from sinais.telegram.repositorio import RepositorioTelegram

COMPONENTES_VIGIADOS = ("ticks", "candles", "redis", "banco", "analise")
type VerificarSaude = Callable[[], Awaitable[dict[str, Any]]]


class AvisosAdmin:
    def __init__(
        self,
        repo: RepositorioTelegram,
        fila: Fila,
        admin_chat_id: int,
        ia: RepositorioIA,
        sinais: RepositorioSinais,
        saude: VerificarSaude | None = None,
    ) -> None:
        self._repo, self._fila, self._chat = repo, fila, admin_chat_id
        self._ia, self._sinais, self._saude = ia, sinais, saude

    async def enviar(self, texto: str, agora: int) -> None:
        await self._fila.empurrar(Item(self._chat, texto), agora)

    async def rodar(self, agora: int) -> int:
        return (
            await self.trades_ia(agora) + await self.alertas_sombra(agora) + await self.saude(agora)
        )

    async def trades_ia(self, agora: int) -> int:
        inicio = await self._repo.estado("admin:ia:inicio")
        if inicio is None:
            await self._repo.definir_estado("admin:ia:inicio", str(agora))
            return 0
        n = 0
        for op in await self._ia.operacoes(50):
            if op.resultado is None or op.decisao_t < int(inicio):
                continue
            if not await self._repo.registrar_envio(f"admin:ia:{op.id}", agora):
                continue
            d = "COMPRA" if op.direcao > 0 else "VENDA"
            await self.enviar(
                "<b>Mente da IA</b> (paper trade em sombra, só admin)\n"
                f"{t.e(op.simbolo)} {ROTULOS_EXPIRACAO[op.expiracao]} {d}: <b>{t.e(op.resultado)}</b>\n"
                f"{t.e(op.texto)}\nNão enviado a usuários nem ao canal.",
                agora,
            )
            n += 1
        return n

    async def alertas_sombra(self, agora: int) -> int:
        cursor = await self._repo.estado("admin:sombra:cursor")
        novos = [a for a in await self._sinais.alertas(20) if a.id > int(cursor or -1)]
        if cursor is None:
            if novos:  # primeira execução: não despeja o passado
                await self._repo.definir_estado(
                    "admin:sombra:cursor", str(max(a.id for a in novos))
                )
            else:
                await self._repo.definir_estado("admin:sombra:cursor", "0")
            return 0
        for a in sorted(novos, key=lambda x: x.id):
            titulo = "Desligamento automático" if a.nivel == "desligamento" else "Aviso do monitor"
            await self.enviar(f"<b>{titulo}</b> (modo sombra / monitor)\n{t.e(a.mensagem)}", agora)
        if novos:
            await self._repo.definir_estado("admin:sombra:cursor", str(max(a.id for a in novos)))
        return len(novos)

    async def saude(self, agora: int) -> int:
        if self._saude is None:
            return 0
        comps = (await self._saude()).get("componentes", {})
        n = 0
        for nome in COMPONENTES_VIGIADOS:
            c = comps.get(nome)
            if c is None:
                continue
            ruim = (not c.get("ok", False)) or "alerta" in c
            chave = f"admin:saude:{nome}"
            antes = await self._repo.estado(chave) or "ok"
            agora_estado = "fora" if ruim else "ok"
            if agora_estado == antes:
                continue
            await self._repo.definir_estado(chave, agora_estado)
            if ruim:
                detalhe = c.get("alerta") or c.get("erro") or "sem detalhe"
                await self.enviar(
                    f"<b>Serviço com problema: {t.e(nome)}</b>\n{t.e(detalhe)}", agora
                )
            else:
                await self.enviar(f"<b>Serviço recuperado: {t.e(nome)}</b>", agora)
            n += 1
        return n
