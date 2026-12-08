"""Pagamentos Pix: checkout, consulta, webhook idempotente, ativação/renovação e estorno.

Regras:

- O status vem sempre da API do provedor (``consultar``), nunca do corpo do webhook. O webhook
  só é aceito com assinatura válida.
- Idempotência: a nossa ``referencia`` (uuid) é a chave de idempotência no provedor e o
  ``external_reference`` do pagamento. Aprovar duas vezes não cria duas assinaturas (o
  repositório liga a assinatura ao pagamento numa transação).
- Aprovado → assinatura de ``agora`` até ``max(agora, fim vigente) + duração do plano`` (os
  dias restantes são somados; um plano novo vale a partir de agora).
- Estorno ou contestação → a assinatura criada por aquele pagamento termina agora. As demais
  (pagas por outros Pix) continuam.
- Valor ou referência diferentes do esperado → não ativa e registra ``divergencia``.
- Sem webhook (ex.: desenvolvimento sem URL pública), a tela do cliente consulta o status; o
  backend consulta o provedor no máximo a cada ``consulta_min_ms``.
"""

from __future__ import annotations

import uuid
from typing import Literal

from sinais.contas.contexto import Contexto
from sinais.contas.servico import ErroConta, ServicoContas
from sinais.logs import obter_logger
from sinais.negocio.cadastro import ServicoCadastro
from sinais.negocio.mercadopago import (
    ErroProvedor,
    PagamentoMp,
    PortaPagamentos,
    assinatura_webhook_valida,
    mapear_status,
    webhook_recente,
)
from sinais.negocio.modelos import (
    REVERTIDOS,
    NovoPagamento,
    Pagamento,
    StatusPagamento,
)
from sinais.negocio.repositorio import RepositorioNegocio

_log = obter_logger(__name__)
_DIA_MS = 86_400_000
PROVEDOR = "mercadopago"
ROTA_WEBHOOK = "/api/pagamentos/webhook/mercadopago"
CHECKOUTS_POR_HORA = 10
_P = StatusPagamento


class ServicoPagamentos:
    def __init__(
        self,
        repo: RepositorioNegocio,
        contas: ServicoContas,
        cadastro: ServicoCadastro,
        provedor: PortaPagamentos | None,
        url_publica: str,
        segredo_webhook: str | None,
        validade_pix_ms: int = 30 * 60_000,
        consulta_min_ms: int = 10_000,
    ) -> None:
        self._repo = repo
        self._contas = contas
        self._cadastro = cadastro
        self._mp = provedor
        self._url = url_publica.rstrip("/")
        self._segredo = segredo_webhook
        self._validade = validade_pix_ms
        self._consulta_min = consulta_min_ms

    @property
    def habilitado(self) -> bool:
        return self._mp is not None

    @property
    def modo_teste(self) -> bool:
        return bool(getattr(self._mp, "teste", False))

    def _agora(self) -> int:
        return self._contas.relogio.agora_ms()

    def _exigir_provedor(self) -> PortaPagamentos:
        if self._mp is None:
            raise ErroConta(404, "pagamentos_desligados", "Pagamentos indisponíveis no momento.")
        return self._mp

    # -------------------------------------------------------------- checkout
    async def checkout(self, ctx: Contexto, plano_id: int) -> Pagamento:
        mp = self._exigir_provedor()
        if ctx.admin:
            raise ErroConta(
                422, "admin_nao_compra", "Contas de administrador não precisam de assinatura."
            )
        if not await self._cadastro.verificado(ctx.usuario.id):
            raise ErroConta(
                403,
                "email_nao_verificado",
                "Confirme seu e-mail antes de assinar (veja o link que enviamos).",
            )
        plano = await self._contas.repo.plano(plano_id)
        if plano is None or not plano.ativo or plano.preco_centavos <= 0:
            raise ErroConta(422, "plano_indisponivel", "Este plano não está à venda.")
        agora = self._agora()
        meus = await self._repo.pagamentos_do_usuario(ctx.usuario.id)
        for p in meus:
            if (
                p.plano_id == plano.id
                and p.status is _P.PENDENTE
                and p.qr_code
                and p.valor_centavos == plano.preco_centavos
                and (p.expira_em or 0) > agora + 2 * 60_000
            ):
                return p
        if sum(1 for p in meus if p.criado_em > agora - 3_600_000) >= CHECKOUTS_POR_HORA:
            raise ErroConta(429, "muitas_tentativas", "Muitas cobranças criadas. Aguarde um pouco.")
        p = await self._repo.criar_pagamento(
            NovoPagamento(
                uuid.uuid4().hex, ctx.usuario.id, plano.id, plano.preco_centavos, PROVEDOR, agora
            )
        )
        expira = agora + self._validade
        try:
            pix = await mp.criar_pix(
                referencia=p.referencia,
                valor_centavos=p.valor_centavos,
                descricao=f"RAVORA — {plano.nome} ({plano.duracao_dias} dias)",
                email=ctx.usuario.email,
                nome=ctx.usuario.nome,
                expira_em=expira,
                notification_url=self._url + ROTA_WEBHOOK,
            )
        except ErroProvedor as erro:
            await self._repo.mudar_status(p.id, frozenset({_P.PENDENTE}), _P.CANCELADO, agora)
            await self._repo.registrar_evento(
                p.id, agora, "checkout", "erro_provedor", {"erro": str(erro)}
            )
            raise ErroConta(
                502,
                "pagamento_indisponivel",
                "Não foi possível gerar o Pix agora. Tente de novo em instantes.",
            ) from None
        await self._repo.atualizar_pagamento(
            p.id,
            {
                "provedor_id": pix.provedor_id,
                "qr_code": pix.qr_code,
                "qr_code_base64": pix.qr_code_base64,
                "ticket_url": pix.ticket_url or None,
                "expira_em": expira,
                "consultado_em": agora,
            },
        )
        await self._repo.registrar_evento(
            p.id, agora, "checkout", "pendente", {"provedor_id": pix.provedor_id}
        )
        _log.info("pagamento.checkout", extra={"campos": {"pagamento_id": p.id}})
        return await self._repo.pagamento(p.id) or p

    # -------------------------------------------------------------- consultas
    async def meus_pagamentos(self, ctx: Contexto) -> list[Pagamento]:
        return await self._repo.pagamentos_do_usuario(ctx.usuario.id)

    async def meu_pagamento(self, ctx: Contexto, pagamento_id: int) -> Pagamento:
        p = await self._repo.pagamento(pagamento_id)
        if p is None or p.usuario_id != ctx.usuario.id:
            raise ErroConta(404, "pagamento_inexistente", "Pagamento não encontrado.")
        agora = self._agora()
        if (
            self._mp is not None
            and p.status is _P.PENDENTE
            and p.provedor_id
            and agora - (p.consultado_em or 0) >= self._consulta_min
        ):
            await self._repo.atualizar_pagamento(p.id, {"consultado_em": agora})
            try:
                await self._aplicar(p, await self._mp.consultar(p.provedor_id), "consulta")
            except ErroProvedor:
                pass
            p = await self._repo.pagamento(pagamento_id) or p
        return p

    # ---------------------------------------------------------------- webhook
    async def webhook(
        self,
        tipo: str | None,
        data_id: str | None,
        x_signature: str | None,
        x_request_id: str | None,
    ) -> Literal["processado", "ignorado"]:
        mp = self._exigir_provedor()
        if (
            not self._segredo
            or not assinatura_webhook_valida(self._segredo, x_signature, x_request_id, data_id)
            or not webhook_recente(x_signature, self._agora())
        ):
            _log.warning("pagamento.webhook_assinatura_invalida")
            raise ErroConta(401, "assinatura_invalida", "Assinatura do webhook inválida.")
        if tipo != "payment" or not data_id:
            return "ignorado"
        try:
            dados = await mp.consultar(data_id)
        except ErroProvedor:
            # 5xx: o Mercado Pago reenvia a notificação depois.
            raise ErroConta(
                503, "provedor_indisponivel", "Provedor indisponível; tente depois."
            ) from None
        p = (
            await self._repo.pagamento_por_referencia(dados.external_reference)
            if dados.external_reference
            else None
        )
        if p is None:
            _log.info("pagamento.webhook_alheio", extra={"campos": {"provedor_id": dados.id}})
            return "ignorado"
        await self._aplicar(p, dados, "webhook")
        return "processado"

    # -------------------------------------------------------------- transições
    async def _aplicar(self, p: Pagamento, mp: PagamentoMp, origem: str) -> None:
        agora = self._agora()
        if (
            mp.external_reference != p.referencia
            or mp.valor_centavos != p.valor_centavos
            or (p.provedor_id is not None and p.provedor_id != mp.id)
        ):
            await self._repo.registrar_evento(
                p.id,
                agora,
                origem,
                "divergencia",
                {"provedor_id": mp.id, "valor_centavos": mp.valor_centavos},
            )
            _log.error("pagamento.divergencia", extra={"campos": {"pagamento_id": p.id}})
            return
        expirou = p.expira_em is not None and agora >= p.expira_em
        novo = mapear_status(mp.status, expirou)
        detalhe = {"status_provedor": mp.status, "detalhe": mp.status_detail}
        if novo is _P.APROVADO:
            plano = await self._contas.repo.plano(p.plano_id)
            duracao = (plano.duracao_dias if plano else 30) * _DIA_MS
            a = await self._repo.aprovar_e_ativar(p.id, agora, duracao, "pix")
            if a is not None:
                await self._repo.registrar_evento(
                    p.id,
                    agora,
                    origem,
                    "aprovado",
                    {**detalhe, "assinatura_id": a.id, "fim": a.fim},
                )
                _log.info("pagamento.aprovado", extra={"campos": {"pagamento_id": p.id}})
        elif novo in REVERTIDOS:
            if p.status not in REVERTIDOS:
                a = await self._repo.reverter(p.id, novo, agora)
                await self._repo.registrar_evento(
                    p.id,
                    agora,
                    origem,
                    novo.value,
                    {**detalhe, "assinatura_encerrada": a.id if a else None},
                )
                _log.warning("pagamento.revertido", extra={"campos": {"pagamento_id": p.id}})
        elif novo is _P.EM_DISPUTA:
            if await self._repo.mudar_status(p.id, frozenset({_P.APROVADO}), novo, agora):
                await self._repo.registrar_evento(p.id, agora, origem, novo.value, detalhe)
        elif novo is not _P.PENDENTE:
            if await self._repo.mudar_status(p.id, frozenset({_P.PENDENTE}), novo, agora):
                await self._repo.registrar_evento(p.id, agora, origem, novo.value, detalhe)
