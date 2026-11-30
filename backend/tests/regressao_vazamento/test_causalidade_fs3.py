"""Regressão de vazamento do ``fs-3`` e do radar: a linha do minuto t só usa o que estava disponível
na decisão t + 60 s (``fs3.disponibilidade``: metrics com 5 min de atraso, livro até a decisão
etc.).

**Validado por mutação, de forma programática:** cada construtor com vazamento abaixo precisa ser
apanhado pelo mesmo verificador (``test_mutacao_*``)."""

from collections.abc import Callable
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from sinais.features.fs3 import FontesDerivativos, disponibilidade, montar_fs3
from sinais.features.radar import montar_radar

from ..unit.vantagem.sinteticos import M, fontes, spot_1m

SPOT = spot_1m(1800, semente=5)
F = fontes(SPOT, semente=6)
CORTES = sorted(np.random.default_rng(3).choice(np.arange(300, 1790), 12, replace=False).tolist())

Construtor = Callable[[pd.DataFrame, FontesDerivativos], pd.DataFrame]


def violacoes(construtor: Construtor) -> list[str]:
    completo = construtor(SPOT, F)
    rng = np.random.default_rng(9)
    saida = []
    for pos in CORTES:
        decisao = int(SPOT.index[pos]) + M
        cortado = construtor(SPOT.iloc[: pos + 1], disponibilidade(F, decisao))
        # futuro embaralhado: os dados posteriores à decisão viram ruído
        futuro = SPOT.copy()
        depois = futuro.index.to_numpy() > SPOT.index[pos]
        futuro.loc[depois, ["o", "h", "l", "c"]] *= rng.uniform(0.9, 1.1, (depois.sum(), 1))
        embaralhado = construtor(futuro, F)
        for nome, outro in (("cortado", cortado.iloc[-1]), ("embaralhado", embaralhado.iloc[pos])):
            a = completo.iloc[pos].to_numpy(dtype="float64")
            b = outro.reindex(completo.columns).to_numpy(dtype="float64")
            ruins = completo.columns[~np.isclose(a, b, rtol=1e-9, atol=1e-12, equal_nan=True)]
            saida += [f"{pos}/{nome}/{c}" for c in ruins]
    return saida


def _fs3(spot: pd.DataFrame, f: FontesDerivativos) -> pd.DataFrame:
    return montar_fs3(spot, f)


def _radar(spot: pd.DataFrame, f: FontesDerivativos) -> pd.DataFrame:
    return montar_radar(spot)


def test_fs3_sem_vazamento() -> None:
    assert violacoes(_fs3) == []


def test_radar_sem_vazamento() -> None:
    assert violacoes(_radar) == []


def test_cobertura_das_fontes() -> None:
    linha = montar_fs3(SPOT, F).iloc[CORTES[-1]]
    assert linha.notna().mean() > 0.95


# --- mutações: todas precisam ser apanhadas ---------------------------------------------------


def _shift_futuro(spot: pd.DataFrame, f: FontesDerivativos) -> pd.DataFrame:
    x = montar_fs3(spot, f)
    x["d_taxa_compra_fut_5"] = x["d_taxa_compra_fut_5"].shift(-1)
    return x


def _metrics_sem_atraso(spot: pd.DataFrame, f: FontesDerivativos) -> pd.DataFrame:
    return montar_fs3(spot, f, atraso_metrics_ms=0)


def _livro_adiantado(spot: pd.DataFrame, f: FontesDerivativos) -> pd.DataFrame:
    assert f.livro is not None
    livro = f.livro.copy()
    livro.index = livro.index - 45_000  # instantâneo de 45 s depois tratado como presente
    return montar_fs3(spot, replace(f, livro=livro))


def _funding_seguinte(spot: pd.DataFrame, f: FontesDerivativos) -> pd.DataFrame:
    assert f.funding is not None
    fund = f.funding.copy()
    fund.index = fund.index - 8 * 3_600_000  # taxa do próximo funding antes da liquidação
    return montar_fs3(spot, replace(f, funding=fund))


def _bfill_premio(spot: pd.DataFrame, f: FontesDerivativos) -> pd.DataFrame:
    x = montar_fs3(spot, f)
    x["d_premio_med_60"] = x["d_premio_med_60"].bfill(limit=3)
    x.loc[x.index[::7], "d_premio_med_60"] = np.nan
    x["d_premio_med_60"] = x["d_premio_med_60"].bfill()
    return x


def _radar_vela_aberta(spot: pd.DataFrame, f: FontesDerivativos) -> pd.DataFrame:
    x = montar_radar(spot)
    x["rad_pos_15"] = x["rad_pos_15"].shift(-1)
    return x


@pytest.mark.parametrize(
    "mutante",
    [_shift_futuro, _metrics_sem_atraso, _livro_adiantado, _funding_seguinte, _bfill_premio,
     _radar_vela_aberta],
)  # fmt: skip
def test_mutacao_e_apanhada(mutante: Construtor) -> None:
    assert violacoes(mutante) != []
