"""Calibração ao vivo da previsão de amplitude: guarda cada previsão e, quando o candle fecha,
se a amplitude (e a faixa máxima − mínima) realizada caiu no intervalo de 80% previsto.

Uma previsão pendente por (símbolo, tempo) é emitida na abertura de cada candle alinhado (a partir
do último minuto fechado) e resolvida quando o candle fecha. A cobertura dos últimos 30 dias é a
soma dos contadores diários ``(amostras, acertos)``. Só magnitude: nada aqui sabe de direção.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Protocol

from sinais.analise.amplitude import HORIZONTES, JANELA_COBERTURA_DIAS, MIN_MS

if TYPE_CHECKING:
    from sinais.api.esquemas import AmplitudeProximoCandle
    from sinais.dados.modelos import Candle

ALVOS = ("abs", "rng")
VALIDADE_DIAS = JANELA_COBERTURA_DIAS + 10


def dia_de(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=UTC).strftime("%Y%m%d")


def ultimos_dias(agora_ms: int, n: int = JANELA_COBERTURA_DIAS) -> list[str]:
    base = datetime.fromtimestamp(agora_ms / 1000, tz=UTC)
    return [(base - timedelta(days=i)).strftime("%Y%m%d") for i in range(n)]


class ArmazemCobertura(Protocol):
    async def pendente(self, simbolo: str, tempo: str) -> dict[str, Any] | None: ...

    async def guardar_pendente(self, simbolo: str, tempo: str, dados: dict[str, Any]) -> None: ...

    async def apagar_pendente(self, simbolo: str, tempo: str) -> None: ...

    async def somar(
        self, simbolo: str, tempo: str, alvo: str, dia: str, amostras: int, acertos: int
    ) -> None: ...

    async def total(
        self, simbolo: str, tempo: str, alvo: str, dias: Sequence[str]
    ) -> tuple[int, int]: ...


class ArmazemCoberturaMemoria:
    def __init__(self) -> None:
        self._pend: dict[tuple[str, str], dict[str, Any]] = {}
        self._cont: dict[tuple[str, str, str, str], tuple[int, int]] = {}

    async def pendente(self, simbolo: str, tempo: str) -> dict[str, Any] | None:
        return self._pend.get((simbolo, tempo))

    async def guardar_pendente(self, simbolo: str, tempo: str, dados: dict[str, Any]) -> None:
        self._pend[(simbolo, tempo)] = dados

    async def apagar_pendente(self, simbolo: str, tempo: str) -> None:
        self._pend.pop((simbolo, tempo), None)

    async def somar(
        self, simbolo: str, tempo: str, alvo: str, dia: str, amostras: int, acertos: int
    ) -> None:
        chave = (simbolo, tempo, alvo, dia)
        n, ok = self._cont.get(chave, (0, 0))
        self._cont[chave] = (n + amostras, ok + acertos)

    async def total(
        self, simbolo: str, tempo: str, alvo: str, dias: Sequence[str]
    ) -> tuple[int, int]:
        n = ok = 0
        for d in dias:
            a, b = self._cont.get((simbolo, tempo, alvo, d), (0, 0))
            n, ok = n + a, ok + b
        return n, ok


class ArmazemCoberturaRedis:  # pragma: no cover - testado na integração
    def __init__(self, redis: Any) -> None:
        self._redis = redis

    @staticmethod
    def _pend(simbolo: str, tempo: str) -> str:
        return f"amplitude:pendente:{simbolo}:{tempo}"

    @staticmethod
    def _cont(simbolo: str, tempo: str, alvo: str, dia: str) -> str:
        return f"amplitude:cobertura:{simbolo}:{tempo}:{alvo}:{dia}"

    async def pendente(self, simbolo: str, tempo: str) -> dict[str, Any] | None:
        valor = await self._redis.get(self._pend(simbolo, tempo))
        return None if valor is None else dict(json.loads(valor))

    async def guardar_pendente(self, simbolo: str, tempo: str, dados: dict[str, Any]) -> None:
        await self._redis.set(self._pend(simbolo, tempo), json.dumps(dados), ex=86_400)

    async def apagar_pendente(self, simbolo: str, tempo: str) -> None:
        await self._redis.delete(self._pend(simbolo, tempo))

    async def somar(
        self, simbolo: str, tempo: str, alvo: str, dia: str, amostras: int, acertos: int
    ) -> None:
        chave = self._cont(simbolo, tempo, alvo, dia)
        await self._redis.hincrby(chave, "n", amostras)
        await self._redis.hincrby(chave, "ok", acertos)
        await self._redis.expire(chave, VALIDADE_DIAS * 86_400)

    async def total(
        self, simbolo: str, tempo: str, alvo: str, dias: Sequence[str]
    ) -> tuple[int, int]:
        n = ok = 0
        for d in dias:
            campos = await self._redis.hmget(self._cont(simbolo, tempo, alvo, d), "n", "ok")
            n += int(campos[0] or 0)
            ok += int(campos[1] or 0)
        return n, ok


class RastreadorAmplitude:
    """Registra as previsões de amplitude e resolve as vencidas contra os candles realizados."""

    def __init__(self, armazem: ArmazemCobertura) -> None:
        self._arm = armazem

    async def cobertura(self, simbolo: str, agora_ms: int) -> dict[str, tuple[int, int]]:
        """Cobertura dos últimos 30 dias: ``"5m:abs"`` / ``"5m:rng"`` → (amostras, acertos)."""
        dias = ultimos_dias(agora_ms)
        saida: dict[str, tuple[int, int]] = {}
        for tempo in HORIZONTES:
            for alvo in ALVOS:
                saida[f"{tempo}:{alvo}"] = await self._arm.total(simbolo, tempo, alvo, dias)
        return saida

    async def avancar(
        self,
        simbolo: str,
        velas: Sequence[Candle],
        amplitude: AmplitudeProximoCandle | None,
    ) -> None:
        """Chamar a cada minuto fechado, com a janela de 1m já incluindo o último minuto.
        Resolve primeiro as previsões cujo candle fechou e só depois emite as novas."""
        if not velas:
            return
        t_fecha = velas[-1].abertura + MIN_MS  # instante em que o último minuto fechou
        recentes = {v.abertura: v for v in velas[-40:]}
        for tempo, k in HORIZONTES.items():
            await self._resolver(simbolo, tempo, k, t_fecha, recentes)
            item = (
                None
                if amplitude is None
                else next((i for i in amplitude.itens if i.tempo == tempo), None)
            )
            if item is not None and t_fecha % (k * MIN_MS) == 0:
                await self._arm.guardar_pendente(
                    simbolo,
                    tempo,
                    {
                        "t_abre": t_fecha,
                        "abs": [item.amplitude.q10, item.amplitude.q90],
                        "rng": [item.faixa.q10, item.faixa.q90],
                    },
                )

    async def _resolver(
        self, simbolo: str, tempo: str, k: int, t_fecha: int, recentes: dict[int, Candle]
    ) -> None:
        pend = await self._arm.pendente(simbolo, tempo)
        if pend is None:
            return
        t_abre = int(pend["t_abre"])
        t_fim = t_abre + k * MIN_MS
        if t_fecha < t_fim:
            return  # o candle ainda não fechou
        await self._arm.apagar_pendente(simbolo, tempo)
        minutos = [recentes.get(t_abre + j * MIN_MS) for j in range(k)]
        if any(m is None for m in minutos) or t_fecha - t_fim > 2 * k * MIN_MS:
            return  # sem os candles (lacuna ou atraso): não conta, nunca inventa
        cs = [m for m in minutos if m is not None]
        abertura = float(cs[0].abertura_preco)
        fechamento = float(cs[-1].fechamento)
        real = {
            "abs": abs(fechamento - abertura),
            "rng": float(max(m.maxima for m in cs) - min(m.minima for m in cs)),
        }
        dia = dia_de(t_abre)
        for alvo in ALVOS:
            lo, hi = pend[alvo]
            dentro = lo <= real[alvo] <= hi
            await self._arm.somar(simbolo, tempo, alvo, dia, 1, 1 if dentro else 0)
