import math

import pandas as pd

from sinais.vantagem.cartao import montar_cartao
from sinais.vantagem.curva import aplicar_bh, curva, dias_dos_meses, melhor_celula, pareado, resumo


def _ops(resultados: list[str], ativo: str = "BTCUSDT", mes: str = "2025-06") -> pd.DataFrame:
    n = len(resultados)
    return pd.DataFrame(
        {
            "resultado": resultados,
            "preco_entrada": [100.0] * n,
            "preco_vencimento": [100.0 + (3 if i % 2 else 10) for i in range(n)],
            "banda": [5.0] * n,
            "ativo": ativo,
            "mes": mes,
            "slot": range(n),
            "config": "B",
            "nivel": "10%",
        }
    )


def test_resumo_faixa_incerta_pessimista() -> None:
    ops = _ops(["WIN", "WIN", "LOSS", "TIE"])  # Δ: 10, 3, 10, 3 → incertas: 2ª e 4ª
    r = resumo(ops, 0.86, dias=2)
    assert (r.n, r.wins, r.empates) == (3, 2, 1)
    assert math.isclose(r.taxa, 2 / 3)
    assert math.isclose(r.ops_dia, 2.0)
    assert math.isclose(r.frac_incerta, 0.5)
    # pessimista: o WIN incerto vira LOSS e o empate incerto conta como LOSS → 1 / 4
    assert math.isclose(r.taxa_pessimista, 1 / 4)
    assert math.isclose(r.ve, (2 * 0.86 - 1) / 4)


def test_curva_bh_e_melhor_celula() -> None:
    ops = pd.concat(
        [_ops(["WIN"] * 70 + ["LOSS"] * 30), _ops(["WIN"] * 5 + ["LOSS"] * 5, "ETHUSDT")]
    )
    linhas = curva(ops, 0.86, 30, ["B"], ["BTCUSDT", "ETHUSDT"])
    assert [x.ativo for x in linhas] == ["BTCUSDT", "ETHUSDT", "BTC+ETH"]
    bh = aplicar_bh(linhas[:2], "teste")
    assert [x.bh for x in bh] == [True, False]
    assert melhor_celula(linhas).ativo == "BTCUSDT"  # type: ignore[union-attr]
    assert dias_dos_meses(["2025-06", "2025-07", "2025-06"]) == 61


def test_pareado_mcnemar() -> None:
    a = _ops(["WIN", "WIN", "LOSS", "WIN"])
    b = _ops(["WIN", "LOSS", "LOSS", "LOSS"])
    p = pareado("x", a, b)
    assert (p.comuns, p.discordantes_1, p.discordantes_2) == (4, 2, 0)


def test_cartao_venda() -> None:
    c = montar_cartao(-1, 15, 5, 60_000.0, 40.0, 1_748_737_800_000, 0.574, 812, (0.54, 0.608))
    t = c.texto()
    assert t.startswith(
        "VENDER · 15 min · faixa de preço de venda 59.980,00–60.020,00 · 57% de chance"
    )
    assert "n = 812" in t and "IC 95% 54.0–60.8%" in t
    assert "compra até 2025-06-01 00:25 UTC" in t
    r = montar_cartao(
        -1, 15, 5, 60_000.0, 40.0, 1_748_737_800_000, 0.6, 10, (0.3, 0.8), recuo_k=0.5
    )
    assert (r.faixa_min, r.faixa_max) == (60_020.0, 60_040.0)


def test_rotulo_conjunto() -> None:
    from sinais.vantagem.avaliacao import rotulo_conjunto

    assert rotulo_conjunto(1, 5, 9) == "descoberta"
    assert rotulo_conjunto(5, 5, 9) == "holdout_visto"
    assert rotulo_conjunto(9, 5, 9) == "confirmatoria"
    assert rotulo_conjunto(9, 5, None) == "holdout_visto"
