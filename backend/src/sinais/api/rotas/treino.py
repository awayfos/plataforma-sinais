"""``/api/treino/*``: replay de gráfico histórico real. Mesmo portão da área de cursos
(``recursos.cursos``) e o ativo precisa estar no plano.

``POST /rodadas`` devolve só candles fechados até o corte; ``POST /rodadas/{id}/resposta`` grava
a decisão (uma vez) e só então devolve o futuro, o resultado e a análise daquele instante.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Path

from sinais.api import esquemas_educacao as e
from sinais.api.dependencias import Svc
from sinais.api.erros import RESPOSTAS_ERRO
from sinais.api.esquemas import CandleSaida, RespostaErro, decimal_texto
from sinais.api.rotas.aprender import Aluno, AlunoMutacao
from sinais.api.rotas.mercado import exigir_ativo
from sinais.api.servicos import Servicos
from sinais.api.visoes import candle_saida
from sinais.contas.servico import ErroConta
from sinais.dados.modelos import Candle
from sinais.treino.rodadas import Estatisticas, vencimentos
from sinais.treino.servico import (
    HistoricoInsuficiente,
    RodadaInexistente,
    RodadaRespondida,
    ServicoTreino,
)

rotas = APIRouter(prefix="/api/treino", tags=["treino"], responses=RESPOSTAS_ERRO)


def _treino(s: Servicos) -> ServicoTreino:
    if s.treino is None:
        raise ErroConta(503, "treino_indisponivel", "O modo treino está indisponível no momento.")
    return s.treino


_CEM = Decimal(100)
_PASSO = Decimal("0.0001")


def _rebasear(candles: list[Candle], base: Decimal, corte: int) -> list[CandleSaida]:
    """Candles sem data nem preço absoluto: tempo relativo ao corte, preço com ``base`` = 100 e
    volume relativo à média."""
    media = sum((c.volume for c in candles), Decimal(0)) / max(1, len(candles))

    def texto(x: Decimal) -> str:
        t = format(x.quantize(_PASSO), "f")
        return t.rstrip("0").rstrip(".") if "." in t else t

    def p(x: Decimal) -> str:
        return texto(x * _CEM / base)

    return [
        CandleSaida(
            t=c.abertura - corte,
            o=p(c.abertura_preco),
            h=p(c.maxima),
            l=p(c.minima),
            c=p(c.fechamento),
            v=texto(c.volume / media if media else Decimal(0)),
            n=1,
            parcial=False,
        )
        for c in candles
    ]


def _estatisticas(x: Estatisticas) -> e.EstatisticasTreino:
    return e.EstatisticasTreino(
        rodadas=x.rodadas,
        operadas=x.operadas,
        vitorias=x.vitorias,
        derrotas=x.derrotas,
        empates=x.empates,
        sem_dado=x.sem_dado,
        nao_operar=x.nao_operar,
        taxa=x.taxa,
        wilson_inf=x.wilson_inf,
        wilson_sup=x.wilson_sup,
        payout=x.payout,
        equilibrio=x.equilibrio,
        valor_esperado=x.valor_esperado,
        sequencia_atual=x.sequencia_atual,
        melhor_sequencia=x.melhor_sequencia,
        veredito=x.veredito,
    )


@rotas.get("/estatisticas", response_model=e.EstatisticasTreino)
async def estatisticas(ctx: Aluno, s: Svc) -> e.EstatisticasTreino:
    return _estatisticas(await _treino(s).estatisticas(int(ctx.usuario.id)))


@rotas.post(
    "/rodadas",
    response_model=e.RodadaTreino,
    status_code=201,
    responses={404: {"model": RespostaErro}},
)
async def nova_rodada(corpo: e.NovaRodadaEntrada, ctx: AlunoMutacao, s: Svc) -> e.RodadaTreino:
    exigir_ativo(ctx, s, corpo.simbolo)
    try:
        aberta = await _treino(s).nova_rodada(int(ctx.usuario.id), corpo.simbolo, corpo.tg)
    except HistoricoInsuficiente:
        raise ErroConta(
            404, "historico_insuficiente", "Ainda não há histórico suficiente deste ativo."
        ) from None
    r = aberta.rodada
    return e.RodadaTreino(
        id=r.id,
        simbolo=r.simbolo,
        tg=r.tg,
        preco_entrada="100",
        candles=_rebasear(aberta.candles, r.preco_entrada, r.corte_t),
        vencimentos={k: v - r.corte_t for k, v in aberta.vencimentos.items()},
    )


@rotas.post(
    "/rodadas/{rodada_id}/resposta",
    response_model=e.RevelacaoTreino,
    responses={404: {"model": RespostaErro}, 409: {"model": RespostaErro}},
)
async def responder(
    rodada_id: Annotated[int, Path(ge=1)],
    corpo: e.RespostaTreino,
    ctx: AlunoMutacao,
    s: Svc,
) -> e.RevelacaoTreino:
    try:
        simbolo = await _treino(s).simbolo_da_rodada(int(ctx.usuario.id), rodada_id)
        exigir_ativo(ctx, s, simbolo)  # o plano pode ter mudado depois da criação da rodada
        rev = await _treino(s).responder(
            int(ctx.usuario.id), rodada_id, corpo.decisao, corpo.expiracao
        )
    except RodadaInexistente:
        raise ErroConta(404, "rodada_inexistente", "Rodada não encontrada.") from None
    except RodadaRespondida:
        raise ErroConta(409, "rodada_respondida", "Esta rodada já foi respondida.") from None
    r = rev.rodada
    if r.vencimento_t is None or r.resultado is None:  # pragma: no cover - gravada acima
        raise ErroConta(500, "erro_interno", "Erro interno.")
    return e.RevelacaoTreino(
        id=r.id,
        decisao=corpo.decisao,
        expiracao=corpo.expiracao,
        corte_t=r.corte_t,
        vencimento_t=r.vencimento_t,
        preco_entrada=decimal_texto(r.preco_entrada),
        candles=[candle_saida(c) for c in rev.contexto],
        preco_vencimento=None if r.preco_vencimento is None else decimal_texto(r.preco_vencimento),
        resultado=r.resultado,
        finais={k: None if v is None else decimal_texto(v) for k, v in rev.finais.items()},
        vencimentos=vencimentos(r.corte_t),
        futuro=[candle_saida(c) for c in rev.futuro],
        analise=rev.analise,
        estatisticas=_estatisticas(rev.estatisticas),
    )
