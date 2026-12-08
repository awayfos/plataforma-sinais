"""``/api/cadastro``: autocadastro, verificação de e-mail e redefinição de senha (públicas, com
limites por IP e e-mail). ``/api/eu/dados``: o titular baixa os próprios dados (LGPD)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, BackgroundTasks, Request, Response

from sinais.api import esquemas_negocio as en
from sinais.api.dependencias import Mutacao, Sessao, Svc, ip_cliente
from sinais.api.erros import RESPOSTAS_ERRO
from sinais.api.rotas.negocio_comum import negocio

rotas = APIRouter(prefix="/api/cadastro", tags=["cadastro"], responses=RESPOSTAS_ERRO)
rotas_eu = APIRouter(prefix="/api/eu", tags=["conta"], responses=RESPOSTAS_ERRO)

MSG_CADASTRO = (
    "Se o e-mail puder ser usado, você receberá um link de confirmação em instantes. "
    "Confira também a caixa de spam."
)
MSG_ESQUECI = "Se existir uma conta com este e-mail, enviaremos um link para criar uma nova senha."


@rotas.post("", response_model=en.Mensagem, status_code=202)
async def cadastrar(corpo: en.CadastroEntrada, request: Request, s: Svc) -> en.Mensagem:
    await negocio(s).cadastro.cadastrar(
        corpo.email,
        corpo.nome,
        corpo.senha,
        corpo.aceite_termos,
        ip_cliente(request, s),
        request.headers.get("user-agent", "")[:256],
    )
    return en.Mensagem(mensagem=MSG_CADASTRO)


@rotas.post("/verificar", status_code=204)
async def verificar(corpo: en.TokenEntrada, s: Svc) -> Response:
    await negocio(s).cadastro.verificar(corpo.token)
    return Response(status_code=204)


@rotas.get("/situacao", response_model=en.SituacaoCadastro)
async def situacao(ctx: Sessao, s: Svc) -> en.SituacaoCadastro:
    return en.SituacaoCadastro(
        email_verificado=await negocio(s).cadastro.verificado(ctx.usuario.id)
    )


@rotas.post("/reenviar", status_code=204)
async def reenviar(ctx: Mutacao, s: Svc) -> Response:
    await negocio(s).cadastro.reenviar_verificacao(ctx.usuario.id)
    return Response(status_code=204)


@rotas.post("/senha/esqueci", response_model=en.Mensagem, status_code=202)
async def esqueci(
    corpo: en.EsqueciEntrada, request: Request, s: Svc, fundo: BackgroundTasks
) -> en.Mensagem:
    # Busca e envio em segundo plano: o tempo da resposta não revela se a conta existe.
    await negocio(s).cadastro.esqueci(corpo.email, ip_cliente(request, s), fundo.add_task)
    return en.Mensagem(mensagem=MSG_ESQUECI)


@rotas.post("/senha/redefinir", status_code=204)
async def redefinir(corpo: en.RedefinirEntrada, request: Request, s: Svc) -> Response:
    await negocio(s).cadastro.redefinir(
        corpo.token,
        corpo.senha,
        ip_cliente(request, s),
        request.headers.get("user-agent", "")[:256],
    )
    return Response(status_code=204)


@rotas_eu.get("/dados")
async def meus_dados(ctx: Sessao, s: Svc) -> dict[str, Any]:
    """Exportação LGPD dos próprios dados (JSON)."""
    return await negocio(s).lgpd.exportar_proprios(ctx)
