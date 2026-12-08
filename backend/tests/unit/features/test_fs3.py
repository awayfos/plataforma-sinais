import numpy as np
import pandas as pd

from sinais.features.fs3 import FontesDerivativos, features_sessao, montar_fs3

from ..vantagem.sinteticos import T0, M, fontes, spot_1m

SPOT = spot_1m(600)
F = fontes(SPOT)
FS3 = montar_fs3(SPOT, F)


def test_mesmo_indice_e_colunas() -> None:
    assert FS3.index.equals(SPOT.index)
    esperadas = {
        "d_taxa_compra_fut_5", "d_base", "d_base_z_60", "d_premio", "d_premio_z_1440",
        "d_funding_ultimo", "d_min_ate_funding", "d_oi_var_5", "d_oi_var_60", "d_ls_top",
        "d_taker_ls", "d_liq_5", "d_livro_desb_1", "d_livro_desb_5", "d_livro_var_desb_1_15",
        "cal_min_abertura_ny", "cal_min_abertura_londres", "cal_fim_de_semana",
    }  # fmt: skip
    assert esperadas <= set(FS3.columns)


def test_base_e_taxa_do_futuro() -> None:
    i = 100
    fut = F.futuros
    assert fut is not None
    t = SPOT.index[i]
    esperado = np.log(fut.loc[t, "c"] / SPOT["c"].iloc[i])
    assert np.isclose(FS3["d_base"].iloc[i], esperado)
    assert np.isclose(FS3["d_taxa_compra_fut_1"].iloc[i], fut.loc[t, "vb"] / fut.loc[t, "v"])
    assert np.isnan(FS3["d_base"].iloc[202])  # minuto sem futuros


def test_funding_usa_ultima_liquidacao_ate_a_decisao() -> None:
    assert F.funding is not None
    ft = F.funding.index.to_numpy()
    for i in (0, 479, 480, 481):
        d = int(SPOT.index[i]) + M
        j = np.searchsorted(ft, d, side="right") - 1
        assert FS3["d_funding_ultimo"].iloc[i] == F.funding["taxa"].iloc[j]
        assert np.isclose(FS3["d_min_ate_funding"].iloc[i], (ft[j] + 8 * 3_600_000 - d) / M)


def test_metrics_com_atraso_estrito_de_5_minutos_e_1_s() -> None:
    assert F.metrics is not None
    # decisão às T0 + 20 min: o carimbo T0 + 15 min só vale depois de T0 + 20 min + 1 s (estrito);
    # o último utilizável é T0 + 10 min
    i = 19
    oi = F.metrics["oi"]
    esperado = np.log(oi.loc[T0 + 10 * M] / oi.loc[T0 + 5 * M])
    assert np.isclose(FS3["d_oi_var_5"].iloc[i], esperado)
    assert np.isclose(FS3["d_ls_top"].iloc[i], np.log(F.metrics["ls_top_pos"].loc[T0 + 10 * M]))
    # decisão às T0 + 21 min: T0 + 15 min já vale
    assert np.isclose(FS3["d_ls_top"].iloc[20], np.log(F.metrics["ls_top_pos"].loc[T0 + 15 * M]))


def test_livro_ultimo_instantaneo() -> None:
    assert F.livro is not None
    i = 300
    d = int(SPOT.index[i]) + M
    lt = F.livro.index.to_numpy()
    j = np.searchsorted(lt, d, side="right") - 1
    b, a = F.livro["b2"].iloc[j], F.livro["a2"].iloc[j]
    assert np.isclose(FS3["d_livro_desb_2"].iloc[i], (b - a) / (b + a))


def test_sem_fontes_so_sessoes() -> None:
    so = montar_fs3(SPOT, FontesDerivativos())
    assert set(so.columns) == {
        "cal_min_abertura_ny",
        "cal_min_abertura_londres",
        "cal_fim_de_semana",
    }


def test_sessoes_com_horario_de_verao() -> None:
    # 2025-06-02 13:30 UTC = 09:30 em Nova York (EDT); 2025-01-06 14:30 UTC = 09:30 (EST)
    verao = int(pd.Timestamp("2025-06-02 13:30", tz="UTC").value // 1_000_000)
    inverno = int(pd.Timestamp("2025-01-06 14:30", tz="UTC").value // 1_000_000)
    s = features_sessao(np.array([verao, inverno]))
    assert s["cal_min_abertura_ny"].tolist() == [0.0, 0.0]
    # Londres: 07:00 UTC em junho (BST) = 08:00 local
    assert features_sessao(np.array([verao - 390 * M]))["cal_min_abertura_londres"][0] == 0.0
    assert s["cal_fim_de_semana"].tolist() == [0.0, 0.0]
