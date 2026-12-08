"""``/api/alertas``: definições de alerta do próprio usuário (a avaliação roda no navegador)."""

from __future__ import annotations

from fastapi import APIRouter, Response

from sinais.alertas.repositorio import Alerta
from sinais.alertas.servico import NovoAlerta, ServicoAlertas
from sinais.api.dependencias import Assinante, AssinanteMutacao, Svc
from sinais.api.erros import RESPOSTAS_ERRO
from sinais.api.esquemas_ia import AlertaSaida
from sinais.api.rotas.mercado import exigir_ativo
from sinais.contas.autorizacao import pode_modo_avancado
from sinais.contas.contexto import Contexto
from sinais.contas.servico import ErroConta

rotas = APIRouter(prefix="/api/alertas", tags=["alertas"], responses=RESPOSTAS_ERRO)


def _servico(s: Svc, ctx: Contexto) -> ServicoAlertas:
    return ServicoAlertas(s.alertas, s.contas.contador.incrementar, lambda: ctx.agora)


def _saida(a: Alerta) -> AlertaSaida:
    return AlertaSaida(
        id=a.id, simbolo=a.simbolo, tipo=a.tipo, parametros=a.parametros, ativo=a.ativo,
        criado_em=a.criado_em, disparado_em=a.disparado_em,
    )  # fmt: skip


@rotas.get("", response_model=list[AlertaSaida])
async def listar(ctx: Assinante, s: Svc) -> list[AlertaSaida]:
    return [_saida(a) for a in await _servico(s, ctx).listar(ctx.usuario.id)]


@rotas.post("", response_model=AlertaSaida, status_code=201)
async def criar(corpo: NovoAlerta, ctx: AssinanteMutacao, s: Svc) -> AlertaSaida:
    exigir_ativo(ctx, s, corpo.simbolo)
    if corpo.tipo == "situacao" and not pode_modo_avancado(ctx):
        raise ErroConta(
            403, "recurso_nao_incluido", "As situações não estão incluídas no seu plano."
        )
    return _saida(await _servico(s, ctx).criar(ctx.usuario.id, corpo))


@rotas.post("/{id_}/disparado", response_model=AlertaSaida)
async def disparado(id_: str, ctx: AssinanteMutacao, s: Svc) -> AlertaSaida:
    return _saida(await _servico(s, ctx).marcar_disparado(ctx.usuario.id, id_))


@rotas.delete("/{id_}", status_code=204)
async def remover(id_: str, ctx: AssinanteMutacao, s: Svc) -> Response:
    await _servico(s, ctx).remover(ctx.usuario.id, id_)
    return Response(status_code=204)
