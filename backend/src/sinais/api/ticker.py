"""Estatísticas de 24 h por ativo (``GET /api/ticker24h`` e canal ``ticker:SIMBOLO``).

Janela móvel dos últimos ``JANELA_MINUTOS`` minutos, contando o minuto atual: 1m oficiais
fechados + os minutos ainda abertos (negócios). É a mesma ideia do ticker 24h da Binance, com
resolução de 1 minuto na borda antiga da janela.
"""

from __future__ import annotations

from collections.abc import Iterable
from decimal import ROUND_HALF_EVEN, Decimal
from typing import Any

from sinais.dados.modelos import Candle, decimal_texto
from sinais.dados.vela_formacao import Vela

JANELA_MINUTOS = 1440
_M = 60_000
_CENTESIMO = Decimal("0.01")


def inicio_janela(agora: int) -> int:
    """Abertura do minuto mais antigo da janela que termina no minuto de ``agora``."""
    return agora - agora % _M - (JANELA_MINUTOS - 1) * _M


def ticker_24h(
    simbolo: str, fechados_1m: Iterable[Candle], abertos: Vela | None, agora: int
) -> dict[str, Any] | None:
    """Resumo da janela. ``None`` sem nenhum dado nela."""
    inicio = inicio_janela(agora)
    trechos = [
        (c.abertura_preco, c.maxima, c.minima, c.fechamento, c.volume)
        for c in fechados_1m
        if c.abertura >= inicio and (abertos is None or c.abertura < abertos.t)
    ]
    if abertos is not None and abertos.t >= inicio:
        trechos.append((abertos.o, abertos.h, abertos.l, abertos.c, abertos.v))
    if not trechos:
        return None
    abertura, preco = trechos[0][0], trechos[-1][3]
    variacao = preco - abertura
    pct = (
        (variacao / abertura * 100).quantize(_CENTESIMO, ROUND_HALF_EVEN)
        if abertura
        else Decimal(0)
    )
    return {
        "simbolo": simbolo,
        "t": agora,
        "preco": decimal_texto(preco),
        "abertura": decimal_texto(abertura),
        "maxima": decimal_texto(max(t[1] for t in trechos)),
        "minima": decimal_texto(min(t[2] for t in trechos)),
        "volume": decimal_texto(sum((t[4] for t in trechos), start=Decimal(0))),
        "variacao": decimal_texto(variacao),
        "variacao_pct": f"{pct:.2f}",
    }
