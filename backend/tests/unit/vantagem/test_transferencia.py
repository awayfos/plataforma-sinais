import numpy as np
import pandas as pd

from sinais.backtest.precos import SeriePrecos
from sinais.vantagem.transferencia import diagnosticar, fechamento_no_fim, tabela

M = 60_000
T0 = 1_748_736_000_000
CORTE = 5 * M


def _cenario() -> tuple[pd.DataFrame, SeriePrecos, pd.Series, pd.Series]:
    t = np.arange(T0, T0 + 40 * M, 1000)
    c = np.full(len(t), 100.0)
    c[t + 1000 > T0 + 15 * M + 45_000] = 101.0  # sobe 45 s depois da decisão
    precos = SeriePrecos(t, c, c, 1000)
    m = pd.DataFrame({"c": c[::60]}, index=pd.Index(t[::60]))
    m["c"] = [c[i + 59] for i in range(0, len(c), 60)]  # fechamento do minuto
    spot = fechamento_no_fim(m)
    indice = spot * 0 + 100.0  # índice parado: sem lado
    indice.loc[T0 + 30 * M] = 99.0
    ops = pd.DataFrame(
        {
            "ativo": "ETHUSDT", "exp": "15m", "config": "B", "nivel": "5%",
            "conjunto": "descoberta", "decisao": [T0 + 15 * M], "slot": [T0 + 30 * M],
            "direcao": [1], "preco_entrada": [100.0], "preco_vencimento": [101.0],
        }
    )  # fmt: skip
    return ops, precos, spot, indice


def test_fontes_e_atrasos() -> None:
    ops, precos, spot, indice = _cenario()
    r = diagnosticar(ops, precos, spot, indice, CORTE)
    assert r["taxa_oficial"] == 1.0
    assert r["taxa_spot_1m"] == 1.0  # 100 na decisão, 101 no vencimento
    assert r["taxa_indice_1m"] == 0.0  # índice caiu
    assert r["frac_lado_diferente_indice"] == 1.0
    assert r["taxa_atraso_30s"] == 1.0  # entra a 100 antes da subida
    assert np.isnan(r["taxa_atraso_60s"])  # entra a 101 = vencimento: empate, fora
    assert r["n_atraso_60s"] == 0
    assert r["frac_reserva_entrada"] == 0.0


def test_atraso_fora_do_prazo_e_tabela() -> None:
    ops, precos, spot, indice = _cenario()
    ops = ops.assign(decisao=[T0 + 24 * M])  # 6 min antes: +120 s passa do prazo
    r = diagnosticar(ops, precos, spot, indice, CORTE)
    assert r["fora_janela_atraso_120s"] == 1 and r["fora_janela_atraso_30s"] == 0
    t = tabela(ops, precos, spot, None, {"15m": CORTE})
    assert list(t[["ativo", "exp", "nivel"]].iloc[0]) == ["ETHUSDT", "15m", "5%"]
    assert "taxa_indice_1m" not in t


def test_secao_do_relatorio() -> None:
    from sinais.vantagem.relatorio import secao_transferencia

    ops, precos, spot, indice = _cenario()
    t = tabela(ops, precos, spot, indice, {"15m": CORTE})
    texto = "\n".join(secao_transferencia(t))
    assert "DIAGNÓSTICO, sem direito a aprovação" in texto
    assert "| ETHUSDT | 15m | 5% | descoberta | 1 | 100.00% | 100.00% | 0.00% |" in texto
    assert secao_transferencia(None) == []
