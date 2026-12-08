"""``/api/telegram``: ligação da conta, preferências, contato (LGPD), webhook e admin do canal."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Header, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from sinais.api.dependencias import Admin, AdminMutacao, Mutacao, Sessao, Svc
from sinais.api.erros import RESPOSTAS_ERRO
from sinais.api.servicos import Servicos
from sinais.contas.servico import ErroConta
from sinais.telegram.modelos import Contato, Post
from sinais.telegram.servico_api import ServicoTelegramApi

rotas = APIRouter(tags=["telegram"], responses=RESPOSTAS_ERRO)


class _Saida(BaseModel):
    model_config = ConfigDict(frozen=True)


class EstadoTelegram(_Saida):
    disponivel: bool
    aviso: str | None
    vinculado: bool
    vinculado_em: int | None
    pausado: bool
    tipos: dict[str, bool]
    silencio_inicio: int | None
    silencio_fim: int | None


class LigacaoTelegram(_Saida):
    url: str
    expira_em: int


class PreferenciasTelegram(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tipos: dict[str, bool] | None = None
    # Ambos nulos = sem silêncio; omitir os dois = não altera.
    silencio_inicio: Annotated[int | None, Field(ge=0, le=23)] = None
    silencio_fim: Annotated[int | None, Field(ge=0, le=23)] = None
    altera_silencio: bool = False
    pausado: bool | None = None


class ContatoMensagensSaida(_Saida):
    telefone: str | None
    consentimento: bool
    consentimento_em: int | None
    revogado_em: int | None


class ContatoMensagensEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")
    telefone: Annotated[str | None, Field(max_length=32)] = None
    consentimento: bool


class StatusTelegramAdmin(_Saida):
    ativo: bool
    aviso: str | None
    modo: str | None
    bot: str | None
    canal_configurado: bool
    admin_configurado: bool


class PostCanalEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")
    texto: Annotated[str, Field(min_length=1, max_length=4000)]
    agendado_para: int | None = None  # ms UTC; omitido = enviar já


class PostCanalSaida(_Saida):
    id: int
    texto: str
    agendado_para: int
    status: str
    criado_em: int
    enviado_em: int | None


class PreviaPostCanal(_Saida):
    html: str
    caracteres: int


def _svc(s: Servicos) -> ServicoTelegramApi:
    if s.telegram is None:
        raise ErroConta(503, "indisponivel", "Recurso indisponível neste servidor.")
    return s.telegram  # type: ignore[no-any-return]


def _post(p: Post) -> PostCanalSaida:
    return PostCanalSaida(
        id=p.id, texto=p.texto, agendado_para=p.agendado_para, status=p.status,
        criado_em=p.criado_em, enviado_em=p.enviado_em,
    )  # fmt: skip


def _contato(c: Contato | None) -> ContatoMensagensSaida:
    if c is None:
        return ContatoMensagensSaida(
            telefone=None, consentimento=False, consentimento_em=None, revogado_em=None
        )
    return ContatoMensagensSaida(
        telefone=c.telefone, consentimento=c.consentimento,
        consentimento_em=c.consentimento_em, revogado_em=c.revogado_em,
    )  # fmt: skip


@rotas.get("/api/telegram", response_model=EstadoTelegram)
async def estado(ctx: Sessao, s: Svc) -> dict[str, Any]:
    return await _svc(s).estado(ctx.usuario.id)


@rotas.post("/api/telegram/ligacao", response_model=LigacaoTelegram)
async def ligar(ctx: Mutacao, s: Svc) -> LigacaoTelegram:
    url, expira = await _svc(s).gerar_ligacao(ctx.usuario.id)
    return LigacaoTelegram(url=url, expira_em=expira)


@rotas.delete("/api/telegram", status_code=204)
async def desvincular(ctx: Mutacao, s: Svc) -> Response:
    await _svc(s).desvincular(ctx.usuario.id)
    return Response(status_code=204)


@rotas.patch("/api/telegram/preferencias", response_model=EstadoTelegram)
async def preferencias(corpo: PreferenciasTelegram, ctx: Mutacao, s: Svc) -> dict[str, Any]:
    svc = _svc(s)
    silencio: tuple[int, int] | None | bool = False
    if corpo.altera_silencio:
        if (corpo.silencio_inicio is None) != (corpo.silencio_fim is None):
            raise ErroConta(422, "validacao", "Informe início e fim do silêncio, ou nenhum.")
        ini, fim = corpo.silencio_inicio, corpo.silencio_fim
        silencio = None if ini is None or fim is None else (ini, fim)
    await svc.preferencias(ctx.usuario.id, corpo.tipos, silencio, corpo.pausado)
    return await svc.estado(ctx.usuario.id)


@rotas.get("/api/eu/contato", response_model=ContatoMensagensSaida)
async def ler_contato(ctx: Sessao, s: Svc) -> ContatoMensagensSaida:
    return _contato(await _svc(s).contato(ctx.usuario.id))


@rotas.put("/api/eu/contato", response_model=ContatoMensagensSaida)
async def salvar_contato(
    corpo: ContatoMensagensEntrada, ctx: Mutacao, s: Svc
) -> ContatoMensagensSaida:
    c = await _svc(s).salvar_contato(ctx.usuario.id, corpo.telefone, corpo.consentimento)
    return _contato(c)


@rotas.post("/api/telegram/webhook", status_code=204, include_in_schema=False)
async def webhook(
    request: Request,
    s: Svc,
    segredo: Annotated[str | None, Header(alias="X-Telegram-Bot-Api-Secret-Token")] = None,
) -> Response:
    corpo = (await request.body())[:65536].decode("utf-8", "replace")
    await _svc(s).receber_webhook(segredo, corpo)
    return Response(status_code=204)


@rotas.get("/api/admin/telegram", response_model=StatusTelegramAdmin)
async def status_admin(ctx: Admin, s: Svc) -> dict[str, Any]:
    return await _svc(s).status()


@rotas.post("/api/admin/telegram/previa", response_model=PreviaPostCanal)
async def previa(corpo: PostCanalEntrada, ctx: Admin, s: Svc) -> PreviaPostCanal:
    html = _svc(s).previa(corpo.texto)
    return PreviaPostCanal(html=html, caracteres=len(html))


@rotas.get("/api/admin/telegram/posts", response_model=list[PostCanalSaida])
async def listar_posts(ctx: Admin, s: Svc) -> list[PostCanalSaida]:
    return [_post(p) for p in await _svc(s).posts()]


@rotas.post("/api/admin/telegram/posts", response_model=PostCanalSaida, status_code=201)
async def criar_post(corpo: PostCanalEntrada, ctx: AdminMutacao, s: Svc) -> PostCanalSaida:
    return _post(await _svc(s).agendar(corpo.texto, corpo.agendado_para, ctx.usuario.id))


@rotas.delete("/api/admin/telegram/posts/{id_}", status_code=204)
async def cancelar_post(id_: int, ctx: AdminMutacao, s: Svc) -> Response:
    await _svc(s).cancelar_post(id_)
    return Response(status_code=204)
