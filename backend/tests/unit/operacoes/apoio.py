"""Velas sintéticas de teste (dados simulados, nunca reais)."""

from decimal import Decimal

from sinais.dados.modelos import Candle

T0 = 1795575600000  # 2026-11-25T03:00:00Z, alinhado a 1h
S = 1000
M = 60_000


def vela(
    t: int, preco: str, intervalo_ms: int = S, simbolo: str = "BTCUSDT", c: str | None = None
) -> Candle:
    o = Decimal(preco)
    f = Decimal(c) if c is not None else o
    return Candle(
        simbolo, intervalo_ms, t, o, max(o, f), min(o, f), f,
        Decimal(1), Decimal(100), 1, Decimal("0.5"), "teste",
    )  # fmt: skip
