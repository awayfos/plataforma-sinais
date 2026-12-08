import io
import zipfile

import numpy as np
import pytest

from sinais.dados.derivativos import (
    ler_book_depth,
    ler_funding,
    ler_klines_futuros,
    ler_metrics,
    url_diario,
    url_mensal_futuros,
)

KL_CAB = "open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_quote_volume,ignore"  # noqa: E501
KL = [
    "1748736000000,104544.60,104599.60,104544.60,104599.50,72.711,1748736059999,7603109.2,1105,62.555,6540970.4,0",  # noqa: E501
    "1748736060000,104599.50,104599.60,104536.30,104554.50,64.235,1748736119999,6716735.0,1458,22.305,2332036.2,0",  # noqa: E501
]


def _zip(texto: str, nome: str = "x.csv") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(nome, texto)
    return buf.getvalue()


@pytest.mark.parametrize("cabecalho", [True, False])
def test_klines_futuros_com_e_sem_cabecalho(cabecalho: bool) -> None:
    texto = "\n".join(([KL_CAB] if cabecalho else []) + KL) + "\n"
    df = ler_klines_futuros(_zip(texto))
    assert df.index.tolist() == [1748736000000, 1748736060000]
    assert list(df.columns) == ["o", "h", "l", "c", "v", "vb", "n"]
    assert df["vb"].tolist() == [62.555, 22.305]
    assert df["c"].tolist() == [104599.5, 104554.5]


def test_funding() -> None:
    texto = "calc_time,funding_interval_hours,last_funding_rate\n1748764800002,8,0.00002335\n1748736000001,8,-0.00000582\n"  # noqa: E501
    df = ler_funding(_zip(texto))
    assert df.index.tolist() == [1748736000001, 1748764800002]
    assert df["taxa"].tolist() == [-0.00000582, 0.00002335]
    assert df["intervalo_h"].tolist() == [8.0, 8.0]


def test_metrics_ordena_e_converte_tempo() -> None:
    texto = (
        "create_time,symbol,sum_open_interest,sum_open_interest_value,count_toptrader_long_short_ratio,"  # noqa: E501
        "sum_toptrader_long_short_ratio,count_long_short_ratio,sum_taker_long_short_vol_ratio\n"
        "2025-06-15 00:05:00,BTCUSDT,78178.78,8232694817.29,1.0068,1.4930,0.8821,2.2740\n"
        "2025-06-15 00:00:00,BTCUSDT,78235.79,8238730133.20,1.0082,1.4898,0.8836,0.5794\n"
    )
    df = ler_metrics(_zip(texto))
    assert df.index.tolist() == [1749945600000, 1749945900000]
    assert list(df.columns) == [
        "oi",
        "oi_valor",
        "ls_top_contas",
        "ls_top_pos",
        "ls_contas",
        "taker_ls",
    ]
    assert df["oi"].tolist() == [78235.79, 78178.78]


def test_book_depth_largo() -> None:
    linhas = ["timestamp,percentage,depth,notional"]
    for ts in ("2025-06-15 00:00:08", "2025-06-15 00:00:38"):
        for p in (-5, -2, -1, -0.2, 0.2, 1, 2, 5):
            linhas.append(
                f"{ts},{p},{abs(p) * 10 + (1 if ts.endswith('38') else 0)},{abs(p) * 1000}"
            )
    df = ler_book_depth(_zip("\n".join(linhas) + "\n"))
    assert df.index.tolist() == [1749945608000, 1749945638000]
    assert df.loc[1749945608000, "b1"] == 10.0
    assert df.loc[1749945608000, "a5"] == 50.0
    assert df.loc[1749945638000, "b2"] == 21.0
    assert {"b1", "b2", "b5", "a1", "a2", "a5"} <= set(df.columns)
    assert np.isfinite(df.to_numpy()).all()


def test_urls() -> None:
    assert url_mensal_futuros("klines", "ETHUSDT", 2025, 6, "1m") == (
        "https://data.binance.vision/data/futures/um/monthly/klines/ETHUSDT/1m/ETHUSDT-1m-2025-06.zip"
    )
    assert url_mensal_futuros("fundingRate", "BTCUSDT", 2024, 11) == (
        "https://data.binance.vision/data/futures/um/monthly/fundingRate/BTCUSDT/"
        "BTCUSDT-fundingRate-2024-11.zip"
    )
    assert url_diario("metrics", "BTCUSDT", "2025-06-15") == (
        "https://data.binance.vision/data/futures/um/daily/metrics/BTCUSDT/"
        "BTCUSDT-metrics-2025-06-15.zip"
    )
