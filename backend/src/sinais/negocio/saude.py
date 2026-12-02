"""Saúde da plataforma: roda sondas em paralelo, cada uma com tempo limite.

Uma sonda devolve um dicionário de detalhes (``{"alerta": "..."}`` marca alerta sem falha) ou
levanta exceção (falha). O status geral é ``ok``, ``alerta`` ou ``falha``.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from typing import Any

type Sonda = Callable[[], Awaitable[Mapping[str, Any]]]


async def _rodar(sonda: Sonda, timeout_s: float) -> dict[str, Any]:
    try:
        detalhes = await asyncio.wait_for(sonda(), timeout_s)
    except TimeoutError:
        return {"ok": False, "erro": "tempo_esgotado"}
    except Exception as erro:  # noqa: BLE001 - qualquer falha da sonda vira "falha"
        return {"ok": False, "erro": type(erro).__name__}
    return {"ok": True, **detalhes}


async def verificar_saude(sondas: Mapping[str, Sonda], timeout_s: float = 3.0) -> dict[str, Any]:
    nomes = list(sondas)
    resultados = await asyncio.gather(*(_rodar(sondas[n], timeout_s) for n in nomes))
    componentes = dict(zip(nomes, resultados, strict=True))
    if any(not r["ok"] for r in resultados):
        status = "falha"
    elif any("alerta" in r for r in resultados):
        status = "alerta"
    else:
        status = "ok"
    return {"status": status, "componentes": componentes}
