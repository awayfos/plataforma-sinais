import numpy as np
import pandas as pd

from sinais.backtest.walk_forward import Dobra
from sinais.vantagem.situacoes_meta import avaliar_familias, flags_situacoes

M = 60_000
D = 86_400_000


def test_flags_ultima_direcao_na_janela() -> None:
    ev = pd.DataFrame(
        {"situacao": ["S1", "S1", "S7"], "decisao": [10 * M, 20 * M, 21 * M], "direcao": [1, -1, 1]}
    )
    f = flags_situacoes(np.array([5 * M, 10 * M, 24 * M, 40 * M]), ev, 15 * M)
    assert f[:, 0].tolist() == [0, 1, -1, 0]
    assert f[:, 6].tolist() == [0, 0, 1, 0]


def test_familias_juntam_ativos_e_um_por_slot() -> None:
    rng = np.random.default_rng(0)
    n = 3000
    dec = np.sort(rng.integers(0, 30 * D, n)) // M * M
    direcao = rng.choice([-1, 1], n)
    x = rng.normal(size=(n, 2)).astype("float32")
    alvo = np.where(x[:, 0] > 0, (direcao > 0).astype(float), (direcao < 0).astype(float))
    meta = pd.DataFrame(
        {
            "ativo": rng.choice(["BTCUSDT", "ETHUSDT"], n),
            "familia": "S2",
            "decisao": dec,
            "slot": (dec // (15 * M) + 1) * 15 * M,
            "direcao": direcao,
            "alvo": alvo,
            "resultado": np.where(alvo == (direcao > 0), "WIN", "LOSS"),
        }
    )
    dobras = [Dobra((0, 20 * D), (20 * D, 25 * D), (25 * D, 30 * D))]
    ops = avaliar_familias(meta, x, dobras, {25 * D: "2025-06"})
    todos = ops[ops["nivel"] == "todos"]
    meta50 = ops[ops["nivel"] == "meta 50%"]
    assert not todos.duplicated(["ativo", "slot"]).any()
    assert (meta50["resultado"] == "WIN").mean() > (todos["resultado"] == "WIN").mean() + 0.2
