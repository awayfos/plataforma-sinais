# mypy: ignore-errors
"""Derivativos USD-M ao vivo: parsing, só-fechadas e montagem igual à da pesquisa."""

import json

import pytest

from sinais.dados.futuros import (
    ErroFuturos,
    Funding,
    Metrica,
    VelaFuturos,
    carimbo_5min,
    de_force_order_ws,
    de_funding_rest,
    de_linha_klines,
    de_mark_price_ws,
    de_oi_instantaneo,
    juntar_metricas,
    montar_fontes,
    so_fechadas,
)

M = 60_000
T0 = 1_748_736_000_000


def _linha(t: int, c: str = "2500.5") -> list:
    return [t, "2500", "2501", "2499", c, "10.5", t + M - 1, "26000", 77, "4.2", "10500", "0"]


def test_linha_de_kline_lida_com_taker_buy() -> None:
    v = de_linha_klines("ETHUSDT", _linha(T0))
    assert v == VelaFuturos("ETHUSDT", T0, 2500.0, 2501.0, 2499.0, 2500.5, 10.5, 4.2, 77)


@pytest.mark.parametrize("linha", [[1, 2], _linha(T0)[:5], ["x"] + _linha(T0)[1:]])
def test_kline_malformado_falha(linha: list) -> None:
    with pytest.raises(ErroFuturos):
        de_linha_klines("ETHUSDT", linha)


def test_numero_nao_finito_falha() -> None:
    linha = _linha(T0, c="NaN")
    with pytest.raises(ErroFuturos):
        de_linha_klines("ETHUSDT", linha)


def test_so_fechadas_descarta_a_vela_em_formacao() -> None:
    velas = [de_linha_klines("ETHUSDT", _linha(T0 + i * M)) for i in range(3)]
    # agora = exatamente o fechamento da 2ª: a 3ª (em formação) não vale
    assert [v.abertura for v in so_fechadas(velas, T0 + 2 * M)] == [T0, T0 + M]
    assert so_fechadas(velas, T0 + 2 * M - 1) == [velas[0]]


def test_funding_oi_instantaneo() -> None:
    f = de_funding_rest({"symbol": "ETHUSDT", "fundingTime": T0, "fundingRate": "0.0001"})
    assert f == Funding("ETHUSDT", T0, 0.0001, 8.0)
    o = de_oi_instantaneo({"symbol": "ETHUSDT", "time": T0, "openInterest": "123.4"})
    assert o.oi == 123.4
    with pytest.raises(ErroFuturos):
        de_funding_rest({"symbol": "ETHUSDT"})
    with pytest.raises(ErroFuturos):
        de_oi_instantaneo({"symbol": "ETHUSDT"})


def _hist(ts: list[int], campo: str, base: float) -> list[dict]:
    return [{"symbol": "ETHUSDT", campo: str(base + i), "timestamp": t} for i, t in enumerate(ts)]


def test_juntar_metricas_so_carimbos_completos() -> None:
    ts = [T0, T0 + 5 * M, T0 + 10 * M]
    oi = [
        {"sumOpenInterest": str(100 + i), "sumOpenInterestValue": "5", "timestamp": t}
        for i, t in enumerate(ts)
    ]
    top = _hist(ts, "longShortRatio", 1.0)
    cont = _hist(ts[:2], "longShortRatio", 2.0)  # falta o 3º carimbo
    tk = _hist(ts, "buySellRatio", 0.5)
    m = juntar_metricas("ETHUSDT", oi, top, cont, tk, observado_em=T0 + 20 * M)
    assert [x.carimbo for x in m] == ts[:2]
    assert m[1] == Metrica("ETHUSDT", ts[1], 101.0, 5.0, 2.0, 3.0, 1.5, T0 + 20 * M)
    with pytest.raises(ErroFuturos):
        juntar_metricas("X", [{"timestamp": 1}], [], [], [], 0)


def test_mark_price_e_outros_eventos() -> None:
    msg = {"e": "markPriceUpdate", "E": T0, "s": "ETHUSDT", "p": "2500.1", "i": "2499.9",
           "P": "2500", "r": "0.0001", "T": T0 + 3_600_000}  # fmt: skip
    m = de_mark_price_ws(json.dumps({"stream": "ethusdt@markPrice@1s", "data": msg}))
    assert m is not None and (m.mark, m.indice, m.funding) == (2500.1, 2499.9, 0.0001)
    assert de_mark_price_ws(json.dumps({"e": "outro"})) is None
    for ruim in ("{", "[]", json.dumps({"e": "markPriceUpdate"})):
        with pytest.raises(ErroFuturos):
            de_mark_price_ws(ruim)


def _force(**o: str) -> str:
    base = {"s": "ETHUSDT", "S": "SELL", "q": "1", "p": "2400", "ap": "2401", "z": "0.8",
            "T": T0}  # fmt: skip
    return json.dumps({"e": "forceOrder", "E": T0, "o": {**base, **o}})


def test_force_order() -> None:
    liq = de_force_order_ws(_force())
    assert liq is not None and (liq.lado, liq.preco, liq.qtd) == ("SELL", 2401.0, 0.8)
    # sem preço médio nem qtd executada, cai para o preço e qtd da ordem
    liq = de_force_order_ws(_force(ap="0", z="0"))
    assert liq is not None and (liq.preco, liq.qtd) == (2400.0, 1.0)
    assert de_force_order_ws(json.dumps({"e": "x"})) is None
    for ruim in ("{", "[]", _force(S="HOLD"), json.dumps({"e": "forceOrder", "o": {}})):
        with pytest.raises(ErroFuturos):
            de_force_order_ws(ruim)


def test_montar_fontes_tem_a_forma_da_pesquisa() -> None:
    velas = [de_linha_klines("ETHUSDT", _linha(T0 + i * M)) for i in range(3)]
    vazio = montar_fontes([], [], [], [])
    assert (vazio.futuros, vazio.premio, vazio.funding, vazio.metrics) == (None,) * 4
    f = montar_fontes(
        [*velas, velas[0]],  # duplicada some
        velas,
        [Funding("ETHUSDT", T0, 0.0001)],
        [Metrica("ETHUSDT", T0, 1, 2, 3, 4, 5)],
    )
    assert list(f.futuros.columns) == ["o", "h", "l", "c", "v", "vb", "n"]
    assert len(f.futuros) == 3 and f.futuros.index.name == "abertura"
    assert list(f.funding.columns) == ["taxa", "intervalo_h"]
    assert list(f.metrics.columns) == ["oi", "oi_valor", "ls_top_pos", "ls_contas", "taker_ls"]
    assert f.livro is None


def test_carimbo_5min() -> None:
    assert carimbo_5min(T0 + 7 * M + 5) == T0 + 5 * M


def test_deslocamento_do_carimbo_alinha_ao_arquivo() -> None:
    um = [{"sumOpenInterest": "1", "sumOpenInterestValue": "2", "timestamp": T0 + 5 * M}]
    r = [{"longShortRatio": "1", "timestamp": T0 + 5 * M}]
    tk = [{"buySellRatio": "1", "timestamp": T0 + 5 * M}]
    [m] = juntar_metricas("X", um, r, r, tk, 0, deslocamento_ms=5 * M)
    assert m.carimbo == T0
