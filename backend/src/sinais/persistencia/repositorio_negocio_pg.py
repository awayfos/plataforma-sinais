"""Repositório do negócio no PostgreSQL (mesmo contrato de ``RepositorioNegocioMemoria``)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sqlalchemy import and_, delete, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncEngine

from sinais.contas.modelos import Assinatura
from sinais.core.tempo import InstanteMs, de_datetime, para_datetime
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
from sinais.persistencia.tabelas_contas import (
    assinaturas,
    configuracoes_usuario,
    registros_acesso,
    sessoes,
)
from sinais.persistencia.tabelas_negocio import (
    cadastros,
    eventos_pagamento,
    pagamentos,
    tokens_conta,
)

_CAMPOS_TEMPO = {"expira_em", "consultado_em"}


def _ms(dt: Any) -> InstanteMs | None:
    return None if dt is None else de_datetime(dt)


def _dt(ms: InstanteMs | None) -> Any:
    return None if ms is None else para_datetime(ms)


def _pagamento(r: Any) -> Pagamento:
    return Pagamento(
        id=int(r.id),
        referencia=r.referencia,
        usuario_id=int(r.usuario_id),
        plano_id=int(r.plano_id),
        valor_centavos=int(r.valor_centavos),
        status=StatusPagamento(r.status),
        provedor=r.provedor,
        provedor_id=r.provedor_id,
        qr_code=r.qr_code,
        qr_code_base64=r.qr_code_base64,
        ticket_url=r.ticket_url,
        expira_em=_ms(r.expira_em),
        criado_em=de_datetime(r.criado_em),
        atualizado_em=de_datetime(r.atualizado_em),
        aprovado_em=_ms(r.aprovado_em),
        assinatura_id=None if r.assinatura_id is None else int(r.assinatura_id),
        consultado_em=_ms(r.consultado_em),
    )


def _cadastro(r: Any) -> Cadastro:
    return Cadastro(
        usuario_id=int(r.usuario_id),
        criado_em=de_datetime(r.criado_em),
        email_verificado_em=_ms(r.email_verificado_em),
        termos_versao=r.termos_versao,
        privacidade_versao=r.privacidade_versao,
        consentimento_em=de_datetime(r.consentimento_em),
        consentimento_ip=r.consentimento_ip,
    )


def _assinatura(r: Any) -> Assinatura:
    return Assinatura(
        id=int(r.id),
        usuario_id=int(r.usuario_id),
        plano_id=int(r.plano_id),
        inicio=de_datetime(r.inicio),
        fim=de_datetime(r.fim),
        origem=r.origem,
        criado_em=de_datetime(r.criado_em),
    )


class RepositorioNegocioPg:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    # ------------------------------------------------------------ cadastros
    async def criar_cadastro(self, cadastro: Cadastro) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                cadastros.insert().values(
                    usuario_id=cadastro.usuario_id,
                    criado_em=_dt(cadastro.criado_em),
                    email_verificado_em=_dt(cadastro.email_verificado_em),
                    termos_versao=cadastro.termos_versao,
                    privacidade_versao=cadastro.privacidade_versao,
                    consentimento_em=_dt(cadastro.consentimento_em),
                    consentimento_ip=cadastro.consentimento_ip[:64],
                )
            )

    async def cadastro(self, usuario_id: int) -> Cadastro | None:
        async with self._engine.connect() as conn:
            r = (
                await conn.execute(select(cadastros).where(cadastros.c.usuario_id == usuario_id))
            ).first()
        return None if r is None else _cadastro(r)

    async def listar_cadastros(self) -> list[Cadastro]:
        async with self._engine.connect() as conn:
            linhas = (await conn.execute(select(cadastros).order_by(cadastros.c.usuario_id))).all()
        return [_cadastro(r) for r in linhas]

    async def marcar_email_verificado(self, usuario_id: int, t: InstanteMs) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                update(cadastros)
                .where(
                    cadastros.c.usuario_id == usuario_id, cadastros.c.email_verificado_em.is_(None)
                )
                .values(email_verificado_em=_dt(t))
            )

    async def criar_token(self, token: TokenConta) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                tokens_conta.insert().values(
                    token_hash=token.token_hash,
                    usuario_id=token.usuario_id,
                    tipo=token.tipo,
                    criado_em=_dt(token.criado_em),
                    expira_em=_dt(token.expira_em),
                    usado_em=_dt(token.usado_em),
                )
            )

    async def usar_token(self, token_hash: str, tipo: str, agora: InstanteMs) -> TokenConta | None:
        t = tokens_conta
        async with self._engine.begin() as conn:
            r = (
                await conn.execute(
                    update(t)
                    .where(
                        t.c.token_hash == token_hash,
                        t.c.tipo == tipo,
                        t.c.usado_em.is_(None),
                        t.c.expira_em > _dt(agora),
                    )
                    .values(usado_em=_dt(agora))
                    .returning(*t.c)
                )
            ).first()
        if r is None:
            return None
        return TokenConta(
            r.token_hash,
            int(r.usuario_id),
            r.tipo,
            de_datetime(r.criado_em),
            de_datetime(r.expira_em),
            _ms(r.usado_em),
        )

    async def apagar_tokens(self, usuario_id: int, tipo: str | None = None) -> None:
        cond = tokens_conta.c.usuario_id == usuario_id
        if tipo is not None:
            cond = and_(cond, tokens_conta.c.tipo == tipo)
        async with self._engine.begin() as conn:
            await conn.execute(delete(tokens_conta).where(cond))

    # ----------------------------------------------------------- pagamentos
    async def criar_pagamento(self, novo: NovoPagamento) -> Pagamento:
        async with self._engine.begin() as conn:
            r = (
                await conn.execute(
                    pagamentos.insert()
                    .values(
                        referencia=novo.referencia,
                        usuario_id=novo.usuario_id,
                        plano_id=novo.plano_id,
                        valor_centavos=novo.valor_centavos,
                        status=StatusPagamento.PENDENTE.value,
                        provedor=novo.provedor,
                        criado_em=_dt(novo.criado_em),
                        atualizado_em=_dt(novo.criado_em),
                    )
                    .returning(*pagamentos.c)
                )
            ).one()
        return _pagamento(r)

    async def _um(self, cond: Any) -> Pagamento | None:
        async with self._engine.connect() as conn:
            r = (await conn.execute(select(pagamentos).where(cond))).first()
        return None if r is None else _pagamento(r)

    async def pagamento(self, pagamento_id: int) -> Pagamento | None:
        return await self._um(pagamentos.c.id == pagamento_id)

    async def pagamento_por_referencia(self, referencia: str) -> Pagamento | None:
        return await self._um(pagamentos.c.referencia == referencia[:64])

    async def pagamentos_do_usuario(self, usuario_id: int) -> list[Pagamento]:
        stmt = (
            select(pagamentos)
            .where(pagamentos.c.usuario_id == usuario_id)
            .order_by(pagamentos.c.criado_em.desc(), pagamentos.c.id.desc())
        )
        async with self._engine.connect() as conn:
            return [_pagamento(r) for r in (await conn.execute(stmt)).all()]

    async def listar_pagamentos(self) -> list[Pagamento]:
        async with self._engine.connect() as conn:
            linhas = (await conn.execute(select(pagamentos).order_by(pagamentos.c.id))).all()
        return [_pagamento(r) for r in linhas]

    async def atualizar_pagamento(self, pagamento_id: int, campos: Mapping[str, Any]) -> None:
        if not set(campos) <= CAMPOS_PAGAMENTO:
            raise ValueError(f"campos não permitidos: {sorted(set(campos) - CAMPOS_PAGAMENTO)}")
        valores = {k: (_dt(v) if k in _CAMPOS_TEMPO else v) for k, v in campos.items()}
        async with self._engine.begin() as conn:
            await conn.execute(
                update(pagamentos).where(pagamentos.c.id == pagamento_id).values(**valores)
            )

    async def mudar_status(
        self,
        pagamento_id: int,
        de: frozenset[StatusPagamento],
        para: StatusPagamento,
        agora: InstanteMs,
    ) -> bool:
        async with self._engine.begin() as conn:
            r = await conn.execute(
                update(pagamentos)
                .where(
                    pagamentos.c.id == pagamento_id,
                    pagamentos.c.status.in_([s.value for s in de]),
                )
                .values(status=para.value, atualizado_em=_dt(agora))
                .returning(pagamentos.c.id)
            )
            return len(r.all()) == 1

    async def aprovar_e_ativar(
        self, pagamento_id: int, agora: InstanteMs, duracao_ms: int, origem: str
    ) -> Assinatura | None:
        p = pagamentos
        async with self._engine.begin() as conn:
            linha = (
                await conn.execute(select(p).where(p.c.id == pagamento_id).with_for_update())
            ).one()
            if linha.assinatura_id is not None:
                if linha.status == StatusPagamento.EM_DISPUTA.value:
                    await conn.execute(
                        update(p)
                        .where(p.c.id == pagamento_id)
                        .values(status=StatusPagamento.APROVADO.value, atualizado_em=_dt(agora))
                    )
                return None
            # Trava as assinaturas do usuário: duas aprovações simultâneas somam em sequência.
            await conn.execute(
                select(assinaturas.c.id)
                .where(assinaturas.c.usuario_id == linha.usuario_id)
                .with_for_update()
            )
            maior = await conn.scalar(
                select(func.max(assinaturas.c.fim)).where(
                    assinaturas.c.usuario_id == linha.usuario_id,
                    assinaturas.c.fim > _dt(agora),
                )
            )
            base = max(agora, de_datetime(maior)) if maior is not None else agora
            nova = (
                await conn.execute(
                    assinaturas.insert()
                    .values(
                        usuario_id=linha.usuario_id,
                        plano_id=linha.plano_id,
                        inicio=_dt(base),  # empilhada: começa onde a anterior termina
                        fim=_dt(base + duracao_ms),
                        origem=origem,
                        criado_em=_dt(agora),
                    )
                    .returning(*assinaturas.c)
                )
            ).one()
            await conn.execute(
                update(p)
                .where(p.c.id == pagamento_id)
                .values(
                    status=StatusPagamento.APROVADO.value,
                    aprovado_em=_dt(agora),
                    assinatura_id=nova.id,
                    atualizado_em=_dt(agora),
                )
            )
        return _assinatura(nova)

    async def reverter(
        self, pagamento_id: int, para: StatusPagamento, agora: InstanteMs
    ) -> Assinatura | None:
        p, a = pagamentos, assinaturas
        instante = _dt(agora)
        async with self._engine.begin() as conn:
            linha = (
                await conn.execute(select(p).where(p.c.id == pagamento_id).with_for_update())
            ).one()
            if StatusPagamento(linha.status) in REVERTIDOS:
                return None
            await conn.execute(
                update(p)
                .where(p.c.id == pagamento_id)
                .values(status=para.value, atualizado_em=instante)
            )
            if linha.assinatura_id is None:
                return None
            await conn.execute(
                update(a)
                .where(a.c.id == linha.assinatura_id, a.c.fim > instante)
                .values(fim=func.greatest(instante, a.c.inicio + text("interval '1 millisecond'")))
            )
            r = (await conn.execute(select(a).where(a.c.id == linha.assinatura_id))).first()
        return None if r is None else _assinatura(r)

    async def registrar_evento(
        self,
        pagamento_id: int,
        t: InstanteMs,
        origem: str,
        status: str,
        detalhe: dict[str, Any] | None,
    ) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                eventos_pagamento.insert().values(
                    pagamento_id=pagamento_id,
                    t=_dt(t),
                    origem=origem[:16],
                    status=status[:32],
                    detalhe=detalhe,
                )
            )

    async def eventos(self, pagamento_id: int) -> list[EventoPagamento]:
        e = eventos_pagamento
        stmt = select(e).where(e.c.pagamento_id == pagamento_id).order_by(e.c.t, e.c.id)
        async with self._engine.connect() as conn:
            linhas = (await conn.execute(stmt)).all()
        return [
            EventoPagamento(
                int(r.id),
                int(r.pagamento_id),
                de_datetime(r._mapping["t"]),
                r.origem,
                r.status,
                r.detalhe,
            )
            for r in linhas
        ]

    # ------------------------------------------------------- leituras/LGPD
    async def todas_assinaturas(self) -> list[Assinatura]:
        async with self._engine.connect() as conn:
            linhas = (await conn.execute(select(assinaturas).order_by(assinaturas.c.id))).all()
        return [_assinatura(r) for r in linhas]

    async def assinaturas_do_usuario(self, usuario_id: int) -> list[Assinatura]:
        stmt = (
            select(assinaturas)
            .where(assinaturas.c.usuario_id == usuario_id)
            .order_by(assinaturas.c.id)
        )
        async with self._engine.connect() as conn:
            return [_assinatura(r) for r in (await conn.execute(stmt)).all()]

    async def anonimizar_dados(self, usuario_id: int) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                update(registros_acesso)
                .where(registros_acesso.c.usuario_id == usuario_id)
                .values(ip="0.0.0.0", user_agent="")  # noqa: S104
            )
            await conn.execute(
                update(sessoes)
                .where(sessoes.c.usuario_id == usuario_id)
                .values(ip="0.0.0.0", user_agent="")  # noqa: S104
            )
            await conn.execute(
                update(configuracoes_usuario)
                .where(configuracoes_usuario.c.usuario_id == usuario_id)
                .values(layout={}, modo="essencial")
            )
            await conn.execute(delete(tokens_conta).where(tokens_conta.c.usuario_id == usuario_id))
            await conn.execute(
                update(pagamentos)
                .where(pagamentos.c.usuario_id == usuario_id)
                .values(qr_code=None, qr_code_base64=None, ticket_url=None)
            )
            await conn.execute(
                update(cadastros)
                .where(cadastros.c.usuario_id == usuario_id)
                .values(consentimento_ip="")
            )
