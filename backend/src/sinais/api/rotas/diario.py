"""``/api/diario``: o diário de operações do próprio usuário (sessão + assinatura; mutações
com CSRF). Nenhuma rota recebe id de usuário: tudo vem da sessão. Nunca se pede credencial de
corretora."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request, Response

from sinais.api import esquemas_operacoes as eo
from sinais.api.dependencias import Assinante, AssinanteMutacao, Svc
from sinais.api.erros import RESPOSTAS_ERRO
from sinais.api.rotas.mercado import exigir_ativo
from sinais.api.visoes_operacoes import (
    DIRECAO_DE_ROTULO,
    expiracao_de,
    operacao_saida,
    preferencias_saida,
    previa_saida,
    print_saida,
    relatorio_saida,
    resumo_diario,
    risco_saida,
)
from sinais.contas.servico import ErroConta
from sinais.diario.imagens import LIMITE_PRINT
from sinais.diario.importacao import Mapeamento
from sinais.diario.modelos import Preferencias
from sinais.diario.servico import EntradaManual
from sinais.operacoes.liquidacao import ResultadoOperacao

rotas = APIRouter(prefix="/api/diario", tags=["diário"], responses=RESPOSTAS_ERRO)
Periodo = Annotated[int | None, Query(ge=0)]


@rotas.get("/operacoes", response_model=list[eo.Operacao])
async def listar(ctx: Assinante, s: Svc, inicio: Periodo = None, fim: Periodo = None) -> Any:
    return [operacao_saida(o) for o in await s.diario.listar(ctx.usuario.id, inicio, fim)]


@rotas.post("/entrei", response_model=eo.Operacao, status_code=201)
async def entrei(corpo: eo.EntreiEntrada, ctx: AssinanteMutacao, s: Svc) -> Any:
    """Um toque: horário do servidor, preço ao vivo, corretora/payout/valor das preferências."""
    exigir_ativo(ctx, s, corpo.simbolo)
    o = await s.diario.entrei(
        ctx.usuario.id,
        corpo.simbolo,
        DIRECAO_DE_ROTULO[corpo.direcao],
        expiracao_de(corpo.expiracao),
        corpo.sinal_id,
    )
    return operacao_saida(o)


@rotas.post("/operacoes", response_model=eo.Operacao, status_code=201)
async def criar(corpo: eo.OperacaoEntrada, ctx: AssinanteMutacao, s: Svc) -> Any:
    o = await s.diario.criar(
        ctx.usuario.id,
        EntradaManual(
            simbolo=corpo.simbolo, direcao=DIRECAO_DE_ROTULO[corpo.direcao],
            expiracao=expiracao_de(corpo.expiracao), corretora=corpo.corretora,
            entrada_t=corpo.entrada_t, valor_centavos=corpo.valor_centavos, payout=corpo.payout,
            resultado=ResultadoOperacao(corpo.resultado) if corpo.resultado else None,
            preco_entrada=Decimal(corpo.preco_entrada) if corpo.preco_entrada else None,
            nota=corpo.nota, setup=corpo.setup, print_id=corpo.print_id, sinal_id=corpo.sinal_id,
        ),
    )  # fmt: skip
    return operacao_saida(o)


@rotas.patch("/operacoes/{operacao_id}", response_model=eo.Operacao)
async def editar(operacao_id: int, corpo: eo.OperacaoEdicao, ctx: AssinanteMutacao, s: Svc) -> Any:
    campos: dict[str, Any] = {}
    for nome in corpo.model_fields_set:
        valor = getattr(corpo, nome)
        if nome == "direcao" and valor is not None:
            valor = DIRECAO_DE_ROTULO[valor]
        elif nome == "expiracao" and valor is not None:
            valor = expiracao_de(valor)
        elif nome == "resultado":
            valor = ResultadoOperacao(valor) if valor is not None else None
        elif nome == "preco_entrada" and valor is not None:
            valor = Decimal(valor)
        elif valor is None and nome not in ("print_id", "preco_entrada"):
            raise ErroConta(422, "validacao", f"Dados inválidos em: {nome}.")
        campos[nome] = valor
    return operacao_saida(await s.diario.editar(ctx.usuario.id, operacao_id, campos))


@rotas.delete("/operacoes/{operacao_id}", status_code=204)
async def apagar(operacao_id: int, ctx: AssinanteMutacao, s: Svc) -> Response:
    await s.diario.apagar(ctx.usuario.id, operacao_id)
    return Response(status_code=204)


@rotas.delete("", response_model=eo.Apagadas)
async def apagar_tudo(ctx: AssinanteMutacao, s: Svc) -> Any:
    """Apaga o diário inteiro do usuário (operações, prints e preferências; LGPD)."""
    return eo.Apagadas(apagadas=await s.diario.apagar_tudo(ctx.usuario.id))


@rotas.get("/estatisticas", response_model=eo.ResumoDiario)
async def estatisticas(ctx: Assinante, s: Svc, inicio: Periodo = None, fim: Periodo = None) -> Any:
    return resumo_diario(await s.diario.estatisticas(ctx.usuario.id, inicio, fim))


@rotas.get("/relatorio-semanal", response_model=eo.RelatorioSemanal)
async def relatorio(ctx: Assinante, s: Svc) -> Any:
    return relatorio_saida(await s.diario.relatorio_semanal(ctx.usuario.id))


@rotas.get("/risco", response_model=eo.EstadoRisco)
async def risco(ctx: Assinante, s: Svc) -> Any:
    return risco_saida(await s.diario.risco(ctx.usuario.id))


@rotas.get("/preferencias", response_model=eo.Preferencias)
async def preferencias(ctx: Assinante, s: Svc) -> Any:
    return preferencias_saida(await s.diario.preferencias(ctx.usuario.id))


@rotas.put("/preferencias", response_model=eo.Preferencias)
async def salvar_preferencias(corpo: eo.PreferenciasEntrada, ctx: AssinanteMutacao, s: Svc) -> Any:
    p = await s.diario.salvar_preferencias(ctx.usuario.id, Preferencias(**corpo.model_dump()))
    return preferencias_saida(p)


def _mapeamento(m: eo.MapeamentoColunas) -> Mapeamento:
    try:
        return Mapeamento(dict(m.colunas), m.cabecalho, m.expiracao_padrao)
    except ValueError as erro:
        raise ErroConta(422, "mapeamento_invalido", f"Mapeamento de colunas: {erro}.") from None


@rotas.post("/importar/previa", response_model=eo.Previa)
async def previa(corpo: eo.ImportacaoEntrada, ctx: AssinanteMutacao, s: Svc) -> Any:
    """Prévia linha a linha (nada é gravado além do mapeamento, salvo por corretora)."""
    linhas = await s.diario.previa(
        ctx.usuario.id, corpo.corretora, corpo.texto, _mapeamento(corpo.mapeamento)
    )
    return previa_saida(linhas)


@rotas.post("/importar", response_model=eo.ResultadoImportacao)
async def importar(corpo: eo.ImportacaoEntrada, ctx: AssinanteMutacao, s: Svc) -> Any:
    r = await s.diario.importar(
        ctx.usuario.id,
        corpo.corretora,
        corpo.texto,
        _mapeamento(corpo.mapeamento),
        corpo.print_id,
    )
    return eo.ResultadoImportacao(importadas=r.importadas, ignoradas=r.ignoradas)


async def _ler_corpo_limitado(request: Request) -> bytes:
    tamanho = request.headers.get("content-length")
    if tamanho is not None and tamanho.isdigit() and int(tamanho) > LIMITE_PRINT:
        raise ErroConta(422, "print_grande", "O print deve ter no máximo 2 MB.")
    partes = bytearray()
    async for pedaco in request.stream():
        partes.extend(pedaco)
        if len(partes) > LIMITE_PRINT:
            raise ErroConta(422, "print_grande", "O print deve ter no máximo 2 MB.")
    return bytes(partes)


@rotas.post(
    "/prints",
    response_model=eo.Print,
    status_code=201,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "image/png": {"schema": {"type": "string", "format": "binary"}},
                "image/jpeg": {"schema": {"type": "string", "format": "binary"}},
            },
        }
    },
)
async def enviar_print(request: Request, ctx: AssinanteMutacao, s: Svc) -> Any:
    """Corpo = os bytes da imagem (PNG ou JPEG, até 2 MB), conferidos pelos bytes mágicos."""
    dados = await _ler_corpo_limitado(request)
    return print_saida(await s.diario.salvar_print(ctx.usuario.id, dados))


@rotas.get("/prints", response_model=list[eo.Print])
async def listar_prints(ctx: Assinante, s: Svc) -> Any:
    return [print_saida(p) for p in await s.diario.repo.listar_prints(ctx.usuario.id)]


@rotas.get(
    "/prints/{print_id}",
    response_class=Response,
    responses={200: {"content": {"image/png": {}, "image/jpeg": {}}}},
)
async def obter_print(print_id: int, ctx: Assinante, s: Svc) -> Response:
    p, dados = await s.diario.obter_print(ctx.usuario.id, print_id)
    extensao = "png" if p.tipo == "image/png" else "jpg"
    return Response(
        content=dados,
        media_type=p.tipo,
        headers={
            "Content-Disposition": f'attachment; filename="print-{p.id}.{extensao}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@rotas.get("/exportar.csv", response_class=Response, responses={200: {"content": {"text/csv": {}}}})
async def exportar(ctx: Assinante, s: Svc) -> Response:
    return Response(
        content=await s.diario.csv(ctx.usuario.id),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="diario.csv"'},
    )
