# mypy: ignore-errors
"""Janela REAL gravada pelo job ``fontes-vivas`` (``gravar_janela``): os parsers aceitam o que a
Binance devolve de verdade e o ``fs-3`` sai da janela sem buracos. Pula se não houver gravação
(env ``SINAIS_JANELA_GRAVADA`` ou ``tests/fixtures/vivo/janela.json``)."""

import json
import os
from pathlib import Path

import numpy as np
import pytest

from sinais.dados.futuros import (
    de_funding_rest,
    de_linha_klines,
    juntar_metricas,
    montar_fontes,
)
from sinais.features.fs3 import ATRASO_METRICS_MS, MINUTO_MS, disponibilidade, montar_fs3

CAMINHO = Path(
    os.environ.get("SINAIS_JANELA_GRAVADA")
    or Path(__file__).resolve().parents[2] / "fixtures" / "vivo" / "janela.json"
)
pytestmark = pytest.mark.skipif(not CAMINHO.exists(), reason="sem janela gravada")


@pytest.fixture(scope="module")
def bruto():
    return json.loads(CAMINHO.read_text())["bruto"]


def test_janela_real_vira_fontes_e_fs3_sem_olhar_para_frente(bruto) -> None:
    fut = [de_linha_klines("ETHUSDT", x) for x in bruto["klines"]]
    pre = [de_linha_klines("ETHUSDT", x) for x in bruto["premio"]]
    fund = [de_funding_rest(x) for x in bruto["funding"]]
    met = juntar_metricas(
        "ETHUSDT", bruto["openInterestHist"], bruto["topLongShortPositionRatio"],
        bruto["globalLongShortAccountRatio"], bruto["takerlongshortRatio"], observado_em=0,
    )  # fmt: skip
    assert len(fut) >= 1400 and len(pre) >= 1400 and fund and met
    fon = montar_fontes(fut, pre, fund, met)
    spot = fon.futuros[["o", "h", "l", "c", "v", "vb"]]  # o spot real não é necessário aqui
    meio = int(spot.index[len(spot) // 2]) + MINUTO_MS
    visivel = disponibilidade(fon, meio)
    assert visivel.futuros.index.max() <= meio - MINUTO_MS
    assert visivel.metrics.index.max() <= meio - ATRASO_METRICS_MS
    fs3 = montar_fs3(spot, visivel)
    assert not np.isinf(fs3.to_numpy()).any()
    assert fs3["d_funding_ultimo"].notna().iloc[-1]
