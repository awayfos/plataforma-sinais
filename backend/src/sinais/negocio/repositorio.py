"""Porta de persistência do negócio (cadastros, tokens, pagamentos, eventos, LGPD)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol

from sinais.contas.modelos import Assinatura
from sinais.core.tempo import InstanteMs
from sinais.negocio.modelos import (
    Cadastro,
    EventoPagamento,
    NovoPagamento,
    Pagamento,
    StatusPagamento,
    TokenConta,
)

# Colunas que ``atualizar_pagamento`` pode mudar.
CAMPOS_PAGAMENTO = frozenset(
    {"provedor_id", "qr_code", "qr_code_base64", "ticket_url", "expira_em", "consultado_em"}
)


class RepositorioNegocio(Protocol):
    # Cadastros e tokens
    async def criar_cadastro(self, cadastro: Cadastro) -> None: ...

    async def cadastro(self, usuario_id: int) -> Cadastro | None: ...

    async def listar_cadastros(self) -> list[Cadastro]: ...

    async def marcar_email_verificado(self, usuario_id: int, t: InstanteMs) -> None:
        """Só grava se ainda não verificado."""
        ...

    async def criar_token(self, token: TokenConta) -> None: ...

    async def usar_token(self, token_hash: str, tipo: str, agora: InstanteMs) -> TokenConta | None:
        """Marca o token como usado se for do ``tipo``, não usado e não expirado (condicional e
        atômico: o mesmo token só serve uma vez). Devolve o token ou ``None``."""
        ...

    async def apagar_tokens(self, usuario_id: int, tipo: str | None = None) -> None: ...

    # Pagamentos
    async def criar_pagamento(self, novo: NovoPagamento) -> Pagamento: ...

    async def pagamento(self, pagamento_id: int) -> Pagamento | None: ...

    async def pagamento_por_referencia(self, referencia: str) -> Pagamento | None: ...

    async def pagamentos_do_usuario(self, usuario_id: int) -> list[Pagamento]:
        """Do mais novo para o mais antigo."""
        ...

    async def listar_pagamentos(self) -> list[Pagamento]: ...

    async def atualizar_pagamento(self, pagamento_id: int, campos: Mapping[str, Any]) -> None:
        """Só chaves de ``CAMPOS_PAGAMENTO``."""
        ...

    async def mudar_status(
        self,
        pagamento_id: int,
        de: frozenset[StatusPagamento],
        para: StatusPagamento,
        agora: InstanteMs,
    ) -> bool:
        """Muda o status só se o atual estiver em ``de`` (condicional). Devolve se mudou."""
        ...

    async def aprovar_e_ativar(
        self, pagamento_id: int, agora: InstanteMs, duracao_ms: int, origem: str
    ) -> Assinatura | None:
        """Numa transação: se o pagamento ainda não ativou assinatura, cria uma de ``agora`` até
        ``max(agora, maior fim vigente do usuário) + duracao_ms`` (os dias restantes são
        somados), marca o pagamento como aprovado e liga a assinatura a ele. Devolve a
        assinatura criada, ou ``None`` se já tinha sido ativado (o status volta a aprovado se
        estava em disputa)."""
        ...

    async def reverter(
        self, pagamento_id: int, para: StatusPagamento, agora: InstanteMs
    ) -> Assinatura | None:
        """Estorno/contestação: muda o status e encerra agora a assinatura ligada ao pagamento.
        Devolve a assinatura encerrada (``None`` se não havia ou se já estava revertido)."""
        ...

    async def registrar_evento(
        self,
        pagamento_id: int,
        t: InstanteMs,
        origem: str,
        status: str,
        detalhe: dict[str, Any] | None,
    ) -> None: ...

    async def eventos(self, pagamento_id: int) -> list[EventoPagamento]: ...

    # Leituras para métricas e LGPD
    async def todas_assinaturas(self) -> list[Assinatura]: ...

    async def assinaturas_do_usuario(self, usuario_id: int) -> list[Assinatura]: ...

    async def anonimizar_dados(self, usuario_id: int) -> None:
        """Apaga dados pessoais fora da linha do usuário: IP e navegador dos acessos e sessões,
        layout salvo, tokens, QR codes dos pagamentos e IP do consentimento."""
        ...
