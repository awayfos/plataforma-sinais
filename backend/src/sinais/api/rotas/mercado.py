"""Rotas de dados de mercado: exigem sessão, assinatura ativa e o ativo no plano."""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query

from sinais.analise.camadas import montar_camadas_tempo
from sinais.api import esquemas as e
from sinais.api import esquemas_derivativos as ed
from sinais.api import esquemas_operacoes as eo
from sinais.api.dependencias import Assinante, Svc
from sinais.api.derivativos import montar_derivativos
from sinais.api.erros import RESPOSTAS_ERRO
from sinais.api.servicos import NOMES_ATIVOS, Servicos
from sinais.api.sinais_ao_vivo import EXPIRACOES, sinais_para
from sinais.api.ticker import JANELA_MINUTOS, ticker_24h
from sinais.api.visoes import candle_saida
from sinais.api.visoes_operacoes import sinal_ao_vivo, sinal_historico
from sinais.contas.autorizacao import (
    ativos_permitidos,
    expiracoes_permitidas,
    pode_modo_avancado,
    pode_ver_ativo,
)
from sinais.contas.contexto import Contexto
from sinais.contas.servico import ErroConta
from sinais.core.calendario import calendario_para
from sinais.core.dominio import ROTULOS_EXPIRACAO, TempoGrafico
from sinais.features.snapshot import JANELA_AO_VIVO_1M
from sinais.operacoes.modelos import PUBLICO
from sinais.situacoes.ao_vivo import AVISO as AVISO_SITUACOES

rotas = APIRouter(prefix="/api", tags=["mercado"], responses=RESPOSTAS_ERRO)
LIMITE_CANDLES = 1500
#: Períodos do tempo gráfico usados para calcular as camadas (janela da análise por tempo).
PERIODOS_CAMADAS = 300


def periodos_camadas(tg: TempoGrafico) -> int:
    """Períodos usados nas camadas de ``tg``: a mesma janela de tempo que a análise de 1m.

    Com 300 períodos fixos, o 15m olhava só ~3 dias (contra ~12 do 1m) e quase nunca juntava os 2
    toques mínimos de uma zona; os maiores mantêm o piso de 300 e nenhum passa do limite da API.
    """
    minutos = max(1, tg.duracao_ms // 60_000)
    return max(PERIODOS_CAMADAS, min(LIMITE_CANDLES, JANELA_AO_VIVO_1M // minutos))


Simbolo = Annotated[str, Query(min_length=1, max_length=32)]


def exigir_ativo(ctx: Contexto, s: Servicos, simbolo: str) -> str:
    if simbolo not in s.simbolos:
        raise ErroConta(404, "ativo_desconhecido", "Ativo não encontrado.")
    if not pode_ver_ativo(ctx, simbolo):
        raise ErroConta(403, "ativo_nao_incluido", "Este ativo não está incluído no seu plano.")
    return simbolo


@rotas.get("/ativos", response_model=list[e.Ativo])
async def ativos(ctx: Assinante, s: Svc) -> list[e.Ativo]:
    return [
        e.Ativo(
            simbolo=a.simbolo,
            nome=NOMES_ATIVOS.get(a.simbolo, a.simbolo),
            classe=a.classe.value,
            aberto=calendario_para(a).aberto(ctx.agora),
            precisao_preco=a.precisao_preco,
            tick=e.decimal_texto(Decimal(1).scaleb(-a.precisao_preco)),
        )
        for a in s.ativos
        if pode_ver_ativo(ctx, a.simbolo)
    ]


@rotas.get("/candles", response_model=list[e.CandleSaida])
async def candles(
    ctx: Assinante,
    s: Svc,
    simbolo: Simbolo,
    tg: e.TempoGraficoRotulo = "1m",
    ate: Annotated[int | None, Query(ge=0)] = None,
    limite: Annotated[int, Query(ge=1, le=LIMITE_CANDLES)] = 500,
) -> list[e.CandleSaida]:
    exigir_ativo(ctx, s, simbolo)
    lista = await s.mercado.candles(
        simbolo, TempoGrafico(tg), ate if ate is not None else ctx.agora, limite, ctx.agora
    )
    return [candle_saida(v.candle, v.minutos) for v in lista]


@rotas.get("/ticker24h", response_model=e.Ticker24h, responses={404: {"model": e.RespostaErro}})
async def ticker24h(ctx: Assinante, s: Svc, simbolo: Simbolo) -> e.Ticker24h:
    """Estatísticas de 24 h (máxima, mínima, volume, variação). Ao vivo: canal ``ticker:SIMB``."""
    exigir_ativo(ctx, s, simbolo)
    dados = s.velas.ticker(simbolo) if s.velas is not None else None
    if dados is None:
        # Sem velas ao vivo (ou sem negócio ainda): só os 1m fechados do banco.
        lista = await s.mercado.candles(
            simbolo, TempoGrafico.M1, ctx.agora, JANELA_MINUTOS, ctx.agora
        )
        dados = ticker_24h(simbolo, [v.candle for v in lista], None, ctx.agora)
    if dados is None:
        raise ErroConta(404, "ticker_indisponivel", "Sem negócios nas últimas 24 h.")
    return e.Ticker24h.model_validate(dados)


@rotas.get("/analise", response_model=e.Analise, responses={404: {"model": e.RespostaErro}})
async def analise(ctx: Assinante, s: Svc, simbolo: Simbolo) -> e.Analise:
    exigir_ativo(ctx, s, simbolo)
    texto = await s.analises.obter(simbolo)
    if texto is None:
        raise ErroConta(
            404, "analise_indisponivel", "Análise ainda não disponível para este ativo."
        )
    saida = e.Analise.model_validate(json.loads(texto))
    return saida.model_copy(update={"sinal_validado": sinal_validado(ctx, s, simbolo)})


def sinal_validado(ctx: Contexto, s: Servicos, simbolo: str) -> e.SinalValidado:
    """Aprovação **real** das estratégias: há campeão aprovado no registro para alguma expiração
    do plano? Sem campeão, ``aprovada = false`` (o painel mostra "Nenhuma estratégia aprovada
    ainda"). Nunca um valor fixo."""
    versoes = sorted(
        {
            v
            for exp in expiracoes_permitidas(ctx, EXPIRACOES)
            if (v := s.campeao(simbolo, exp)) is not None
        }
    )
    return e.SinalValidado(aprovada=bool(versoes), estrategias=versoes)


@rotas.get("/camadas", response_model=e.Camadas)
async def camadas(
    ctx: Assinante, s: Svc, simbolo: Simbolo, tg: e.TempoGraficoRotulo = "1m"
) -> e.Camadas:
    """Camadas do gráfico (pivôs, BOS/CHoCH, zonas, regimes) calculadas no tempo gráfico ``tg``.

    Usa só períodos encerrados do próprio ``tg`` (causal): os instantes devolvidos são aberturas de
    candles desse tempo, então caem nas barras do gráfico em 1h, 1d etc.
    """
    exigir_ativo(ctx, s, simbolo)
    lista = await s.mercado.candles(
        simbolo, TempoGrafico(tg), ctx.agora, periodos_camadas(TempoGrafico(tg)), ctx.agora
    )
    casas = next((a.precisao_preco for a in s.ativos if a.simbolo == simbolo), 2)
    return montar_camadas_tempo([v.candle for v in lista], ctx.agora, casas)


@rotas.get(
    "/situacoes",
    response_model=e.SituacoesAgora,
    responses={403: {"model": e.RespostaErro}},
)
async def situacoes(ctx: Assinante, s: Svc, simbolo: Simbolo) -> e.SituacoesAgora:
    """Situações detectadas agora (S1–S8), descritivas, com o histórico fora da amostra (Fase 6c,
    não validado). Só planos com modo avançado. Ao vivo: canal ``situacoes:SIMB``."""
    exigir_ativo(ctx, s, simbolo)
    if not pode_modo_avancado(ctx):
        raise ErroConta(
            403, "recurso_nao_incluido", "As situações não estão incluídas no seu plano."
        )
    texto = await s.situacoes.obter(simbolo)
    if texto is None:
        return e.SituacoesAgora(simbolo=simbolo, t=ctx.agora, itens=[], aviso=AVISO_SITUACOES)
    return e.SituacoesAgora.model_validate(json.loads(texto))


CACHE_DERIVATIVOS_MS = 2500
LIMITE_DERIVATIVOS = 60  # pedidos por minuto e por usuário (o cliente consulta a cada 5 s)


@rotas.get(
    "/derivativos",
    response_model=ed.DerivativosFuturos,
    responses={403: {"model": e.RespostaErro}},
)
async def derivativos(ctx: Assinante, s: Svc, simbolo: Simbolo) -> ed.DerivativosFuturos:
    """Funding, liquidações, open interest e long/short da Binance Futures (só leitura, dados de
    mercado iguais para todos). Só planos com modo avançado. Bloco ``null`` = sem dado recente."""
    exigir_ativo(ctx, s, simbolo)
    if not pode_modo_avancado(ctx):
        raise ErroConta(
            403, "recurso_nao_incluido", "Os derivativos não estão incluídos no seu plano."
        )
    if (
        await s.contas.contador.incrementar(f"derivativos:{ctx.usuario.id}", 60)
        > LIMITE_DERIVATIVOS
    ):
        raise ErroConta(429, "muitas_tentativas", "Muitas requisições. Aguarde um minuto.")
    # Dado de mercado igual para todos: um cálculo por ativo a cada CACHE_DERIVATIVOS_MS.
    chave = f"derivativos:{simbolo}"
    guardado = s.cache.get(chave)
    if guardado is not None and 0 <= ctx.agora - guardado[0] < CACHE_DERIVATIVOS_MS:
        return guardado[1]  # type: ignore[no-any-return]
    saida = await montar_derivativos(s.derivativos, simbolo, ctx.agora)
    s.cache[chave] = (ctx.agora, saida)
    return saida


JANELA_ATIVOS_MS = 2 * 3_600_000  # sinal público mais longo: 1 h + janela de compra
LIMITE_HISTORICO = 5000


@rotas.get("/sinais", response_model=list[e.Sinal])
async def sinais(ctx: Assinante, s: Svc, simbolo: Simbolo) -> list[e.Sinal]:
    """AGUARDAR em toda expiração até existir sinal **público** (estratégia aprovada) ativo.
    Sinais em modo sombra nunca aparecem aqui."""
    exigir_ativo(ctx, s, simbolo)
    publicos = await s.sinais.listar(PUBLICO, [simbolo], ctx.agora - JANELA_ATIVOS_MS, None, 50)
    return sinais_para(
        simbolo,
        expiracoes_permitidas(ctx, EXPIRACOES),  # type: ignore[arg-type]
        s.campeao,
        publicos,
        ctx.agora,
    )


@rotas.get("/sinais/area", response_model=list[eo.SinalAoVivo])
async def area_sinais(
    ctx: Assinante,
    s: Svc,
    simbolo: Annotated[str | None, Query(min_length=1, max_length=32)] = None,
    limite: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[eo.SinalAoVivo]:
    """Área de sinais: sinais **públicos** (ativos e liquidados), do mais novo para o mais
    antigo, com entrada, vencimento, preço final e resultado. Vazio até haver estratégia
    aprovada."""
    simbolos = _simbolos(ctx, s, simbolo)
    expiracoes = set(expiracoes_permitidas(ctx, EXPIRACOES))
    lista = await s.sinais.listar(PUBLICO, simbolos, None, None, limite)
    return [sinal_ao_vivo(x) for x in lista if ROTULOS_EXPIRACAO[x.expiracao] in expiracoes]


def _simbolos(ctx: Contexto, s: Servicos, simbolo: str | None) -> tuple[str, ...]:
    if simbolo is not None:
        return (exigir_ativo(ctx, s, simbolo),)
    return ativos_permitidos(ctx, s.simbolos)


@rotas.get("/sinais/historico", response_model=list[e.SinalHistorico])
async def historico(
    ctx: Assinante,
    s: Svc,
    simbolo: Annotated[str | None, Query(min_length=1, max_length=32)] = None,
    inicio: Annotated[int | None, Query(ge=0)] = None,
    fim: Annotated[int | None, Query(ge=0)] = None,
) -> list[e.SinalHistorico]:
    """Sinais públicos emitidos (os em modo sombra ficam só no admin). Sem ``simbolo``: todos
    os ativos do plano do usuário. Vazio até haver estratégia aprovada."""
    simbolos = _simbolos(ctx, s, simbolo)
    if inicio is not None and fim is not None and fim < inicio:
        raise ErroConta(422, "periodo_invalido", "O fim deve ser posterior ao início.")
    expiracoes = set(expiracoes_permitidas(ctx, EXPIRACOES))
    lista = await s.sinais.listar(PUBLICO, simbolos, inicio, fim, LIMITE_HISTORICO)
    return [sinal_historico(x) for x in lista if ROTULOS_EXPIRACAO[x.expiracao] in expiracoes]
