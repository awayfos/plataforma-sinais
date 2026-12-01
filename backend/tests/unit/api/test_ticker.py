"""Estatísticas de 24 h (janela móvel de 1440 minutos, como o ticker 24h da Binance)."""

from decimal import Decimal

from sinais.api.ticker import JANELA_MINUTOS, ticker_24h
from sinais.core.dominio import TempoGrafico
from sinais.dados.modelos import Candle
from sinais.dados.vela_formacao import Vela

M = 60_000
T9 = 1795597200000
D_ = Decimal


def vela(abertura: int, o: str, h: str, l: str, c: str, v: str = "1") -> Candle:  # noqa: E741
    return Candle(
        "BTCUSDT", M, abertura, D_(o), D_(h), D_(l), D_(c), D_(v), D_(0), 1, D_(0), "binance"
    )


def test_janela_de_1440_minutos_com_os_abertos() -> None:
    agora = T9 + 30_000  # 09:00:30, minuto atual 09:00 (aberto)
    fora = vela(T9 - JANELA_MINUTOS * M, "1", "999", "1", "1")  # saiu da janela
    dentro = [
        vela(T9 - 1439 * M, "100", "105", "95", "101", "2"),
        vela(T9 - M, "101", "103", "90", "102", "3"),
    ]
    abertos = Vela(TempoGrafico.M1, T9, D_("102"), D_("110"), D_("101"), D_("108"), D_("1.5"))
    t = ticker_24h("BTCUSDT", [fora, *dentro], abertos, agora)
    assert t == {
        "simbolo": "BTCUSDT",
        "t": agora,
        "preco": "108",
        "abertura": "100",
        "maxima": "110",
        "minima": "90",
        "volume": "6.5",
        "variacao": "8",
        "variacao_pct": "8.00",
    }


def test_sem_abertos_usa_o_ultimo_fechado_e_sem_dados_devolve_none() -> None:
    agora = T9 + 5 * M
    t = ticker_24h("BTCUSDT", [vela(T9, "200", "200", "150", "150")], None, agora)
    assert t is not None
    assert (t["preco"], t["variacao"], t["variacao_pct"]) == ("150", "-50", "-25.00")
    assert ticker_24h("BTCUSDT", [], None, agora) is None
