"""``/api/pagamentos``: Pix pelo Mercado Pago (checkout, consulta, webhook)."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Request

from sinais.api import esquemas_negocio as en
from sinais.api.dependencias import Mutacao, Sessao, Svc
from sinais.api.erros import RESPOSTAS_ERRO
from sinais.api.rotas.negocio_comum import negocio, nomes_planos, pagamento_saida

rotas = APIRouter(prefix="/api/pagamentos", tags=["pagamentos"], responses=RESPOSTAS_ERRO)
CORPO_MAXIMO = 16 * 1024


@rotas.post("/pix", response_model=en.PagamentoSaida, status_code=201)
async def criar_pix(corpo: en.CheckoutEntrada, ctx: Mutacao, s: Svc) -> en.PagamentoSaida:
    p = await negocio(s).pagamentos.checkout(ctx, corpo.plano_id)
    return pagamento_saida(p, (await nomes_planos(s)).get(p.plano_id))


@rotas.get("", response_model=list[en.PagamentoSaida])
async def meus_pagamentos(ctx: Sessao, s: Svc) -> list[en.PagamentoSaida]:
    nomes = await nomes_planos(s)
    return [
        pagamento_saida(p, nomes.get(p.plano_id))
        for p in await negocio(s).pagamentos.meus_pagamentos(ctx)
    ]


@rotas.get("/{pagamento_id}", response_model=en.PagamentoSaida)
async def meu_pagamento(pagamento_id: int, ctx: Sessao, s: Svc) -> en.PagamentoSaida:
    p = await negocio(s).pagamentos.meu_pagamento(ctx, pagamento_id)
    return pagamento_saida(p, (await nomes_planos(s)).get(p.plano_id))


@rotas.post("/webhook/mercadopago", response_model=en.ResultadoWebhook)
async def webhook_mercadopago(request: Request, s: Svc) -> en.ResultadoWebhook:
    """Notificação do Mercado Pago. Exige ``x-signature`` válida; o status é sempre relido na
    API do Mercado Pago (o corpo da notificação não é confiado)."""
    q = request.query_params
    corpo: dict[str, Any] = {}
    bruto = await request.body()
    if bruto and len(bruto) <= CORPO_MAXIMO:
        try:
            lido = json.loads(bruto)
            corpo = lido if isinstance(lido, dict) else {}
        except ValueError:
            corpo = {}
    bruto_dados = corpo.get("data")
    dados: dict[str, Any] = bruto_dados if isinstance(bruto_dados, dict) else {}
    data_id = q.get("data.id") or q.get("id") or (str(dados["id"]) if dados.get("id") else None)
    tipo = q.get("type") or q.get("topic") or corpo.get("type")
    resultado = await negocio(s).pagamentos.webhook(
        str(tipo) if tipo else None,
        data_id,
        request.headers.get("x-signature"),
        request.headers.get("x-request-id"),
    )
    return en.ResultadoWebhook(resultado=resultado)
