"""Admin do negócio: métricas, saúde da plataforma e ferramentas LGPD (auditadas)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Query, Response

from sinais.api import esquemas_negocio as en
from sinais.api.dependencias import Admin, AdminMutacao, Svc
from sinais.api.erros import RESPOSTAS_ERRO
from sinais.api.rotas.negocio_comum import negocio, nomes_planos, pagamento_saida
from sinais.contas.servico import ErroConta, normalizar_email
from sinais.negocio.metricas import calcular_metricas
from sinais.negocio.saude import verificar_saude

rotas = APIRouter(prefix="/api/admin", tags=["administração"], responses=RESPOSTAS_ERRO)
ULTIMOS = 20


@rotas.get("/negocio", response_model=en.MetricasNegocio)
async def metricas(
    ctx: Admin, s: Svc, dias: Annotated[int, Query(ge=1, le=366)] = 30
) -> en.MetricasNegocio:
    n = negocio(s)
    usuarios = await s.contas.repo.listar_usuarios(None, None)
    pagamentos = await n.repo.listar_pagamentos()
    m = calcular_metricas(
        ctx.agora,
        dias,
        usuarios,
        await n.repo.listar_cadastros(),
        await n.repo.todas_assinaturas(),
        await s.contas.repo.listar_planos(),
        pagamentos,
    )
    avisos = []
    if not n.pagamentos.habilitado:
        avisos.append(
            "Mercado Pago não configurado (SINAIS_MP_ACCESS_TOKEN e SINAIS_MP_WEBHOOK_SEGREDO): "
            "o checkout está desligado e os planos aparecem sem botão de compra."
        )
    elif n.pagamentos.modo_teste:
        avisos.append("Mercado Pago com credenciais de TESTE: nenhum Pix é cobrado de verdade.")
    if not n.cadastro.habilitado:
        avisos.append(
            "E-mail não configurado (SINAIS_EMAIL_BACKEND): o autocadastro está desligado; só o "
            "admin cria contas."
        )
    emails = {u.id: u.email for u in usuarios}
    planos = await nomes_planos(s)
    recentes = sorted(pagamentos, key=lambda p: (p.criado_em, p.id), reverse=True)[:ULTIMOS]
    return en.MetricasNegocio(
        dias=m.dias,
        assinantes_ativos=m.assinantes_ativos,
        mrr_centavos=m.mrr_centavos,
        novos_clientes=m.novos_clientes,
        novos_cadastros=m.novos_cadastros,
        ativos_inicio=m.ativos_inicio,
        cancelados=m.cancelados,
        churn=m.churn,
        receita_centavos=m.receita_centavos,
        conversao=m.conversao,
        pagamentos_por_status={
            k: en.ContagemStatus(**v) for k, v in m.pagamentos_por_status.items()
        },
        avisos=avisos,
        ultimos_pagamentos=[
            en.PagamentoAdmin(
                **pagamento_saida(p, planos.get(p.plano_id)).model_dump(),
                usuario_id=p.usuario_id,
                email=emails.get(p.usuario_id),
                provedor_id=p.provedor_id,
            )
            for p in recentes
        ],
    )


@rotas.get("/saude", response_model=en.SaudeAdmin)
async def saude(ctx: Admin, s: Svc) -> en.SaudeAdmin:
    n = negocio(s)
    r = await verificar_saude(n.sondas)
    return en.SaudeAdmin(
        status=r["status"], versao=n.versao, t=ctx.agora, componentes=r["componentes"]
    )


@rotas.get("/lgpd/usuarios/{usuario_id}/exportar")
async def exportar(usuario_id: int, ctx: Admin, s: Svc) -> dict[str, Any]:
    """Exportação LGPD de um usuário (JSON). Auditada como ``lgpd.exportar``."""
    return await negocio(s).lgpd.exportar(ctx, usuario_id)


@rotas.post("/lgpd/usuarios/{usuario_id}/anonimizar", status_code=204)
async def anonimizar(
    usuario_id: int, corpo: en.AnonimizarEntrada, ctx: AdminMutacao, s: Svc
) -> Response:
    """Pedido de exclusão: anonimiza a conta. Confirmação: o e-mail atual da conta."""
    u = await s.contas.repo.usuario_por_id(usuario_id)
    if u is None:
        raise ErroConta(404, "usuario_inexistente", "Usuário não encontrado.")
    if normalizar_email(corpo.confirmacao) != u.email:
        raise ErroConta(422, "confirmacao_invalida", "Digite o e-mail da conta para confirmar.")
    await negocio(s).lgpd.anonimizar(ctx, usuario_id)
    return Response(status_code=204)
