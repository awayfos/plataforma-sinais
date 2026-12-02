import numpy as np
import pandas as pd

from sinais.backtest.precos import SeriePrecos
from sinais.core.dominio import Expiracao
from sinais.corretoras.regras import EXNOVA
from sinais.vantagem.janelas import linhas_janela, rotular
from sinais.vantagem.politicas import (
    OpcaoRecuo,
    imediata,
    parada_p1,
    primeira_por_slot,
    recuo,
    valor_esperado,
)

M = 60_000
T0 = 1_748_736_000_000  # múltiplo de 15 min
R15 = EXNOVA.regras[Expiracao.M15]
R30 = EXNOVA.regras[Expiracao.M30]


def test_dez_decisoes_por_slot_no_15m_e_vinte_no_30m() -> None:
    d = T0 + M * np.arange(1, 121)
    l15 = linhas_janela(d, R15)
    assert l15.groupby("slot").size().max() == 10
    um = l15[l15["slot"] == T0 + 30 * M]
    assert um["min_restantes"].tolist() == list(range(15, 5, -1))
    assert (um["decisao"] == T0 + M * np.arange(15, 25)).all()
    l30 = linhas_janela(d, R30)
    assert l30.groupby("slot").size().max() == 20
    assert sorted(l30[l30["slot"] == T0 + 60 * M]["min_restantes"].unique()) == list(range(11, 31))


def _serie(precos: dict[int, float], t_ini: int, t_fim: int, base: float = 100.0) -> SeriePrecos:
    """1 s constante em ``base``, com saltos dados em ``precos`` (instante → novo preço)."""
    t = np.arange(t_ini, t_fim, 1000)
    c = np.full(len(t), base)
    for inst, p in sorted(precos.items()):
        c[t + 1000 >= inst] = p  # candle que termina em inst ou depois
    return SeriePrecos(t, c, c, 1000)


def test_rotulo_com_vencimento_do_slot() -> None:
    venc = T0 + 30 * M
    s = _serie({venc - 60_000: 101.0}, T0, T0 + 40 * M)
    l = rotular(linhas_janela(np.array([T0 + 15 * M, T0 + 24 * M]), R15), s)  # noqa: E741
    assert l["alvo"].tolist() == [1.0, 1.0]
    assert (l["entrada_t"] - l["decisao"]).between(2000, 10_000).all()


def test_parada_p1_continua_depois_de_recusa() -> None:
    linhas = pd.DataFrame(
        {"slot": [1, 1, 1, 2], "decisao": [10, 20, 30, 40], "direcao": [1, -1, 1, 1]}
    )
    sim = linhas.assign(resultado=["FORA_DA_TOLERANCIA", "LOSS", "WIN", "SEM_DADO"])
    ops = parada_p1(linhas, np.ones(4, bool), sim)
    assert ops["decisao"].tolist() == [20]
    assert primeira_por_slot(linhas)["decisao"].tolist() == [10, 40]


def test_imediata_preserva_ordem_e_colunas() -> None:
    venc = T0 + 30 * M
    s = _serie({venc - 5000: 99.0}, T0, T0 + 40 * M)
    cand = pd.DataFrame({"decisao": [T0 + 20 * M, T0 + 16 * M], "direcao": [1, -1], "x": [7, 8]})
    atr = pd.Series([1.0, 1.0], index=cand["decisao"].to_numpy())
    r = imediata(cand, s, R15, atr)
    assert r["x"].tolist() == [7, 8]
    assert r["resultado"].tolist() == ["LOSS", "WIN"]


def test_recuo_entra_no_preco_melhor_ou_pula() -> None:
    d = T0 + 16 * M
    venc = T0 + 30 * M
    # compra: preço cai 0,6 em d + 30 s (recuo de 0,6 ATR), depois sobe a 100,2 no fim
    s = _serie({d + 30_000: 99.4, d + 300_000: 100.2}, T0, T0 + 40 * M)
    cand = pd.DataFrame({"decisao": [d], "direcao": [1], "slot": [venc]})
    atr = np.array([1.0])
    r = recuo(cand, s, R15, atr, OpcaoRecuo(0.5, 60, "pular"))
    assert r["entrada_t"].iloc[0] == d + 30_000 + 2000
    assert r["preco_entrada"].iloc[0] == 99.4
    assert r["resultado"].iloc[0] == "WIN"
    # sem recuo suficiente (k = 1): pula; com "entrar", entra no fim da espera
    assert recuo(cand, s, R15, atr, OpcaoRecuo(1.0, 60, "pular"))["resultado"].iloc[0] == "PULADO"
    e = recuo(cand, s, R15, atr, OpcaoRecuo(1.0, 60, "entrar"))
    assert e["entrada_t"].iloc[0] == d + 62_000
    # perseguir: preço correu a favor mais que 0,5 ATR antes da entrada no fim da espera
    s2 = _serie({d + 50_000: 100.8}, T0, T0 + 40 * M)
    p = recuo(cand, s2, R15, atr, OpcaoRecuo(0.25, 60, "entrar"))
    assert p["resultado"].iloc[0] == "FORA_DA_TOLERANCIA"


def test_recuo_respeita_o_prazo_de_compra() -> None:
    d = T0 + 24 * M  # 6 min antes do vencimento: prazo em d + 60 s − 1 ms
    venc = T0 + 30 * M
    s = _serie({}, T0, T0 + 40 * M)
    cand = pd.DataFrame({"decisao": [d], "direcao": [-1], "slot": [venc]})
    e = recuo(cand, s, R15, np.array([1.0]), OpcaoRecuo(0.5, 180, "entrar"))
    assert e["entrada_t"].iloc[0] <= venc - R15.corte_ms - 1


def test_valor_esperado() -> None:
    r = np.array(["WIN", "LOSS", "PULADO", "TIE"])
    assert np.isclose(valor_esperado(r, 0.86), (0.86 - 1) / 4)
