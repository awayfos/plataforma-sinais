"""``/api/admin``: modo sombra (todos os sinais ao vivo, inclusive os não públicos), resumo
por estratégia com Wilson, alertas do monitor e o agregado anonimizado dos diários."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response

from sinais.api import esquemas_operacoes as eo
from sinais.api.dependencias import Admin, AdminMutacao, Svc
from sinais.api.erros import RESPOSTAS_ERRO
from sinais.api.visoes_operacoes import alerta_saida, resumo_sombra, sinal_ao_vivo
from sinais.contas.servico import ErroConta
from sinais.core.dominio import EXPIRACAO_POR_ROTULO, Expiracao
from sinais.corretoras.regras import EXNOVA
from sinais.diario.servico import MINIMO_USUARIOS_AGREGADO
from sinais.operacoes.modelos import EstadoEstrategia
from sinais.operacoes.resumo import resumir_contagens

rotas = APIRouter(prefix="/api/admin", tags=["administração"], responses=RESPOSTAS_ERRO)


@rotas.get("/sombra/sinais", response_model=list[eo.SinalAoVivo])
async def sinais_sombra(
    ctx: Admin,
    s: Svc,
    simbolo: Annotated[str | None, Query(min_length=1, max_length=32)] = None,
    modo: Literal["sombra", "publico"] | None = None,
    limite: Annotated[int, Query(ge=1, le=1000)] = 200,
) -> list[eo.SinalAoVivo]:
    lista = await s.sinais.listar(modo, [simbolo] if simbolo else None, None, None, limite)
    return [sinal_ao_vivo(x) for x in lista]


@rotas.get("/sombra/resumo", response_model=list[eo.LinhaResumoSombra])
async def resumo(ctx: Admin, s: Svc) -> list[eo.LinhaResumoSombra]:
    """Taxa de acerto por estratégia × ativo × expiração × modo, com Wilson 95% (total e dos
    últimos 100 decididos) contra o equilíbrio do payout vigente da Exnova."""
    payouts = {
        (i.simbolo, EXPIRACAO_POR_ROTULO[i.expiracao]): i.payout
        for i in await s.admin.payouts("exnova")
    }

    def payout(simbolo: str, e: Expiracao) -> float:
        return payouts.get((simbolo, e), EXNOVA.payout[e])

    linhas = resumir_contagens(await s.sinais.resumo(), payout)
    saida = []
    for r in linhas:
        estado = await s.sinais.estado(r.estrategia, r.simbolo, EXPIRACAO_POR_ROTULO[r.expiracao])
        saida.append(resumo_sombra(r, estado.ligada if estado is not None else True))
    return saida


@rotas.post("/sombra/rearmar", status_code=204)
async def rearmar(corpo: eo.Rearme, ctx: AdminMutacao, s: Svc) -> Response:
    """Religa uma estratégia desligada pelo monitor e zera a janela dele (só os sinais decididos
    daqui em diante contam). Auditado."""
    expiracao = EXPIRACAO_POR_ROTULO[corpo.expiracao]
    atual = await s.sinais.estado(corpo.estrategia, corpo.simbolo, expiracao)
    if atual is None:
        raise ErroConta(404, "nao_encontrado", "Estratégia sem estado registrado.")
    novo = EstadoEstrategia(
        corpo.estrategia, corpo.simbolo, expiracao, ligada=True,
        motivo="rearmada pelo admin", alerta_ativo=False, atualizado_em=ctx.agora,
        rearmado_em=ctx.agora,
    )  # fmt: skip
    await s.sinais.definir_estado(novo)
    await s.admin.auditar(
        ctx,
        "estrategia.rearmar",
        f"estrategia:{corpo.estrategia}:{corpo.simbolo}:{corpo.expiracao}",
        {"ligada": atual.ligada, "motivo": atual.motivo, "rearmado_em": atual.rearmado_em},
        {"ligada": True, "motivo": novo.motivo, "rearmado_em": ctx.agora},
    )
    return Response(status_code=204)


@rotas.get("/alertas", response_model=list[eo.AlertaAdmin])
async def alertas(ctx: Admin, s: Svc) -> list[eo.AlertaAdmin]:
    return [alerta_saida(a) for a in await s.sinais.alertas(200)]


@rotas.get("/diario/agregado", response_model=eo.AgregadoDiario)
async def agregado_diario(ctx: Admin, s: Svc) -> eo.AgregadoDiario:
    """Só quem consentiu, sem nenhum dado individual; grupos com menos de 5 usuários ocultos."""
    a = await s.diario.agregado_admin()
    return eo.AgregadoDiario(
        usuarios_consentidos=a.usuarios_consentidos,
        minimo_usuarios=MINIMO_USUARIOS_AGREGADO,
        grupos=[eo.GrupoAgregado.model_validate(g, from_attributes=True) for g in a.grupos],
        ocultos=a.ocultos,
    )
