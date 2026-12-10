"""Harness do pré-registro de seletividade extrema (H-SEL) e meta-rotulagem (H-META).

Escrito antes da implementação (TDD). Os testes de causalidade usam dados sintéticos: nenhum
resultado real entra aqui.
"""

import hashlib
import json
import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from sinais.backtest.precos import SeriePrecos
from sinais.backtest.walk_forward import Dobra
from sinais.vantagem import selecao_meta as sm

M = 60_000
DIA = 1440 * M
MES = 30 * DIA
T0 = int(pd.Timestamp("2026-01-01", tz="UTC").value // 1_000_000)
DOC = Path(__file__).resolve().parents[4] / "docs" / "pesquisa" / "preregistro-selecao-meta.md"


def mercado(n: int, semente: int = 5) -> pd.DataFrame:
    """1m sintético com regimes de tendência, ondas e volume variável."""
    rng = np.random.default_rng(semente)
    regime = np.repeat(rng.choice([-1.0, 0.0, 1.0], size=n // 720 + 1), 720)[:n]
    passo = regime * 0.08 + 0.9 * np.sin(np.arange(n) / 90.0) * 0.1 + rng.normal(0, 0.25, n)
    c = 1000 + np.cumsum(passo)
    o = np.concatenate([[c[0]], c[:-1]])
    h = np.maximum(o, c) + rng.uniform(0.05, 0.3, n)
    lo = np.minimum(o, c) - rng.uniform(0.05, 0.3, n)
    v = rng.uniform(5, 15, n)
    vb = v * rng.uniform(0.3, 0.7, n)
    idx = pd.Index(T0 + np.arange(n, dtype="int64") * M, name="abertura")
    return pd.DataFrame({"o": o, "h": h, "l": lo, "c": c, "v": v, "vb": vb}, index=idx)


def precos_de(df: pd.DataFrame, ruido: float = 0.0, semente: int = 3) -> SeriePrecos:
    seg = np.arange(int(df.index[0]), int(df.index[-1]) + M, 1000, dtype="int64")
    minuto = np.clip((seg - int(df.index[0])) // M, 0, len(df) - 1).astype(int)
    c = df["c"].to_numpy()[minuto].copy()
    if ruido:
        c += np.random.default_rng(semente).normal(0, ruido, len(c))
    return SeriePrecos(seg, c, c, 1000)


@pytest.fixture(scope="module")
def df() -> pd.DataFrame:
    return mercado(12 * 1440)


# ------------------------------------------------------------------ pontuação causal
@pytest.mark.parametrize("tf", ["5m", "15m"])
def test_pontuacao_tem_componentes_e_decisao_no_fechamento(df: pd.DataFrame, tf: str) -> None:
    p = sm.pontuacao(df, tf)
    assert set(sm.COLUNAS_PONTUACAO) <= set(p.columns)
    dur = {"5m": 5, "15m": 15}[tf] * M
    assert (p.index.to_numpy() % dur == 0).all()
    s = p["S"].dropna()
    assert len(s) > 100
    assert s.abs().max() <= 1.0 + 1e-9
    assert p["g"].dropna().between(0.5, 1.0).all()


@pytest.mark.parametrize("tf", ["5m", "15m"])
def test_pontuacao_nao_olha_o_futuro_prefixo(df: pd.DataFrame, tf: str) -> None:
    p = sm.pontuacao(df, tf)
    corte = int(p.index[int(len(p) * 0.7)])
    prefixo = df[df.index + M <= corte]
    q = sm.pontuacao(prefixo, tf)
    esperado = p[p.index <= corte]
    pd.testing.assert_frame_equal(q, esperado, check_dtype=False)


@pytest.mark.parametrize("tf", ["5m", "15m"])
def test_pontuacao_nao_muda_se_o_futuro_for_alterado(df: pd.DataFrame, tf: str) -> None:
    p = sm.pontuacao(df, tf)
    corte = int(p.index[int(len(p) * 0.5)])
    alterado = df.copy()
    depois = alterado.index >= corte
    alterado.loc[depois, ["o", "h", "l", "c"]] += 700.0
    alterado.loc[depois, "v"] *= 9.0
    q = sm.pontuacao(alterado, tf)
    pd.testing.assert_frame_equal(q[q.index <= corte], p[p.index <= corte], check_dtype=False)


def test_candidatos_de_situacoes_sao_causais(df: pd.DataFrame) -> None:
    c = sm.candidatos_situacoes(df)
    if c.empty:
        pytest.skip("sem situações no sintético")
    corte = int(c["decisao"].iloc[len(c) * 2 // 3])
    parcial = sm.candidatos_situacoes(df[df.index + M <= corte])
    esperado = c[c["decisao"] <= corte].reset_index(drop=True)
    pd.testing.assert_frame_equal(
        parcial[parcial["decisao"] <= corte].reset_index(drop=True), esperado, check_dtype=False
    )


# ------------------------------------------------------------------ H-SEL: limiar só do treino
def test_limiar_usa_so_a_janela_de_treino() -> None:
    d = Dobra((0, 100 * DIA), (100 * DIA, 130 * DIA), (130 * DIA, 160 * DIA))
    rng = np.random.default_rng(0)
    dec = np.arange(0, 160 * DIA, 15 * M, dtype="int64")
    esc = rng.uniform(0, 1, len(dec))
    cand = pd.DataFrame({"decisao": dec, "escore": esc})
    a = sm.limiar_treino(cand, d, 10)
    esc2 = esc.copy()
    esc2[dec >= d.teste[0] - sm.EMBARGO_MS] = 99.0  # o teste não pode influenciar
    b = sm.limiar_treino(pd.DataFrame({"decisao": dec, "escore": esc2}), d, 10)
    assert a == b
    treino = esc[dec < d.teste[0] - sm.EMBARGO_MS]
    assert a == pytest.approx(float(np.quantile(treino, 0.90)))


def test_selecao_extrema_escolhe_a_fracao_q_do_treino() -> None:
    d = Dobra((0, 100 * DIA), (100 * DIA, 130 * DIA), (130 * DIA, 160 * DIA))
    dec = np.arange(0, 160 * DIA, 15 * M, dtype="int64")
    esc = np.random.default_rng(1).uniform(0, 1, len(dec))
    cand = pd.DataFrame({"decisao": dec, "escore": esc})
    for q in sm.QUANTIS:
        lim = sm.limiar_treino(cand, d, q)
        tr = esc[dec < d.teste[0] - sm.EMBARGO_MS]
        assert (tr >= lim).mean() == pytest.approx(q / 100, abs=0.005)


# ------------------------------------------------------------------ walk-forward e purga
def test_dobras_da_etapa_comecam_no_primeiro_mes_de_teste() -> None:
    ds = sm.dobras_etapa("exploratoria")
    ini = int(pd.Timestamp("2025-06-01", tz="UTC").value // 1_000_000)
    assert ds[0].teste[0] == ini
    assert ds[0].treino[0] == int(pd.Timestamp("2024-11-01", tz="UTC").value // 1_000_000)
    fim = int(pd.Timestamp("2026-05-01", tz="UTC").value // 1_000_000)
    assert ds[-1].teste[1] == fim
    for a, b in zip(ds[:-1], ds[1:], strict=True):
        assert a.teste[1] == b.teste[0]  # sem sobreposição entre testes


def test_purga_exclui_rotulos_que_tocam_a_calibracao_ou_o_teste() -> None:
    d = Dobra((0, 100 * DIA), (100 * DIA, 130 * DIA), (130 * DIA, 160 * DIA))
    dec = np.array([10 * DIA, 99 * DIA, 99 * DIA + 23 * 60 * M, 105 * DIA, 129 * DIA + 23 * 60 * M])
    venc = dec + 15 * M
    meta = pd.DataFrame({"decisao": dec, "vencimento_t": venc})
    tr, ca = sm.mascaras_treino_calibracao(meta, d)
    assert tr.tolist() == [True, True, False, False, False]
    assert ca.tolist() == [False, False, False, True, False]
    assert (venc[tr] <= d.calibracao[0] - sm.EMBARGO_MS).all()
    assert (venc[ca] <= d.teste[0] - sm.EMBARGO_MS).all()


# ------------------------------------------------------------------ simulação e rodadas
PEQ = dict(treino_meses=1, calib_meses=1)


@pytest.fixture(scope="module")
def mundo() -> tuple[pd.DataFrame, SeriePrecos, list[Dobra]]:
    d = mercado(125 * 1440, semente=21)
    ds = sm.dobras_para(int(d.index[0]), int(d.index[-1]) + M, **PEQ)
    return d, precos_de(d, ruido=0.3), ds


def test_rodar_sel_gera_operacoes_nos_meses_de_teste(
    mundo: tuple[pd.DataFrame, SeriePrecos, list[Dobra]],
) -> None:
    d, pr, ds = mundo
    ops = sm.rodar_sel(d, pr, ds, "BTCUSDT")
    assert len(ops) > 0
    assert set(sm.COLUNAS_SAIDA) <= set(ops.columns)
    assert set(ops["hip"]) == {"SEL", "BASE"}
    teste0, teste1 = ds[0].teste[0], ds[-1].teste[1]
    assert ops["decisao"].between(teste0, teste1 - 1).all()
    # q menor → menos operações (mesma expiração)
    n = ops[(ops["hip"] == "SEL") & (ops["exp"] == "5m")].groupby("config").size()
    assert n["SEL|q2|5m"] <= n["SEL|q5|5m"] <= n["SEL|q10|5m"]


def test_rodar_sel_prefixo_nao_depende_do_futuro(
    mundo: tuple[pd.DataFrame, SeriePrecos, list[Dobra]],
) -> None:
    d, pr, ds = mundo
    completo = sm.rodar_sel(d, pr, ds, "BTCUSDT")
    corte = ds[0].teste[1]  # fim do primeiro mês de teste
    d2 = d[d.index + M <= corte + 2 * 3600_000]
    pr2 = precos_de(d2, ruido=0.3)
    # o ruído do 1 s é por posição; reconstruir idêntico no prefixo
    seg = np.arange(int(d.index[0]), int(d.index[-1]) + M, 1000, dtype="int64")
    k = int(np.searchsorted(seg, int(d2.index[-1]) + M))
    pr2 = SeriePrecos(pr._t[:k], pr._o[:k], pr._c[:k], 1000)
    parcial = sm.rodar_sel(d2, pr2, ds[:1], "BTCUSDT")
    cols = ["config", "decisao", "direcao", "resultado"]
    a = completo[completo["decisao"] < corte - 3600_000][cols]
    b = parcial[parcial["decisao"] < corte - 3600_000][cols]
    pd.testing.assert_frame_equal(
        a.sort_values(cols).reset_index(drop=True), b.sort_values(cols).reset_index(drop=True)
    )


def test_rodar_meta_probabilidade_nao_depende_do_preco_do_teste(
    mundo: tuple[pd.DataFrame, SeriePrecos, list[Dobra]],
) -> None:
    """Sem vazamento: alterar os preços (logo os rótulos) do mês de teste não muda a previsão."""
    d, pr, ds = mundo
    ops1, prev1 = sm.rodar_meta(d, pr, ds[:1], "BTCUSDT")
    t0, t1 = ds[0].teste
    pr2 = SeriePrecos(pr._t.copy(), pr._o.copy(), pr._c.copy(), 1000)
    rng = np.random.default_rng(9)
    no_teste = (pr2._t >= t0) & (pr2._t < t1 + 3600_000)
    pr2._c[no_teste] += rng.normal(0, 5.0, int(no_teste.sum()))
    ops2, prev2 = sm.rodar_meta(d, pr2, ds[:1], "BTCUSDT")
    assert len(prev1) > 0
    k = ["config", "decisao", "direcao"]
    m = prev1.merge(prev2, on=k, suffixes=("_1", "_2"))
    assert len(m) == len(prev1) == len(prev2)
    np.testing.assert_allclose(m["p_1"], m["p_2"], rtol=0, atol=0)
    assert {"decisao", "direcao", "config", "p", "y"} <= set(prev1.columns)
    assert ops1["decisao"].between(t0, t1 - 1).all() if len(ops1) else True


def test_rodar_meta_sem_sinal_nao_negocia() -> None:
    """Rótulos independentes das features → nenhum limiar com valor esperado positivo."""
    modelo = sm.escolher_limiar(np.full(100, 0.5), np.array([1, 0] * 50))
    assert modelo is None


def test_escolher_limiar_usa_a_grade_e_exige_minimo() -> None:
    p = np.concatenate([np.full(60, 0.6), np.full(60, 0.4)])
    y = np.concatenate([np.ones(60), np.zeros(60)])
    assert sm.escolher_limiar(p, y) in sm.GRADE_LIMIAR
    assert sm.escolher_limiar(p[:20], y[:20]) is None  # poucas operações na calibração


# ------------------------------------------------------------------ robustez: quase-empates
def test_limiares_de_quase_empate_por_ativo() -> None:
    assert sm.LIMIAR_QUASE_EMPATE == {"BTCUSDT": 5.0, "ETHUSDT": 0.5}


def _ops(
    n: int, wins: int, ativo: str = "BTCUSDT", dif_win: float = 100.0, mes: str = "2026-01"
) -> pd.DataFrame:
    """Operações espalhadas em dias; as vitórias têm |fechamento − entrada| = dif_win."""
    ts = int(pd.Timestamp(f"{mes}-01", tz="UTC").value // 1_000_000)
    res = np.array(["WIN"] * wins + ["LOSS"] * (n - wins))
    np.random.default_rng(n).shuffle(res)
    dec = ts + np.arange(n) * (60 * 24 * M * 60 // n // 60)
    ent = np.full(n, 1000.0)
    ven = np.where(res == "WIN", 1000.0 + dif_win, 1000.0 - 100.0)
    return pd.DataFrame(
        {
            "ativo": ativo,
            "config": "SEL|q2|15m",
            "hip": "SEL",
            "exp": "15m",
            "decisao": dec,
            "direcao": 1,
            "resultado": res,
            "preco_entrada": ent,
            "preco_vencimento": ven,
        }
    )


def test_quase_empate_marca_e_pessimista_conta_como_derrota() -> None:
    o = _ops(10, 8, dif_win=3.0)  # vitórias com 3 dólares de diferença: dentro de 5
    q = sm.marcar_quase_empate(o)
    assert q["quase_empate"].sum() == 8
    assert (q.loc[q["resultado"] == "WIN", "quase_empate"]).all()
    pess = sm.resultado_pessimista(q)
    assert (pess == "LOSS").all()
    o2 = _ops(10, 8, dif_win=30.0)
    assert (sm.resultado_pessimista(sm.marcar_quase_empate(o2)) == o2["resultado"]).all()


def test_quase_empate_usa_limiar_do_ativo() -> None:
    btc = sm.marcar_quase_empate(_ops(10, 8, "BTCUSDT", dif_win=3.0))
    eth = sm.marcar_quase_empate(_ops(10, 8, "ETHUSDT", dif_win=3.0))
    assert btc["quase_empate"].sum() == 8  # 3 ≤ 5
    assert eth["quase_empate"].sum() == 0  # 3 > 0,5


def test_empate_exato_vira_derrota_no_pessimista() -> None:
    o = _ops(4, 2)
    o.loc[o.index[0], ["resultado", "preco_vencimento"]] = ["TIE", 1000.0]
    pess = sm.resultado_pessimista(sm.marcar_quase_empate(o))
    assert pess.iloc[0] == "LOSS"


# ------------------------------------------------------------------ inferência
def test_bootstrap_por_blocos_cluster_alarga_o_intervalo() -> None:
    rng = np.random.default_rng(0)
    dias = 120
    # i.i.d. por dia vs. dias inteiros ganhando ou perdendo (regime) com a mesma taxa média
    n = np.full(dias, 6.0)
    w_iid = rng.binomial(6, 0.6, dias).astype(float)
    w_cl = np.where(rng.uniform(size=dias) < 0.6, 6.0, 0.0)
    a = sm.bootstrap_blocos(w_iid, n, np.random.default_rng(1))
    b = sm.bootstrap_blocos(w_cl, n, np.random.default_rng(1))
    assert (b["ic_sup"] - b["ic_inf"]) > (a["ic_sup"] - a["ic_inf"])
    assert a["ic_inf"] < a["taxa"] < a["ic_sup"]


def test_bootstrap_deterministico_e_pvalor_de_h0() -> None:
    n = np.full(60, 5.0)
    w = np.full(60, 5.0)
    r1 = sm.bootstrap_blocos(w, n, np.random.default_rng(2))
    r2 = sm.bootstrap_blocos(w, n, np.random.default_rng(2))
    assert r1 == r2
    assert r1["taxa"] == 1.0 and r1["pvalor"] < 0.01
    w0 = np.full(60, 2.5)
    assert sm.bootstrap_blocos(w0, n, np.random.default_rng(2))["pvalor"] > 0.5


def test_familia_tem_20_testes_em_ordem_fixa() -> None:
    f = sm.familia()
    assert len(f) == 20 == len(set(f))
    assert f[0] == ("BTCUSDT", "SEL|q2|5m")
    assert {c.split("|")[0] for _, c in f} == {"SEL", "META"}


def _ops_familia(taxa: float, n_dia: int, dias: int, dif_win: float = 100.0) -> pd.DataFrame:
    """Todas as configurações da família com o mesmo desempenho (aleatório entre operações)."""
    partes = []
    ts0 = int(pd.Timestamp("2026-01-01", tz="UTC").value // 1_000_000)
    for k, (ativo, config) in enumerate(sm.familia()):
        rng = np.random.default_rng(k)
        n = n_dia * dias
        res = np.where(rng.uniform(size=n) < taxa, "WIN", "LOSS")
        dia = np.repeat(np.arange(dias), n_dia)
        partes.append(
            pd.DataFrame(
                {
                    "ativo": ativo,
                    "config": config,
                    "hip": config.split("|")[0],
                    "exp": config.split("|")[-1],
                    "decisao": ts0 + dia * DIA + np.tile(np.arange(n_dia), dias) * 20 * M,
                    "direcao": 1,
                    "resultado": res,
                    "preco_entrada": 1000.0,
                    "preco_vencimento": np.where(res == "WIN", 1000.0 + dif_win, 900.0),
                }
            )
        )
    return pd.concat(partes, ignore_index=True)


def test_aprovacao_exige_n_dias_ic_e_bh() -> None:
    ops = _ops_familia(0.75, 4, 120)
    av = sm.avaliar_familia(ops, dias_periodo=120)
    assert len(av) == 20
    assert av["aprovado"].all()
    assert (av["n"] >= sm.N_MINIMO).all() and (av["dias"] >= sm.DIAS_MINIMOS).all()
    # poucos dias → reprova mesmo com taxa altíssima
    poucos = sm.avaliar_familia(_ops_familia(0.9, 100, 20), dias_periodo=20)
    assert not poucos["aprovado"].any()
    # taxa no equilíbrio → ninguém aprovado
    assert not sm.avaliar_familia(_ops_familia(0.50, 4, 120), dias_periodo=120)["aprovado"].any()


def test_regra_pessimista_reprova_o_que_so_passa_com_quase_empates() -> None:
    # 75% de acerto, mas toda vitória termina a US$ 3 da entrada: dentro do limiar do BTC
    ops = _ops_familia(0.75, 4, 120, dif_win=3.0)
    eth = ops["ativo"] == "ETHUSDT"  # no ETH as vitórias terminam longe da entrada (US$ 100)
    ops.loc[eth, "preco_vencimento"] = np.where(ops.loc[eth, "resultado"] == "WIN", 1100.0, 900.0)
    av = sm.avaliar_familia(ops, dias_periodo=120)
    btc, eth = av[av["ativo"] == "BTCUSDT"], av[av["ativo"] == "ETHUSDT"]
    assert (btc["taxa"] > 0.65).all()  # sem a regra pessimista passaria
    assert (btc["frac_quase_empate"] > 0.65).all()  # ≈ a fração de vitórias
    assert (btc["taxa_pess"] < 0.01).all()
    assert not btc["aprovado"].any()
    assert eth["aprovado"].all()


def test_trades_por_semana_e_reportada() -> None:
    av = sm.avaliar_familia(_ops_familia(0.6, 4, 70), dias_periodo=70)
    assert av["por_semana"].to_numpy() == pytest.approx(4 * 70 / (70 / 7))


def test_relatorio_e_honesto_sem_vantagem() -> None:
    av = sm.avaliar_familia(_ops_familia(0.50, 4, 120), dias_periodo=120)
    md = sm.relatorio_md(av, "exploratoria")
    assert "nenhuma hipótese aprovada" in md.lower()
    assert "por semana" in md.lower()
    assert sm.HASH_PARAMETROS in md


def test_relatorio_recusa_rodada_vazia() -> None:
    vazia = sm.avaliar_familia(pd.DataFrame(columns=_ops(2, 1).columns), dias_periodo=100)
    assert "inválida" in sm.relatorio_md(vazia, "exploratoria")


# ------------------------------------------------------------------ pré-registro congelado
def test_parametros_congelados_batem_com_o_hash() -> None:
    texto = json.dumps(sm.parametros_congelados(), sort_keys=True)
    assert sm.HASH_PARAMETROS == hashlib.sha256(texto.encode()).hexdigest()
    assert sm.hash_atual() == sm.HASH_PARAMETROS


def test_pesos_do_escore_somam_um_e_q_estao_fixos() -> None:
    assert sum(sm.PESOS.values()) == pytest.approx(1.0)
    assert sm.QUANTIS == (2, 5, 10)
    assert sm.P_EQ == pytest.approx(0.537634, abs=1e-6)


def test_documento_traz_hash_dos_parametros_das_fontes_e_commit() -> None:
    texto = DOC.read_text(encoding="utf-8")
    assert f"HASH_PARAMETROS: `{sm.HASH_PARAMETROS}`" in texto
    assert f"SHA256_FONTES: `{sm.hash_fontes()}`" in texto
    assert re.search(r"COMMIT_CODIGO: `[0-9a-f]{40}`", texto)
    sm.verificar_codigo_congelado(DOC)  # não levanta


def test_fontes_mudadas_sao_recusadas(tmp_path: Path) -> None:
    falso = tmp_path / "doc.md"
    falso.write_text("SHA256_FONTES: `" + "0" * 64 + "`\n", encoding="utf-8")
    with pytest.raises(PermissionError, match="SHA256_FONTES"):
        sm.verificar_codigo_congelado(falso)
    with pytest.raises(PermissionError):
        sm.verificar_codigo_congelado(tmp_path / "ausente.md")


def test_hash_das_fontes_muda_com_o_conteudo(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("x = 1\n")
    h1 = sm.hash_fontes(tmp_path, ("a.py",))
    (tmp_path / "a.py").write_text("x = 2\n")
    assert sm.hash_fontes(tmp_path, ("a.py",)) != h1


def test_confirmatoria_bloqueada_ate_existirem_meses_novos() -> None:
    assert sm.DATA_MIN_CONFIRMATORIA == date(2027, 7, 15)
    with pytest.raises(PermissionError, match="2027-07-15"):
        sm.etapa_permitida("confirmatoria", date(2027, 7, 14))
    with pytest.raises(PermissionError):
        sm.etapa_permitida("confirmatoria", date(2026, 12, 10))
    sm.etapa_permitida("exploratoria", date(2026, 12, 10))
    sm.etapa_permitida("validacao", date(2026, 12, 10))
    with pytest.raises(ValueError):
        sm.etapa_permitida("outra", date(2030, 1, 1))


def test_etapas_nao_se_sobrepoem() -> None:
    e = sm.ETAPAS
    assert e["exploratoria"][1] < e["validacao"][0] < e["validacao"][1] < e["confirmatoria"][0]


# ------------------------------------------------------------------ ponta a ponta
def test_ponta_a_ponta_sintetico(mundo: tuple[pd.DataFrame, SeriePrecos, list[Dobra]]) -> None:
    d, pr, ds = mundo
    ops_s = sm.rodar_sel(d, pr, ds, "BTCUSDT")
    ops_m, prev = sm.rodar_meta(d, pr, ds, "BTCUSDT")
    ops = pd.concat([ops_s, ops_m], ignore_index=True)
    av = sm.avaliar_familia(
        ops[ops["hip"] != "BASE"],
        dias_periodo=(ds[-1].teste[1] - ds[0].teste[0]) // DIA,
    )
    assert len(av) == 20  # família de tamanho fixo mesmo com testes vazios
    md = sm.relatorio_md(av, "exploratoria", sm.calibracao_md(prev))
    assert "exploratoria" in md
    assert not av.loc[av["n"] == 0, "aprovado"].any()
