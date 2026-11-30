"""``/api/publico``: sem sessão. Só estatísticas agregadas, nunca sinais individuais."""

from __future__ import annotations

from fastapi import APIRouter

from sinais.api import esquemas as e
from sinais.api.dependencias import Svc
from sinais.core.dominio import ROTULOS_EXPIRACAO
from sinais.operacoes.liquidacao import ResultadoOperacao
from sinais.operacoes.modelos import PUBLICO, SinalRegistrado

rotas = APIRouter(prefix="/api/publico", tags=["público"])
R = ResultadoOperacao


@rotas.get("/estatisticas", response_model=list[e.EstatisticaPublica])
async def estatisticas(s: Svc) -> list[e.EstatisticaPublica]:
    """Por ativo e expiração: ``n`` = sinais públicos decididos (WIN + LOSS), ``taxa``
    = WIN / n e o período. Só sinais públicos liquidados; vazio até existirem."""
    lista = await s.sinais.listar(PUBLICO, None, None, None, 100_000)
    grupos: dict[tuple[str, str], list[SinalRegistrado]] = {}
    for x in lista:
        if x.resultado in (R.WIN, R.LOSS):
            grupos.setdefault((x.simbolo, ROTULOS_EXPIRACAO[x.expiracao]), []).append(x)
    saida = []
    for (simbolo, exp), g in sorted(grupos.items()):
        wins = sum(1 for x in g if x.resultado is R.WIN)
        saida.append(
            e.EstatisticaPublica(
                simbolo=simbolo,
                expiracao=exp,  # type: ignore[arg-type]
                n=len(g),
                taxa=wins / len(g),
                inicio=min(x.decisao_t for x in g),
                fim=max(x.decisao_t for x in g),
            )
        )
    return saida
