"""Conferência do gráfico contra a Binance: 1m oficiais → regra do ``/api/candles`` × klines.

Baixa os 1m de um período, monta as barras com o **mesmo código** do REST do gráfico
(``ConsultasMercadoMemoria``: minutos disponíveis, ``n``/``parcial``) e compara com os klines
oficiais do tempo gráfico. Imprime as barras de maior amplitude, para explicar velas longas.

Uso (precisa de rede; roda no CI em ``conferencia-grafico.yml``)::

    python -m sinais.dados.conferencia_grafico BTCUSDT 15m 2026-11-27T03:00 2026-11-27T07:00

Sai com 1 se alguma barra divergir.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from decimal import Decimal

from sinais.core.dominio import TempoGrafico
from sinais.dados.conferencia import Divergencia, comparar
from sinais.dados.modelos import Candle


@dataclass(frozen=True, slots=True)
class Barra:
    abertura: int
    o: Decimal
    h: Decimal
    l: Decimal  # noqa: E741
    c: Decimal
    minutos: int
    amplitude_pct: Decimal


def barras(velas: Sequence[tuple[Candle, int]]) -> list[Barra]:
    return [
        Barra(
            c.abertura,
            c.abertura_preco,
            c.maxima,
            c.minima,
            c.fechamento,
            n,
            ((c.maxima - c.minima) / c.minima * 100).quantize(Decimal("0.01")),
        )
        for c, n in velas
    ]


def conferir(
    oficiais: Sequence[Candle], nossas: Sequence[tuple[Candle, int]]
) -> tuple[list[Divergencia], list[Barra]]:
    """Divergências (oficial × nossa) e as barras em ordem de amplitude (maior primeiro)."""
    divergencias = comparar(oficiais, [c for c, _ in nossas])
    return divergencias, sorted(barras(nossas), key=lambda b: b.amplitude_pct, reverse=True)


async def _principal(  # pragma: no cover - ligação de I/O
    simbolo: str, rotulo: str, inicio_iso: str, fim_iso: str
) -> int:
    from datetime import UTC, datetime

    import httpx

    from sinais.dados.modelos import IntervaloColeta
    from sinais.dados.provedores.binance.rest import ClienteRestBinance
    from sinais.persistencia.consultas_mercado import ConsultasMercadoMemoria
    from sinais.persistencia.memoria import RepositorioCandlesMemoria

    def ms(texto: str) -> int:
        return int(datetime.fromisoformat(texto).replace(tzinfo=UTC).timestamp() * 1000)

    tg = TempoGrafico(rotulo)
    inicio, fim = ms(inicio_iso), ms(fim_iso)
    async with httpx.AsyncClient(timeout=20) as http:
        rest = ClienteRestBinance("https://data-api.binance.vision", http)
        minutos: list[Candle] = []
        cursor = inicio
        while cursor < fim:
            pagina = await rest.klines(simbolo, IntervaloColeta.M1, cursor, fim)
            if not pagina:
                break
            minutos += pagina
            cursor = pagina[-1].abertura + 60_000
        r = await http.get(
            "https://data-api.binance.vision/api/v3/klines",
            params={
                "symbol": simbolo,
                "interval": rotulo,
                "startTime": inicio,
                "endTime": fim - 1,
                "limit": 1000,
            },
        )
        r.raise_for_status()
    from sinais.dados.provedores.binance.parsing import de_linha_rest

    oficiais = [
        replace(de_linha_rest(simbolo, IntervaloColeta.M1, x), intervalo_ms=tg.duracao_ms)
        for x in r.json()
    ]
    repo = RepositorioCandlesMemoria()
    await repo.inserir(minutos)
    lidas = await ConsultasMercadoMemoria(repo).candles(simbolo, tg, fim, 1500, fim)
    nossas = [(v.candle, v.minutos) for v in lidas]
    divergencias, por_amplitude = conferir([replace(o, fonte="agregado") for o in oficiais], nossas)
    print(f"{simbolo} {rotulo} {inicio_iso}..{fim_iso}: {len(minutos)} minutos de 1m")
    print(f"{len(oficiais)} klines oficiais, {len(nossas)} barras do gráfico")
    print(f"divergências: {len(divergencias)}")
    for d in divergencias[:20]:
        print("  ", d)
    print("maiores amplitudes (abertura UTC, O H L C, minutos, amplitude):")
    for b in por_amplitude[:8]:
        quando = datetime.fromtimestamp(b.abertura / 1000, UTC).strftime("%Y-%m-%d %H:%M")
        print(f"   {quando}  {b.o} {b.h} {b.l} {b.c}  n={b.minutos}  {b.amplitude_pct}%")
    return 1 if divergencias else 0


if __name__ == "__main__":  # pragma: no cover
    import asyncio
    import sys

    sys.exit(asyncio.run(_principal(*sys.argv[1:5])))
