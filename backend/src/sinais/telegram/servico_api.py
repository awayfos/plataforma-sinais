# ruff: noqa: E501
"""Serviço usado pelas rotas da API: ligação de conta, preferências, contato (LGPD) e canal.

A API não conhece o token do bot: o estado do bot (ativo, usuário, modo) chega pelo Redis
(``telegram:status``, escrito pelo processo ``telegram_bot``).
"""

from __future__ import annotations

import hmac
import re
from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import Any

from sinais.contas.servico import ErroConta
from sinais.telegram.canal import MAX_POST, formatar_post
from sinais.telegram.fila import Fila, Item
from sinais.telegram.ligacao import ServicoLigacao, link_profundo
from sinais.telegram.modelos import TIPOS, Contato, Post, Vinculo
from sinais.telegram.repositorio import RepositorioTelegram
from sinais.telegram.textos import DESVINCULADO

CHAVE_STATUS = "telegram:status"
CHAVE_UPDATES = "telegram:updates"
AVISO_DESLIGADO = (
    "O Telegram está desligado: defina SINAIS_TELEGRAM_TOKEN (e, para o canal, "
    "SINAIS_TELEGRAM_CANAL_ID) no .env e reinicie o serviço telegram_bot. "
    "Veja docs/TELEGRAM.md."
)
AVISO_BOT_RECUSADO = (
    "O token do Telegram é inválido (SINAIS_TELEGRAM_TOKEN). Gere outro no @BotFather "
    "(/revoke), atualize o .env e reinicie o serviço telegram_bot."
)
AVISO_PARADO = "O serviço telegram_bot não respondeu: está parado ou fora do ar."
MAX_LIGACOES_POR_HORA = 5
_TELEFONE = re.compile(r"\D")

type LerStatus = Callable[[], Awaitable[dict[str, Any] | None]]
type EmpurrarUpdate = Callable[[str], Awaitable[None]]
type Limitador = Callable[[str, int], Awaitable[int]]


def normalizar_telefone(bruto: str) -> str:
    """Telefone brasileiro (DDD + número) ou internacional em E.164; ``ErroConta`` se inválido."""
    d = _TELEFONE.sub("", bruto)
    if len(d) in (10, 11):
        d = "55" + d
    if not 12 <= len(d) <= 15 or (d.startswith("55") and len(d) not in (12, 13)):
        raise ErroConta(
            422, "telefone_invalido", "Informe o telefone com DDD, por exemplo (11) 91234-5678."
        )
    return "+" + d


class ServicoTelegramApi:
    def __init__(
        self,
        repo: RepositorioTelegram,
        ler_status: LerStatus,
        agora_ms: Callable[[], int],
        limitar: Limitador,
        fila: Fila | None = None,
        usuario_bot: str | None = None,
        webhook_segredo: str | None = None,
        empurrar_update: EmpurrarUpdate | None = None,
    ) -> None:
        self._repo, self._status, self._agora, self._limitar = repo, ler_status, agora_ms, limitar
        self._fila, self._usuario_bot = fila, usuario_bot
        self._segredo, self._empurrar = webhook_segredo, empurrar_update
        self._ligacao = ServicoLigacao(repo)

    # ---- estado do serviço ----
    async def status(self) -> dict[str, Any]:
        s = await self._status()
        if s is None:
            return {"ativo": False, "aviso": AVISO_PARADO, "modo": None, "bot": self._usuario_bot,
                    "canal_configurado": False, "admin_configurado": False}  # fmt: skip
        if not s.get("ativo"):
            aviso = AVISO_BOT_RECUSADO if s.get("erro") == "token_invalido" else AVISO_DESLIGADO
            return {"ativo": False, "aviso": aviso, "modo": None, "bot": None,
                    "canal_configurado": False, "admin_configurado": False}  # fmt: skip
        return {"ativo": True, "aviso": None, "modo": s.get("modo"), "bot": s.get("bot") or self._usuario_bot,
                "canal_configurado": bool(s.get("canal")), "admin_configurado": bool(s.get("admin"))}  # fmt: skip

    # ---- usuário ----
    async def estado(self, usuario_id: int) -> dict[str, Any]:
        st = await self.status()
        v = await self._repo.vinculo_por_usuario(usuario_id)
        return {
            "disponivel": st["ativo"] and bool(st["bot"]),
            "aviso": st["aviso"],
            "vinculado": v is not None,
            "vinculado_em": v.vinculado_em if v else None,
            "pausado": bool(v and v.pausado),
            "tipos": v.tipos if v else dict.fromkeys(TIPOS, True),
            "silencio_inicio": v.silencio[0] if v and v.silencio else None,
            "silencio_fim": v.silencio[1] if v and v.silencio else None,
        }

    async def gerar_ligacao(self, usuario_id: int) -> tuple[str, int]:
        st = await self.status()
        if not st["ativo"] or not st["bot"]:
            raise ErroConta(503, "telegram_indisponivel", "O Telegram não está disponível agora.")
        if await self._limitar(f"telegram:ligacao:{usuario_id}", 3600) > MAX_LIGACOES_POR_HORA:
            raise ErroConta(429, "limite_taxa", "Muitos links gerados; tente mais tarde.")
        token, expira = await self._ligacao.gerar(usuario_id, self._agora())
        return link_profundo(str(st["bot"]), token), expira

    async def desvincular(self, usuario_id: int) -> None:
        v = await self._repo.desvincular(usuario_id)
        if v is not None and self._fila is not None:
            await self._fila.empurrar(Item(v.chat_id, DESVINCULADO), self._agora())

    async def preferencias(
        self,
        usuario_id: int,
        tipos: dict[str, bool] | None,
        silencio: tuple[int, int] | None | bool,
        pausado: bool | None,
    ) -> Vinculo:
        v = await self._repo.vinculo_por_usuario(usuario_id)
        if v is None:
            raise ErroConta(404, "telegram_nao_vinculado", "Conecte o Telegram primeiro.")
        if tipos is not None:
            if set(tipos) - set(TIPOS):
                raise ErroConta(422, "validacao", "Tipo de aviso desconhecido.")
            v = replace(v, tipos={**v.tipos, **tipos})
        if silencio is not False:
            v = replace(v, silencio=silencio or None)  # type: ignore[arg-type]
        if pausado is not None:
            v = replace(v, pausado=pausado)
        await self._repo.salvar_preferencias(v)
        return v

    # ---- contato (LGPD) ----
    async def contato(self, usuario_id: int) -> Contato | None:
        return await self._repo.contato(usuario_id)

    async def salvar_contato(
        self, usuario_id: int, telefone: str | None, consentimento: bool
    ) -> Contato:
        agora = self._agora()
        antigo = await self._repo.contato(usuario_id)
        if not consentimento:  # opt-out: apaga o telefone e guarda quando revogou
            c = Contato(
                usuario_id, None, False, antigo.consentimento_em if antigo else None, agora, agora
            )
        else:
            if not telefone:
                raise ErroConta(
                    422, "validacao", "Informe o telefone para consentir com as mensagens."
                )
            numero = normalizar_telefone(telefone)
            ja = antigo is not None and antigo.consentimento
            c = Contato(
                usuario_id,
                numero,
                True,
                antigo.consentimento_em if ja and antigo else agora,
                None,
                agora,
            )
        await self._repo.salvar_contato(c)
        return c

    # ---- webhook ----
    async def receber_webhook(self, segredo_recebido: str | None, corpo: str) -> None:
        if not self._segredo or self._empurrar is None:
            raise ErroConta(404, "nao_encontrado", "Não encontrado.")
        if not segredo_recebido or not hmac.compare_digest(segredo_recebido, self._segredo):
            raise ErroConta(403, "proibido", "Proibido.")
        await self._empurrar(corpo)

    # ---- canal (admin) ----
    @staticmethod
    def previa(texto: str) -> str:
        return formatar_post(texto)

    async def agendar(self, texto: str, quando: int | None, admin_id: int) -> Post:
        texto = texto.strip()
        if not texto or len(texto) > MAX_POST:
            raise ErroConta(422, "validacao", f"O texto deve ter de 1 a {MAX_POST} caracteres.")
        agora = self._agora()
        return await self._repo.criar_post(
            texto, quando if quando is not None else agora, admin_id, agora
        )

    async def posts(self) -> list[Post]:
        return await self._repo.listar_posts(50)

    async def cancelar_post(self, id_: int) -> None:
        if not await self._repo.marcar_post(id_, "cancelado", self._agora()):
            raise ErroConta(
                409, "post_nao_agendado", "Só posts ainda agendados podem ser cancelados."
            )
