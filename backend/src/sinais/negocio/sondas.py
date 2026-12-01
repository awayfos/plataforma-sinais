"""Sondas de saúde: banco, Redis, idade dos dados ao vivo e do último backup."""

from __future__ import annotations

import json
import shutil
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from sinais.core.tempo import Relogio
from sinais.eventos.ticks_recentes import chave_recentes
from sinais.negocio.saude import Sonda
from sinais.persistencia.analises import CHAVE as CHAVE_ANALISE

MINUTO_MS = 60_000
BACKUP_MAX_IDADE_MS = 26 * 3_600_000


def idade(rotulo: str, t_ms: int | None, agora: int, limite_ms: int) -> dict[str, Any]:
    """Detalhe com a idade em segundos; ``alerta`` se passou do limite ou não há dado."""
    if t_ms is None:
        return {"alerta": f"{rotulo}: sem dado"}
    segundos = max(0, (agora - t_ms) // 1000)
    r: dict[str, Any] = {"idade_s": segundos}
    if agora - t_ms > limite_ms:
        r["alerta"] = f"{rotulo}: último dado há {segundos // 60} min"
    return r


def ler_backup(caminho: str, agora: int, max_idade_ms: int = BACKUP_MAX_IDADE_MS) -> dict[str, Any]:
    """Lê o status gravado pelo serviço de backup (``{"t": ms, "arquivo", "bytes"}``)."""
    p = Path(caminho)
    try:
        status = json.loads(p.read_text())
    except FileNotFoundError:
        return {"alerta": "nenhum backup registrado ainda"}
    except (OSError, ValueError):
        return {"alerta": "status do backup ilegível"}
    r = idade("backup", int(status.get("t", 0)) or None, agora, max_idade_ms)
    r["arquivo"] = str(status.get("arquivo", ""))
    r["bytes"] = int(status.get("bytes", 0))
    if status.get("offsite") is not None:
        r["copia_externa"] = bool(status.get("offsite"))
    try:
        uso = shutil.disk_usage(p.parent)
        r["disco_livre_gb"] = round(uso.free / 1e9, 1)
        if uso.free / uso.total < 0.1:
            r["alerta"] = "disco com menos de 10% livre"
    except OSError:
        pass
    return r


def sondas_producao(  # pragma: no cover - ligação de I/O (exercitada na fumaça de produção)
    engine: Any,
    redis: Any,
    simbolos: Sequence[str],
    relogio: Relogio,
    caminho_backup: str,
) -> tuple[dict[str, Sonda], dict[str, Sonda]]:
    from sqlalchemy import text

    async def banco() -> dict[str, Any]:
        t0 = time.perf_counter()
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"latencia_ms": round((time.perf_counter() - t0) * 1000, 1)}

    async def redis_() -> dict[str, Any]:
        t0 = time.perf_counter()
        await redis.ping()
        return {"latencia_ms": round((time.perf_counter() - t0) * 1000, 1)}

    async def candles() -> dict[str, Any]:
        agora = relogio.agora_ms()
        r: dict[str, Any] = {}
        async with engine.connect() as conn:
            for s in simbolos:
                t = await conn.scalar(
                    text("SELECT max(abertura) FROM candles_1m WHERE simbolo = :s"), {"s": s}
                )
                ms = None if t is None else int(t.timestamp() * 1000)
                r[s] = idade(f"candles {s}", ms, agora, 4 * MINUTO_MS)
        alertas = [v["alerta"] for v in r.values() if "alerta" in v]
        return {**r, **({"alerta": "; ".join(alertas)} if alertas else {})}

    async def ticks() -> dict[str, Any]:
        agora = relogio.agora_ms()
        r: dict[str, Any] = {}
        for s in simbolos:
            ultimo = await redis.xrevrange(chave_recentes(s), count=1)
            ms = int(str(ultimo[0][0]).split("-")[0]) if ultimo else None
            r[s] = idade(f"ticks {s}", ms, agora, MINUTO_MS)
        alertas = [v["alerta"] for v in r.values() if "alerta" in v]
        return {**r, **({"alerta": "; ".join(alertas)} if alertas else {})}

    async def analise() -> dict[str, Any]:
        agora = relogio.agora_ms()
        r: dict[str, Any] = {}
        for s in simbolos:
            texto = await redis.get(CHAVE_ANALISE.format(simbolo=s))
            ms = int(json.loads(texto)["t"]) if texto else None
            r[s] = idade(f"análise {s}", ms, agora, 4 * MINUTO_MS)
        alertas = [v["alerta"] for v in r.values() if "alerta" in v]
        return {**r, **({"alerta": "; ".join(alertas)} if alertas else {})}

    async def backup() -> dict[str, Any]:
        return ler_backup(caminho_backup, relogio.agora_ms())

    publicas: dict[str, Sonda] = {"banco": banco, "redis": redis_}
    completas: dict[str, Sonda] = {
        **publicas,
        "candles": candles,
        "ticks": ticks,
        "analise": analise,
        "backup": backup,
    }
    return publicas, completas
