"""``/api/admin/ia``: "Mente da IA" (pensamentos, operações de papel, estatística prequencial e
pesos). **Só admin**: as operações de papel são sinais não validados e nunca vão ao cliente
(``ia_trader.visibilidade``)."""

from __future__ import annotations

import math
from typing import Annotated

from fastapi import APIRouter, Query

from sinais.api.dependencias import Admin, Svc
from sinais.api.erros import RESPOSTAS_ERRO
from sinais.api.esquemas_ia import (
    EstatisticasIA,
    LinhaCombinacaoIA,
    LinhaRazaoIA,
    OperacaoIASaida,
    PensamentoIA,
    PesosIA,
    RazaoIA,
)
from sinais.core.dominio import Expiracao
from sinais.corretoras.regras import EXNOVA
from sinais.ia_trader.estatisticas import resumo

rotas = APIRouter(prefix="/api/admin/ia", tags=["administração"], responses=RESPOSTAS_ERRO)
AVISO = "Paper trading não validado: nada aqui é sinal. Taxa prequencial (fora da amostra)."


def _num(x: float) -> float | None:
    return None if math.isnan(x) else x


@rotas.get("/feed", response_model=list[PensamentoIA])
async def feed(
    ctx: Admin,
    s: Svc,
    simbolo: Annotated[str | None, Query(min_length=1, max_length=32)] = None,
    limite: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[PensamentoIA]:
    return [PensamentoIA.model_validate(p) for p in await s.feed_ia.recentes(limite, simbolo)]


@rotas.get("/operacoes", response_model=list[OperacaoIASaida])
async def operacoes(
    ctx: Admin, s: Svc, limite: Annotated[int, Query(ge=1, le=1000)] = 200
) -> list[OperacaoIASaida]:
    return [
        OperacaoIASaida(
            id=o.id,
            simbolo=o.simbolo,
            direcao=o.direcao,
            expiracao=o.expiracao.name,
            decisao_t=o.decisao_t,
            entrada_t=o.entrada_t,
            vencimento_t=o.vencimento_t,
            preco_referencia=o.preco_referencia,
            preco_entrada_tick=o.preco_entrada_tick,
            resultado=o.resultado,
            preco_final=o.preco_final,
            pontuacao=o.pontuacao,
            p_prevista=o.p_prevista,
            pesos_versao=o.pesos_versao,
            razoes=[RazaoIA(**r) for r in o.razoes],
            texto=o.texto,
        )  # fmt: skip
        for o in await s.ia.operacoes(limite)
    ]


@rotas.get("/estatisticas", response_model=EstatisticasIA)
async def estatisticas(ctx: Admin, s: Svc) -> EstatisticasIA:
    r = resumo(await s.ia.operacoes(5000), EXNOVA.payout[Expiracao.M15])
    return EstatisticasIA(
        n=r.n, wins=r.wins, taxa=_num(r.taxa), wilson_inf=_num(r.wilson_inf),
        wilson_sup=_num(r.wilson_sup), equilibrio=r.equilibrio, brier=_num(r.brier),
        abertas=r.abertas, empates=r.empates,
        por_razao=[
            LinhaRazaoIA(razao=x.razao, n=x.n, wins=x.wins, taxa=_num(x.taxa))
            for x in r.por_razao
        ],
        por_combinacao=[
            LinhaCombinacaoIA(razoes=list(x.razoes), n=x.n, wins=x.wins, taxa=_num(x.taxa))
            for x in r.por_combinacao
        ],
        aviso=AVISO,
    )  # fmt: skip


@rotas.get("/pesos", response_model=list[PesosIA])
async def pesos(
    ctx: Admin, s: Svc, limite: Annotated[int, Query(ge=1, le=500)] = 100
) -> list[PesosIA]:
    return [
        PesosIA(
            versao=p.versao,
            criado_em=p.criado_em,
            motivo=p.motivo,
            limiar=p.limiar,
            valores=dict(p.valores),
            n=dict(p.n),
        )  # fmt: skip
        for p in await s.ia.historico_pesos(limite)
    ]
