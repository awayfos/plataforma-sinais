import numpy as np
import pandas as pd

from sinais.vantagem.indicadores import (
    Avaliacao,
    avaliar_regras,
    blocos_fechados,
    buscar,
    no_minuto,
    selecionar,
    sinais_regras,
)

from .sinteticos import M, spot_1m


def test_105_regras_com_valores_validos() -> None:
    s = sinais_regras(spot_1m(2000, semente=2))
    assert s.shape[1] == 105
    assert set(np.unique(s.to_numpy())) <= {-1, 0, 1}
    assert (s.abs().sum() > 0).sum() > 60  # a maioria dispara em 2000 minutos


def test_bloco_fechado_so_depois_do_fim() -> None:
    df = spot_1m(60)
    q = blocos_fechados(df, 15)
    v = no_minuto(df, q["c"], 15)
    b0 = int(df.index[0]) // (15 * M)
    # minuto 13 (decisão no fim do 14º minuto): bloco 0 ainda aberto; minuto 14: fechado
    assert np.isnan(v[13])
    assert v[14] == q.loc[b0, "c"] == df["c"].iloc[14]


def test_avaliar_primeiro_sinal_por_slot() -> None:
    sinais = np.array([[0, 1], [1, -1], [-1, 0], [1, 1]])
    slot = np.array([1, 1, 2, 2])
    alvo = np.array([1.0, 1.0, 0.0, np.nan])
    a = avaliar_regras(sinais, ["x", "y"], slot, alvo)
    assert (a[0].n, a[0].taxa) == (2, 1.0)  # slot 1 linha 1 (compra, alta); slot 2 linha 2 (venda)
    assert a[1].n == 1  # slot 2: primeiro sinal na linha 3, sem rótulo


def test_buscar_e_selecionar() -> None:
    treino = [Avaliacao(f"r{i}", 300, 0.5 + i / 100, 0.45 + i / 100) for i in range(8)]
    treino.append(Avaliacao("pequena", 50, 0.9, 0.8))
    fin = buscar(treino)
    assert fin == ["r7", "r6", "r5", "r4", "r3"]
    cal = [
        Avaliacao("r3", 40, 0.7, 0.5),
        Avaliacao("r7", 40, 0.6, 0.5),
        Avaliacao("r6", 10, 0.9, 0.5),
    ]
    assert selecionar(fin, cal) == "r3"
    assert selecionar(fin, []) == "r7"
    assert selecionar([], cal) is None


def test_sem_vazamento_com_serie_cortada() -> None:
    df = spot_1m(1500, semente=8)
    completo = sinais_regras(df)
    for pos in (400, 777, 1499):
        cortado = sinais_regras(df.iloc[: pos + 1]).iloc[-1]
        assert (cortado == completo.iloc[pos]).all(), pos


def test_mutacao_bloco_em_formacao_e_apanhada() -> None:
    """O mesmo teste de corte apanha o vazamento de tratar o bloco em formação como fechado."""
    df = spot_1m(1500, semente=8)

    def errado(d: pd.DataFrame) -> np.ndarray:
        q = blocos_fechados(d, 15)
        return np.asarray(q["c"].reindex(d.index.to_numpy() // (15 * M)).to_numpy())

    completo = errado(df)
    diferencas = [
        pos
        for pos in (400, 777, 1001)
        if not np.isclose(errado(df.iloc[: pos + 1])[-1], completo[pos], equal_nan=True)
    ]
    assert diferencas != []
