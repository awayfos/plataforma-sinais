"""Repositório do negócio em memória (dublê de testes), apoiado no repositório de contas em
memória para assinaturas, acessos e sessões."""

from __future__ import annotations

import itertools
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from sinais.contas.memoria import RepositorioContasMemoria
from sinais.contas.modelos import Assinatura, Modo
from sinais.core.tempo import InstanteMs
from sinais.negocio.modelos import (
    REVERTIDOS,
    Cadastro,
    EventoPagamento,
    NovoPagamento,
    Pagamento,
    StatusPagamento,
    TokenConta,
)
from sinais.negocio.repositorio import CAMPOS_PAGAMENTO


class RepositorioNegocioMemoria:
    def __init__(self, contas: RepositorioContasMemoria) -> None:
        self._contas = contas
        self._cadastros: dict[int, Cadastro] = {}
        self._tokens: dict[str, TokenConta] = {}
        self._pagamentos: dict[int, Pagamento] = {}
        self._eventos: list[EventoPagamento] = []
        self._seq = itertools.count(1)

    # ------------------------------------------------------------ cadastros
    async def criar_cadastro(self, cadastro: Cadastro) -> None:
        self._cadastros[cadastro.usuario_id] = cadastro

    async def cadastro(self, usuario_id: int) -> Cadastro | None:
        return self._cadastros.get(usuario_id)

    async def listar_cadastros(self) -> list[Cadastro]:
        return sorted(self._cadastros.values(), key=lambda c: c.usuario_id)

    async def marcar_email_verificado(self, usuario_id: int, t: InstanteMs) -> None:
        c = self._cadastros.get(usuario_id)
        if c is not None and c.email_verificado_em is None:
            self._cadastros[usuario_id] = replace(c, email_verificado_em=t)

    async def criar_token(self, token: TokenConta) -> None:
        self._tokens[token.token_hash] = token

    async def usar_token(self, token_hash: str, tipo: str, agora: InstanteMs) -> TokenConta | None:
        t = self._tokens.get(token_hash)
        if t is None or t.tipo != tipo or t.usado_em is not None or t.expira_em <= agora:
            return None
        self._tokens[token_hash] = t = replace(t, usado_em=agora)
        return t

    async def apagar_tokens(self, usuario_id: int, tipo: str | None = None) -> None:
        self._tokens = {
            h: t
            for h, t in self._tokens.items()
            if not (t.usuario_id == usuario_id and (tipo is None or t.tipo == tipo))
        }

    # ----------------------------------------------------------- pagamentos
    async def criar_pagamento(self, novo: NovoPagamento) -> Pagamento:
        p = Pagamento(
            id=next(self._seq),
            referencia=novo.referencia,
            usuario_id=novo.usuario_id,
            plano_id=novo.plano_id,
            valor_centavos=novo.valor_centavos,
            status=StatusPagamento.PENDENTE,
            provedor=novo.provedor,
            provedor_id=None,
            qr_code=None,
            qr_code_base64=None,
            ticket_url=None,
            expira_em=None,
            criado_em=novo.criado_em,
            atualizado_em=novo.criado_em,
        )
        self._pagamentos[p.id] = p
        return p

    async def pagamento(self, pagamento_id: int) -> Pagamento | None:
        return self._pagamentos.get(pagamento_id)

    async def pagamento_por_referencia(self, referencia: str) -> Pagamento | None:
        return next((p for p in self._pagamentos.values() if p.referencia == referencia), None)

    async def pagamentos_do_usuario(self, usuario_id: int) -> list[Pagamento]:
        ps = [p for p in self._pagamentos.values() if p.usuario_id == usuario_id]
        return sorted(ps, key=lambda p: (p.criado_em, p.id), reverse=True)

    async def listar_pagamentos(self) -> list[Pagamento]:
        return sorted(self._pagamentos.values(), key=lambda p: p.id)

    async def atualizar_pagamento(self, pagamento_id: int, campos: Mapping[str, Any]) -> None:
        if not set(campos) <= CAMPOS_PAGAMENTO:
            raise ValueError(f"campos não permitidos: {set(campos) - CAMPOS_PAGAMENTO}")
        p = self._pagamentos[pagamento_id]
        self._pagamentos[pagamento_id] = replace(p, **campos)

    async def mudar_status(
        self,
        pagamento_id: int,
        de: frozenset[StatusPagamento],
        para: StatusPagamento,
        agora: InstanteMs,
    ) -> bool:
        p = self._pagamentos.get(pagamento_id)
        if p is None or p.status not in de:
            return False
        self._pagamentos[pagamento_id] = replace(p, status=para, atualizado_em=agora)
        return True

    async def aprovar_e_ativar(
        self, pagamento_id: int, agora: InstanteMs, duracao_ms: int, origem: str
    ) -> Assinatura | None:
        p = self._pagamentos[pagamento_id]
        if p.assinatura_id is not None:
            if p.status is StatusPagamento.EM_DISPUTA:
                self._pagamentos[pagamento_id] = replace(
                    p, status=StatusPagamento.APROVADO, atualizado_em=agora
                )
            return None
        vigentes = [
            a.fim
            for a in self._contas._assinaturas
            if a.usuario_id == p.usuario_id and a.fim > agora
        ]
        base = max([agora, *vigentes])  # empilhada: começa onde a anterior termina
        a = await self._contas.criar_assinatura(
            p.usuario_id, p.plano_id, base, base + duracao_ms, origem, agora
        )
        self._pagamentos[pagamento_id] = replace(
            p,
            status=StatusPagamento.APROVADO,
            aprovado_em=agora,
            assinatura_id=a.id,
            atualizado_em=agora,
        )
        return a

    async def reverter(
        self, pagamento_id: int, para: StatusPagamento, agora: InstanteMs
    ) -> Assinatura | None:
        p = self._pagamentos[pagamento_id]
        if p.status in REVERTIDOS:
            return None
        self._pagamentos[pagamento_id] = replace(p, status=para, atualizado_em=agora)
        if p.assinatura_id is None:
            return None
        return await self._contas.encerrar_assinatura(p.assinatura_id, agora)

    async def registrar_evento(
        self,
        pagamento_id: int,
        t: InstanteMs,
        origem: str,
        status: str,
        detalhe: dict[str, Any] | None,
    ) -> None:
        self._eventos.append(
            EventoPagamento(next(self._seq), pagamento_id, t, origem, status, detalhe)
        )

    async def eventos(self, pagamento_id: int) -> list[EventoPagamento]:
        return [e for e in self._eventos if e.pagamento_id == pagamento_id]

    # ------------------------------------------------------- leituras/LGPD
    async def todas_assinaturas(self) -> list[Assinatura]:
        return list(self._contas._assinaturas)

    async def assinaturas_do_usuario(self, usuario_id: int) -> list[Assinatura]:
        return [a for a in self._contas._assinaturas if a.usuario_id == usuario_id]

    async def anonimizar_dados(self, usuario_id: int) -> None:
        c = self._contas
        c._acessos = [
            replace(a, ip="0.0.0.0", user_agent="") if a.usuario_id == usuario_id else a  # noqa: S104
            for a in c._acessos
        ]
        for h, s in list(c._sessoes.items()):
            if s.usuario_id == usuario_id:
                c._sessoes[h] = replace(s, ip="0.0.0.0", user_agent="")  # noqa: S104
        await c.atualizar_preferencias(usuario_id, Modo.ESSENCIAL, {})
        await self.apagar_tokens(usuario_id)
        for pid, p in list(self._pagamentos.items()):
            if p.usuario_id == usuario_id:
                self._pagamentos[pid] = replace(
                    p, qr_code=None, qr_code_base64=None, ticket_url=None
                )
        cad = self._cadastros.get(usuario_id)
        if cad is not None:
            self._cadastros[usuario_id] = replace(cad, consentimento_ip="")
