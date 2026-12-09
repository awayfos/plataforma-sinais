"""Cliente REST dos futuros USD-M (endpoints públicos), com os mesmos limites e backoff do spot.

Pesos da Binance (por IP, 2400/min): klines/premiumIndexKlines com ``limit`` ≤ 100 pesam 1,
``openInterest`` 1, ``fundingRate`` 1 (500/5 min por IP), ``futures/data/*`` 1 (1000/5 min por IP).
O coletor faz ~15 chamadas/min para 2 símbolos: ordens de grandeza abaixo de qualquer teto.
"""

from __future__ import annotations

from typing import Any

from sinais.core.tempo import InstanteMs
from sinais.dados.futuros import (
    ErroFuturos,
    Funding,
    Metrica,
    OiInstantaneo,
    VelaFuturos,
    de_funding_rest,
    de_linha_klines,
    de_oi_instantaneo,
    juntar_metricas,
)
from sinais.dados.provedores.binance.rest import ClienteRestBinance

HISTORICOS = (
    "/futures/data/openInterestHist",
    "/futures/data/topLongShortPositionRatio",
    "/futures/data/globalLongShortAccountRatio",
    "/futures/data/takerlongshortRatio",
)


def _lista(dados: Any, contexto: str) -> list[Any]:
    if not isinstance(dados, list):
        raise ErroFuturos(f"{contexto}: resposta não é lista")
    return dados


class ClienteRestFuturos(ClienteRestBinance):
    async def _velas(
        self, caminho: str, simbolo: str, inicio: InstanteMs, fim: InstanteMs
    ) -> list[VelaFuturos]:
        params = {
            "symbol": simbolo,
            "interval": "1m",
            "startTime": str(inicio),
            "endTime": str(fim - 1),
            "limit": "1500",
        }
        dados = _lista(await self._get(caminho, params), caminho)
        return [de_linha_klines(simbolo, linha) for linha in dados]

    async def klines(  # type: ignore[override]
        self, simbolo: str, inicio: InstanteMs, fim: InstanteMs
    ) -> list[VelaFuturos]:
        """Velas de 1m com abertura em ``[inicio, fim)`` (até 1500)."""
        return await self._velas("/fapi/v1/klines", simbolo, inicio, fim)

    async def premio(self, simbolo: str, inicio: InstanteMs, fim: InstanteMs) -> list[VelaFuturos]:
        return await self._velas("/fapi/v1/premiumIndexKlines", simbolo, inicio, fim)

    async def funding(self, simbolo: str, inicio: InstanteMs) -> list[Funding]:
        params = {"symbol": simbolo, "startTime": str(inicio), "limit": "1000"}
        dados = _lista(await self._get("/fapi/v1/fundingRate", params), "fundingRate")
        return [de_funding_rest(x) for x in dados]

    async def oi_instantaneo(self, simbolo: str) -> OiInstantaneo:
        dados = await self._get("/fapi/v1/openInterest", {"symbol": simbolo})
        if not isinstance(dados, dict):
            raise ErroFuturos("openInterest: resposta não é objeto")
        return de_oi_instantaneo(dados)

    async def metricas(
        self,
        simbolo: str,
        observado_em: InstanteMs,
        limite: int = 12,
        inicio: InstanteMs | None = None,
        fim: InstanteMs | None = None,
    ) -> list[Metrica]:
        """Janelas de 5 min das quatro séries, juntadas pelo carimbo: as últimas ``limite`` ou as de
        ``[inicio, fim]`` (a API guarda só os últimos 30 dias e devolve até 500 por chamada)."""
        series: list[list[Any]] = []
        for caminho in HISTORICOS:
            params = {"symbol": simbolo, "period": "5m", "limit": str(limite)}
            if inicio is not None:
                params["startTime"] = str(inicio)
            if fim is not None:
                params["endTime"] = str(fim)
            series.append(_lista(await self._get(caminho, params), caminho))
        oi, top, cont, taker = series
        return juntar_metricas(simbolo, oi, top, cont, taker, observado_em=observado_em)
