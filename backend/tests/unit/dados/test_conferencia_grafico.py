"""Conferência do gráfico: divergências contra o oficial e barras por amplitude."""

from dataclasses import replace
from decimal import Decimal

from sinais.dados.conferencia_grafico import conferir
from sinais.dados.modelos import Candle

M15 = 15 * 60_000
T0 = 1795575600000


def c(i: int, h: str, l: str) -> Candle:  # noqa: E741
    return Candle(
        "BTCUSDT", M15, T0 + i * M15, Decimal("100"), Decimal(h), Decimal(l), Decimal("100"),
        Decimal("1"), Decimal("0"), 1, Decimal("0"), "agregado",
    )  # fmt: skip


def test_ordena_por_amplitude_e_acusa_divergencia() -> None:
    nossas = [(c(0, "101", "99"), 15), (c(1, "110", "95"), 15)]
    oficiais = [c(0, "101", "99"), replace(c(1, "110", "95"), volume=Decimal("2"))]
    divergencias, barras = conferir(oficiais, nossas)
    assert [(d.abertura, d.campo) for d in divergencias] == [(T0 + M15, "volume")]
    assert [b.amplitude_pct for b in barras] == [Decimal("15.79"), Decimal("2.02")]
    assert barras[0].minutos == 15
