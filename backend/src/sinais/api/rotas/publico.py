"""``/api/publico``: sem sessão. Só estatísticas agregadas, nunca sinais individuais."""

from __future__ import annotations

import time

from fastapi import APIRouter, Request

from sinais.api import esquemas as e
from sinais.api.dependencias import Svc, ip_cliente
from sinais.contas.limites import chave_ip
from sinais.contas.servico import ErroConta
from sinais.core.dominio import ROTULOS_EXPIRACAO

rotas = APIRouter(prefix="/api/publico", tags=["público"])
CACHE_S = 30.0
LIMITE_POR_MINUTO = 60


@rotas.get("/estatisticas", response_model=list[e.EstatisticaPublica])
async def estatisticas(request: Request, s: Svc) -> list[e.EstatisticaPublica]:
    """Por ativo e expiração: ``n`` = sinais públicos decididos (WIN + LOSS), ``taxa``
    = WIN / n e o período. Agregado no banco (``GROUP BY``), guardado por 30 s e limitado a 60
    pedidos por minuto por IP. Vazio até existirem sinais públicos liquidados."""
    ip = chave_ip(ip_cliente(request, s))
    if await s.contas.contador.incrementar(f"publico:{ip}", 60) > LIMITE_POR_MINUTO:
        raise ErroConta(429, "muitas_tentativas", "Muitas requisições. Aguarde um minuto.")
    agora = time.monotonic()
    guardado = s.cache.get("publico:estatisticas")
    if guardado is not None and agora - guardado[0] < CACHE_S:
        return guardado[1]  # type: ignore[no-any-return]
    saida = [
        e.EstatisticaPublica(
            simbolo=x.simbolo,
            expiracao=ROTULOS_EXPIRACAO[x.expiracao],  # type: ignore[arg-type]
            n=x.n,
            taxa=x.wins / x.n if x.n else None,
            inicio=x.inicio,
            fim=x.fim,
        )
        for x in await s.sinais.estatisticas_publicas()
    ]
    s.cache["publico:estatisticas"] = (agora, saida)
    return saida
