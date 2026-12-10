"""Harness B (lead-lag, fluxo, sessões): causalidade, alinhamento de tempo de evento, walk-forward,
robustez do corretor e congelamento do pré-registro. Tudo com dados sintéticos."""

from __future__ import annotations

import re
import subprocess
from datetime import date

import numpy as np
import pandas as pd
import pytest

from sinais.dados import aggtrades as at
from sinais.vantagem import leadlag_fluxo as ll

T0 = ll.inicio_mes_ms(2026, 2)
DIA_S = 86_400


def grade_de(
    ret: np.ndarray, fluxo: np.ndarray | None = None, preco0: float = 100_000.0
) -> ll.Grade:
    """Grade sintética de 1 s a partir de retornos por segundo."""
    n = len(ret)
    c = preco0 * np.exp(np.cumsum(ret))
    fl = np.zeros(n) if fluxo is None else fluxo
    return ll.Grade(
        T0, c, fl, np.abs(fl) + 1.0, c.reshape(-1, 60).max(axis=1), c.reshape(-1, 60).min(axis=1)
    )


def passeio(n: int, sem: int = 0, vol: float = 1e-4) -> np.ndarray:
    return np.random.default_rng(sem).normal(0, vol, n)


# ------------------------------------------------------------------ causalidade
def test_z_janela_nao_enxerga_o_futuro() -> None:
    x = passeio(20_000, 1)
    kd = np.arange(4000, 12_000, 60)
    z = ll.z_janela(x, kd, 60)
    x2 = x.copy()
    x2[12_000:] = 99.0  # nada depois do último kd pode mudar o sinal
    assert np.array_equal(z, ll.z_janela(x2, kd, 60), equal_nan=True)
    x3 = x.copy()
    x3[kd[10]] += 5.0  # a barra kd[10] ainda não terminou em kd[10]: não conta nele
    z3 = ll.z_janela(x3, kd, 60)
    assert z3[10] == z[10] and z3[11] != z[11]


def _sinais(g_l: ll.Grade, g_a: ll.Grade, kd: np.ndarray) -> dict[str, np.ndarray]:
    rl, ra = ll.retorno_1s(g_l), ll.retorno_1s(g_a)
    out = {f"ll{m}": ll.sinal_lider(rl, ra, kd, 30, m) for m in ll.MODOS}
    for f in ll.FEATURES_FLUXO:
        out[f] = ll.sinal_fluxo(f, rl, g_l, kd)
    return out


def test_sinais_de_um_prefixo_sao_iguais_aos_da_serie_completa() -> None:
    n = 3 * 3600 * 2
    gl = grade_de(passeio(n, 2), np.random.default_rng(3).normal(0, 1, n))
    ga = grade_de(passeio(n, 4))
    kd = np.arange(4000, 18_000, 60)
    cheio = _sinais(gl, ga, kd)
    corte = 19_980  # prefixo: descarta tudo depois de 19 980 s
    gl2, ga2 = grade_de(passeio(n, 2)[:corte], gl.fluxo[:corte]), grade_de(passeio(n, 4)[:corte])
    parcial = _sinais(gl2, ga2, kd)
    for nome, v in cheio.items():
        assert np.array_equal(v, parcial[nome]), nome


def test_regime_e_sessao_causais() -> None:
    n = 3 * DIA_S
    r = passeio(n, 5)
    g = grade_de(r)
    d = T0 + np.arange(2 * DIA_S, n - 600, 3600) * 1000
    base = ll.regime_vol(g, d)
    r2 = r.copy()
    r2[2 * DIA_S + 5000 :] *= 50  # volatilidade futura explode
    g2 = grade_de(r2)
    novo = ll.regime_vol(g2, d)
    antes = d < T0 + (2 * DIA_S + 5000) * 1000 - 120_000
    assert (base[antes] == novo[antes]).all()
    assert (novo[~antes][-3:] == "vol_alta").all()


def test_regime_sem_historico_e_nd() -> None:
    g = grade_de(passeio(DIA_S // 2, 6))
    d = T0 + np.arange(3600, DIA_S // 2 - 600, 600) * 1000
    assert (ll.regime_vol(g, d) == "nd").all()


# ------------------------------------------------------------------ alinhamento spot x futuros
def _barras_de_negocios(t_ms: np.ndarray, p: np.ndarray, micro: bool) -> pd.DataFrame:
    t = np.asarray(t_ms, dtype="int64")
    tr = pd.DataFrame(
        {
            "t": at.normalizar_ms(t * 1000 + 123 if micro else t),
            "preco": p,
            "qtd": 1.0,
            "vendedor_maker": False,
        }
    )
    return at.barras_1s(tr)


def test_alinhamento_de_tempo_de_evento_spot_micro_e_futuros_ms() -> None:
    n = 600
    rng = np.random.default_rng(7)
    p = 100 + np.cumsum(rng.normal(0, 0.1, n))
    t = T0 + np.arange(n) * 1000 + 250
    fut = ll.montar_grade(_barras_de_negocios(t, p, micro=False), T0, T0 + n * 1000, 100.0)
    spot = ll.montar_grade(_barras_de_negocios(t, p, micro=True), T0, T0 + n * 1000, 100.0)
    assert np.array_equal(fut.c, spot.c)
    # spot atrasado 2 s no tempo de evento: o pico da correlação cruzada cai em lag = +2
    spot2 = ll.montar_grade(_barras_de_negocios(t + 2000, p, micro=True), T0, T0 + n * 1000, 100.0)
    cc = ll.correlacao_cruzada(ll.retorno_1s(fut), ll.retorno_1s(spot2), range(-4, 5))
    assert max(cc, key=lambda k: cc[k]) == 2
    cc0 = ll.correlacao_cruzada(ll.retorno_1s(fut), ll.retorno_1s(spot), range(-4, 5))
    assert max(cc0, key=lambda k: cc0[k]) == 0


def test_grades_desalinhadas_sao_recusadas() -> None:
    g = grade_de(passeio(3600 * 3, 8))
    outra = grade_de(passeio(3600 * 2, 8))
    with pytest.raises(ValueError, match="não alinhadas"):
        ll.executar_estudo(dict.fromkeys(ll.FONTES, g) | {"ETHfut": outra}, [(2026, 2)])


def test_grade_nao_contigua_e_minutos_inteiros() -> None:
    a, b = grade_de(passeio(120, 1)), grade_de(passeio(120, 1))
    with pytest.raises(ValueError, match="contíguas"):
        ll.concatenar_grades([a, b])
    with pytest.raises(ValueError, match="minutos inteiros"):
        ll.montar_grade(
            at.barras_1s(pd.DataFrame(columns=["t", "preco", "qtd", "vendedor_maker"])), 0, 90_000
        )


# ------------------------------------------------------------------ o sinal funciona onde deve
def test_lider_defasado_30s_e_detectado_e_ruido_nao() -> None:
    n = 48 * 3600
    rl = passeio(n, 10, 2e-4)
    ra = np.concatenate([np.zeros(30), rl[:-30]]) + passeio(n, 11, 1e-5)
    ga = grade_de(ra)
    d = np.arange(4000, n - 1200, 60, dtype="int64") * 1000 + T0
    kd = (d - T0) // 1000
    des = ll.desfechos(ga, d, 1)
    s = ll.sinal_lider(rl, ra, kd, 30, "lider")
    ops = ll.operacoes(d, s, des, "BTCUSDT")
    dec = ops[ops["resultado"].isin(["WIN", "LOSS"])]
    assert len(dec) > 20 and (dec["resultado"] == "WIN").mean() > 0.6
    # mesmo sinal contra um alvo independente: ~50%
    gr = grade_de(passeio(n, 12, 2e-4))
    ops2 = ll.operacoes(d, s, ll.desfechos(gr, d, 5), "BTCUSDT")
    dec2 = ops2[ops2["resultado"].isin(["WIN", "LOSS"])]
    assert abs((dec2["resultado"] == "WIN").mean() - 0.5) < 0.12


def test_sinais_de_fluxo_tem_direcao_esperada() -> None:
    n = 4 * 3600
    r = np.zeros(n)
    fl = np.random.default_rng(13).normal(0, 1, n)
    fl[10_000:10_300] += 8.0  # rajada de compra agressora
    g = grade_de(r + passeio(n, 14, 1e-5), fl)
    kd = np.array([10_300, 13_000])
    rr = ll.retorno_1s(g)
    assert ll.sinal_fluxo("imbalance", rr, g, kd).tolist() == [1, 0]
    # cascata: queda de 4+ desvios com volume enorme -> aposta contrária (compra)
    r2 = passeio(n, 15, 1e-4)
    r2[12_000:12_060] -= 6e-4
    fl2 = np.random.default_rng(16).normal(0, 1, n)
    g2 = grade_de(r2, fl2)
    g2.vol[12_000:12_060] = 200.0
    assert ll.sinal_fluxo("liq_proxy", ll.retorno_1s(g2), g2, np.array([12_060])).tolist() == [1]


# ------------------------------------------------------------------ walk-forward, purga e embargo
def test_dobras_purga_e_embargo() -> None:
    meses = [(2025, 11), (2025, 12), (2026, 1), (2026, 2), (2026, 3), (2026, 4)]
    fs = ll.dobras(meses)
    assert len(fs) == len(meses) - ll.MESES_TREINO_MIN
    for f in fs:
        assert f.treino_ate == f.teste[0] - ll.PURGA_MS
        assert f.teste_de == f.teste[0] + ll.EMBARGO_MS
        # nenhum rótulo de treino (decisão + entrada + maior vencimento) cruza o início do teste
        horizonte = ll.ENTRADA_S * 1000 + max(ll.HORIZONTES_MIN) * 60_000
        assert f.treino_ate + horizonte <= f.teste[0]
    assert fs[-1].teste[1] == ll.inicio_mes_ms(2026, 5)
    assert fs[0].teste[0] == ll.inicio_mes_ms(2026, 1)  # 2 meses só de treino
    assert fs[0].teste[1] == fs[1].teste[0]  # sem buracos entre testes


def test_escolha_de_n_so_depende_do_treino() -> None:
    rng = np.random.default_rng(20)
    m = 6000
    d = np.arange(m, dtype="int64") * 60_000
    delta = rng.normal(0, 1, m)
    des = ll.Desfechos(delta, np.abs(delta), d, d + 1)
    s5 = np.where(delta > 0, 1, -1).astype("int8")  # N=5 é "perfeito" no treino
    s15 = rng.choice([-1, 1], m).astype("int8")
    ate = int(d[3000])
    esc = ll.escolher_n(d, {5: s5, 15: s15}, des, ate)
    assert esc == 5
    # inverter tudo depois de ``ate`` não muda a escolha
    des2 = ll.Desfechos(np.where(d >= ate, -delta, delta), np.abs(delta), d, d + 1)
    assert ll.escolher_n(d, {5: s5, 15: s15}, des2, ate) == 5
    # poucas operações no treino: sem escolha
    assert ll.escolher_n(d, {5: np.zeros(m, dtype="int8")}, des, ate) is None


def test_uma_operacao_por_vencimento() -> None:
    d = np.arange(0, 20, dtype="int64") * 60_000 + T0
    delta = np.ones(20)
    des = ll.Desfechos(delta, delta, d + 5000, d + 5000 + 300_000)  # 5 min
    ops = ll.operacoes(d, np.ones(20, dtype="int8"), des, "BTCUSDT")
    assert np.all(np.diff(ops["decisao"].to_numpy()) >= 300_000)
    assert len(ops) == 4


# ------------------------------------------------------------------ sessões
@pytest.mark.parametrize(
    ("iso", "esperada"),
    [
        ("2026-01-10 03:00", "fim_de_semana"),  # sábado
        ("2026-01-14 03:00", "asia"),
        ("2026-01-14 09:00", "londres"),
        ("2026-01-14 12:00", "outra"),
        ("2026-01-14 13:30", "ny_abertura"),  # 08:30 EST, borda inclusiva
        ("2026-01-14 15:29", "ny_abertura"),  # 10:29 EST
        ("2026-01-14 15:30", "outra"),
        ("2026-07-15 12:30", "ny_abertura"),  # 08:30 EDT (horário de verão)
        ("2026-07-15 14:29", "ny_abertura"),
        ("2026-07-15 14:30", "outra"),
    ],
)
def test_sessoes_com_horario_de_verao(iso: str, esperada: str) -> None:
    d = np.array([int(pd.Timestamp(iso, tz="UTC").value // 1_000_000)])
    assert ll.sessao_de(d)[0] == esperada


# ------------------------------------------------------------------ robustez do corretor
def test_quase_empate_vira_derrota_no_cenario_pessimista() -> None:
    d = np.arange(3, dtype="int64") * 1_000_000 + T0
    delta = np.array([3.0, 40.0, -2.0])  # BTC: limite US$ 5
    des = ll.Desfechos(delta, np.abs(delta), d + 5000, d + 6000)
    ops = ll.operacoes(d, np.ones(3, dtype="int8"), des, "BTCUSDT")
    assert ops["resultado"].tolist() == ["WIN", "WIN", "LOSS"]
    assert ops["resultado_pess"].tolist() == ["LOSS", "WIN", "LOSS"]
    assert ops["quase_empate"].tolist() == [True, False, True]
    eth = ll.operacoes(d, np.ones(3, dtype="int8"), des, "ETHUSDT")  # limite US$ 0,50
    assert not eth["quase_empate"].any()
    assert ll.LIMIAR_QUASE_EMPATE_USD == {"BTCUSDT": 5.0, "ETHUSDT": 0.5}


def _ops_sinteticas(vit: float, dist: float, n: int = 600) -> pd.DataFrame:
    rng = np.random.default_rng(30)
    dia = np.arange(n) % 60
    res = np.where(rng.random(n) < vit, "WIN", "LOSS")
    quase = np.full(n, dist <= ll.LIMIAR_QUASE_EMPATE_USD[ll.familia()[0][0]])
    return pd.DataFrame(
        {
            "decisao": dia.astype("int64") * ll.DIA_MS + 1000 * np.arange(n),
            "direcao": 1,
            "resultado": res,
            "resultado_pess": np.where(quase, "LOSS", res),
            "dist": dist,
            "quase_empate": quase,
            "ativo": ll.familia()[0][0],
            "grupo": ll.familia()[0][1],
        }
    )


def test_aprovacao_exige_passar_tambem_no_pessimista() -> None:
    forte = ll.avaliar_familia(_ops_sinteticas(0.75, 50.0), 60)
    assert bool(forte.loc[0, "aprovado"]) and forte.loc[0, "quase_empate"] == 0.0
    assert forte["aprovado"].sum() == 1
    # mesma taxa, mas toda operação é quase-empate: o cenário pessimista derruba a aprovação
    fraca = ll.avaliar_familia(_ops_sinteticas(0.75, 0.1), 60)
    assert bool(fraca.loc[0, "criterio_ok"]) and not bool(fraca.loc[0, "criterio_ok_pess"])
    assert not fraca["aprovado"].any()
    assert fraca.loc[0, "quase_empate"] == 1.0 and fraca.loc[0, "taxa_pess"] == 0.0


def test_criterios_de_aprovacao_n_dias_e_ic() -> None:
    assert not ll.avaliar_familia(_ops_sinteticas(0.75, 50.0, 200), 60)["aprovado"].any()  # n < 300
    sem_vantagem = ll.avaliar_familia(_ops_sinteticas(0.5, 50.0), 60)
    assert not sem_vantagem["aprovado"].any()
    poucos_dias = _ops_sinteticas(0.8, 50.0)
    poucos_dias["decisao"] = (poucos_dias["decisao"] // ll.DIA_MS % 10) * ll.DIA_MS
    assert not ll.avaliar_familia(poucos_dias, 10)["aprovado"].any()  # < 30 dias


def test_relatorio_honesto_com_frequencia_e_rodada_vazia() -> None:
    vazio = ll.avaliar_familia(pd.DataFrame(), 100)
    assert len(vazio) == len(ll.familia()) == vazio["pvalor"].eq(1.0).sum()
    txt = ll.relatorio_md(vazio, "exploratoria")
    assert "Rodada inválida" in txt and "Op/dia" in txt and "pessimista" in txt
    ok = ll.relatorio_md(ll.avaliar_familia(_ops_sinteticas(0.5, 50.0), 60), "exploratoria")
    assert "nenhuma hipótese aprovada" in ok


# ------------------------------------------------------------------ estudo completo (fumaça)
def test_estudo_ponta_a_ponta_sintetico(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ll, "MESES_TREINO_MIN", 1)
    meses = [(2026, 2), (2026, 3)]
    n = (28 + 31) * DIA_S
    rng = np.random.default_rng(40)
    base = rng.normal(0, 1e-4, n)
    gr = {
        f: grade_de(
            base + rng.normal(0, 5e-5, n), rng.normal(0, 1, n), 100_000.0 if "BTC" in f else 3000.0
        )
        for f in ll.FONTES
    }
    ops, info = ll.executar_estudo(gr, meses)
    assert set(ops["grupo"]) <= {g for _, g in ll.familia()}
    assert (ops["decisao"] >= ll.inicio_mes_ms(2026, 3)).all()  # só meses de teste (+ embargo)
    assert (ops["decisao"] >= ll.inicio_mes_ms(2026, 3) + ll.EMBARGO_MS).all()
    assert info["dias_teste"] >= 30
    av = ll.avaliar_familia(ops, int(info["dias_teste"]))
    assert len(av) == len(ll.familia()) and (av["n"] > 0).any()
    assert not av["aprovado"].any()  # ruído não passa


# ------------------------------------------------------------------ congelamento do pré-registro
def test_familia_tem_tamanho_e_ids_unicos() -> None:
    f = ll.familia()
    assert len(f) == len(set(f)) == 24 + 24 + 28
    assert sum(g.startswith("LL|") for _, g in f) == 24
    assert sum(g.startswith("FLUXO|") for _, g in f) == 24
    assert sum(g.startswith("SESSAO|") for _, g in f) == 28


def test_hash_dos_parametros_congelado() -> None:
    assert ll.hash_atual() == ll.HASH_PARAMETROS


def _doc() -> str:
    return ll.DOC_PREREGISTRO.read_text(encoding="utf-8")


def test_documento_traz_o_hash_dos_parametros_e_o_das_fontes() -> None:
    txt = _doc()
    assert ll.HASH_PARAMETROS in txt
    m = re.search(r"SHA256_FONTES: `([0-9a-f]{64})`", txt)
    assert m is not None and m.group(1) == ll.hash_fontes()
    ll.verificar_codigo_congelado()


def test_documento_traz_o_commit_do_codigo_e_ele_existe() -> None:
    m = re.search(r"COMMIT_CODIGO: `([0-9a-f]{40})`", _doc())
    assert m is not None
    r = subprocess.run(  # noqa: S603
        ["git", "cat-file", "-e", f"{m.group(1)}^{{commit}}"],  # noqa: S607
        capture_output=True,
        cwd=ll.DOC_PREREGISTRO.parent,
        check=False,
    )
    if r.returncode != 0 and b"not a git repository" in r.stderr:
        pytest.skip("sem repositório git")
    if r.returncode != 0:
        pytest.skip("commit fora do clone raso")


def test_documento_registra_a_regra_pessimista_e_a_escolha_do_eth() -> None:
    txt = _doc()
    assert "quase-empate" in txt and "US$ 0,50" in txt and "US$ 5" in txt
    assert "passar também" in txt


def test_codigo_alterado_e_recusado(tmp_path: object) -> None:
    from pathlib import Path

    raiz = Path(str(tmp_path))
    for nome in ll.ARQUIVOS_FONTE:
        (raiz / nome).parent.mkdir(parents=True, exist_ok=True)
        (raiz / nome).write_bytes((ll._RAIZ_SINAIS / nome).read_bytes())
    assert ll.hash_fontes(raiz) == ll.hash_fontes()
    (raiz / ll.ARQUIVOS_FONTE[1]).write_bytes(b"# mudou\n")
    assert ll.hash_fontes(raiz) != ll.hash_fontes()
    doc = raiz / "doc.md"
    doc.write_text("sem hash", encoding="utf-8")
    with pytest.raises(PermissionError):
        ll.verificar_codigo_congelado(doc)
    with pytest.raises(PermissionError):
        ll.verificar_codigo_congelado(raiz / "inexistente.md")


def test_confirmatoria_bloqueada_ate_existirem_meses_novos() -> None:
    with pytest.raises(PermissionError, match="2027-07-15"):
        ll.etapa_permitida("confirmatoria", date(2026, 12, 10))
    with pytest.raises(PermissionError):
        ll.etapa_permitida("confirmatoria", date(2027, 7, 14))
    ll.etapa_permitida("exploratoria", date(2026, 12, 10))
    with pytest.raises(ValueError):
        ll.etapa_permitida("outra", date(2026, 12, 10))


def test_etapas_nao_se_sobrepoem_e_estao_em_ordem() -> None:
    ordem = [ll.ETAPAS[k] for k in ("exploratoria", "validacao", "confirmatoria")]
    for (_, fim), (ini, _) in zip(ordem, ordem[1:], strict=False):
        assert fim < ini
    assert ll.meses_da_etapa("exploratoria")[0] == (2025, 11)
    assert len(ll.meses_da_etapa("exploratoria")) == 6


def test_quase_empate_nao_depende_de_quem_e_o_lider() -> None:
    # a regra de robustez usa o ativo-alvo (o que vence), não a fonte do sinal
    assert ("ETHUSDT", ll._id_ll("BTCfut", "ETHspot", "lider", 5)) in ll.familia()
