"""aggTrades -> barras de 1 s: tempo de evento, lado do agressor e alinhamento spot/futuros."""

from __future__ import annotations

import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from sinais.dados import aggtrades as at


def _trades(t: list[int], p: list[float], q: list[float], venda: list[bool]) -> pd.DataFrame:
    return pd.DataFrame({"t": t, "preco": p, "qtd": q, "vendedor_maker": venda})


def test_barra_agrega_ohlc_e_lado_do_agressor() -> None:
    tr = _trades(
        [1000, 1500, 1999, 2000], [10, 12, 9, 20], [1, 2, 4, 8], [False, True, False, True]
    )
    b = at.barras_1s(tr)
    assert list(b.index) == [1000, 2000]
    s1 = b.loc[1000]
    assert (s1["o"], s1["h"], s1["l"], s1["c"]) == (10, 12, 9, 9)
    assert s1["vb"] == 1 + 4  # is_buyer_maker=False: o agressor COMPROU
    assert s1["vs"] == 2
    assert s1["n"] == 3
    assert b.loc[2000, "vs"] == 8


def test_negocio_em_1999_ms_pertence_ao_segundo_que_termina_em_2000() -> None:
    b = at.barras_1s(_trades([1999], [1.0], [1.0], [False]))
    assert list(b.index) == [1000]  # a barra [1000, 2000) só é conhecida em 2000


def test_ordem_de_chegada_nao_importa_so_o_tempo_de_evento() -> None:
    tr = _trades([1900, 1100, 1500], [3.0, 1.0, 2.0], [1, 1, 1], [False] * 3)
    b = at.barras_1s(tr)
    assert (b.loc[1000, "o"], b.loc[1000, "c"]) == (1.0, 3.0)


def test_microssegundos_do_spot_viram_milissegundos() -> None:
    assert list(at.normalizar_ms(np.array([1_735_689_600_123_456]))) == [1_735_689_600_123]
    assert list(at.normalizar_ms(np.array([1_735_689_600_123]))) == [1_735_689_600_123]


def test_spot_em_microssegundos_e_futuros_em_ms_caem_na_mesma_grade(tmp_path: object) -> None:
    ms = [1_735_689_600_100, 1_735_689_600_900, 1_735_689_601_500]
    futuros = "\n".join(
        ["agg_trade_id,price,quantity,first_trade_id,last_trade_id,transact_time,is_buyer_maker"]
        + [f"{i},100.{i},1.0,{i},{i},{t},{'true' if i == 1 else 'false'}" for i, t in enumerate(ms)]
    )
    spot = "\n".join(
        f"{i},100.{i},1.0,{i},{i},{t * 1000 + 7},{'True' if i == 1 else 'False'},True"
        for i, t in enumerate(ms)
    )
    bf = at.barras_do_zip(_zip(futuros))
    bs = at.barras_do_zip(_zip(spot))
    assert list(bf.index) == list(bs.index) == [1_735_689_600_000, 1_735_689_601_000]
    pd.testing.assert_frame_equal(bf, bs)


def _zip(texto: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("x.csv", texto)
    return buf.getvalue()


def test_unir_pedacos_igual_ao_todo_inclusive_segundo_dividido() -> None:
    rng = np.random.default_rng(1)
    t = np.sort(rng.integers(0, 20_000, 500))
    tr = _trades(
        t.tolist(),
        rng.uniform(10, 11, 500).tolist(),
        rng.uniform(1, 2, 500).tolist(),
        (rng.random(500) < 0.5).tolist(),
    )
    todo = at.barras_1s(tr)
    unido = at.unir_barras([at.barras_1s(tr.iloc[:237]), at.barras_1s(tr.iloc[237:])])
    pd.testing.assert_frame_equal(todo, unido)


def test_barras_do_zip_em_pedacos_pequenos_igual_ao_todo() -> None:
    linhas = [f"{i},{100 + i % 7},1.5,{i},{i},{1000 + 37 * i},{'true' if i % 3 else 'false'}"
              for i in range(400)]  # fmt: skip
    z = _zip("\n".join(linhas))  # sem cabeçalho
    pd.testing.assert_frame_equal(at.barras_do_zip(z, 50), at.barras_do_zip(z, 10_000))


def test_vazio_e_url() -> None:
    assert at.barras_1s(_trades([], [], [], [])).empty
    assert at.unir_barras([]).empty
    assert at.url_diario_aggtrades("spot", "BTCUSDT", "2026-03-10").endswith(
        "/spot/daily/aggTrades/BTCUSDT/BTCUSDT-aggTrades-2026-03-10.zip"
    )
    assert "/futures/um/daily/aggTrades/" in at.url_diario_aggtrades(
        "futuros", "ETHUSDT", "2026-03-10"
    )
    with pytest.raises(ValueError):
        at.url_diario_aggtrades("opcoes", "BTCUSDT", "2026-03-10")
