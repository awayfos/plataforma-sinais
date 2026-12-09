"""Harness do pré-registro de pullback/MTF/consolidação: eventos causais e critérios."""

import hashlib
import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from sinais.backtest.precos import SeriePrecos
from sinais.core.dominio import Expiracao
from sinais.corretoras.regras import EXNOVA
from sinais.vantagem import pullback_mtf as pm

M = 60_000
DIA = 1440 * M
T0 = (1_790_000_000_000 // DIA) * DIA


def mercado(n: int = 40 * 1440, semente: int = 11) -> pd.DataFrame:
    """1m sintético com regimes de tendência e ondas (gera pullbacks, caixas e viés 4h/1D)."""
    rng = np.random.default_rng(semente)
    regime = np.repeat(rng.choice([-1.0, 0.0, 1.0], size=n // 720 + 1), 720)[:n]
    passo = regime * 0.08 + 0.9 * np.sin(np.arange(n) / 90.0) * 0.1 + rng.normal(0, 0.25, n)
    c = 1000 + np.cumsum(passo)
    o = np.concatenate([[c[0]], c[:-1]])
    h = np.maximum(o, c) + rng.uniform(0.05, 0.3, n)
    lo = np.minimum(o, c) - rng.uniform(0.05, 0.3, n)
    idx = pd.Index(T0 + np.arange(n, dtype="int64") * M, name="abertura")
    return pd.DataFrame({"o": o, "h": h, "l": lo, "c": c, "v": 10.0, "vb": 5.0}, index=idx)


@pytest.fixture(scope="module")
def df() -> pd.DataFrame:
    return mercado()


def test_eventos_existem_nas_tres_hipoteses(df: pd.DataFrame) -> None:
    ev = pm.todos_eventos(df)
    assert {"H1", "H2", "H3"} <= set(ev["hipotese"])
    assert set(ev.columns) >= {"decisao", "direcao", "hipotese", "tf", "grupo", "alinhamento"}
    assert set(ev["direcao"]) <= {-1, 1}
    assert ev["decisao"].is_monotonic_increasing


def test_decisao_so_depois_do_fechamento_do_candle(df: pd.DataFrame) -> None:
    ev = pm.todos_eventos(df)
    tf_ms = ev["tf"].map({"5m": 5 * M, "15m": 15 * M})
    assert (ev["decisao"] % tf_ms == 0).all()  # decisão = fechamento de um candle do tempo


def test_eventos_sao_causais_o_prefixo_nao_depende_do_futuro(df: pd.DataFrame) -> None:
    ev = pm.todos_eventos(df)
    corte = int(ev["decisao"].iloc[len(ev) * 2 // 3])
    prefixo = df[df.index + M <= corte]
    parcial = pm.todos_eventos(prefixo)
    esperado = ev[ev["decisao"] <= corte].reset_index(drop=True)
    pd.testing.assert_frame_equal(parcial.reset_index(drop=True), esperado, check_dtype=False)


def test_alterar_o_futuro_nao_muda_eventos_do_passado(df: pd.DataFrame) -> None:
    ev = pm.todos_eventos(df)
    corte = int(ev["decisao"].iloc[len(ev) // 2])
    alterado = df.copy()
    depois = alterado.index >= corte
    alterado.loc[depois, ["o", "h", "l", "c"]] += 500.0
    antes = pm.todos_eventos(alterado)
    antes = antes[antes["decisao"] <= corte].reset_index(drop=True)
    esperado = ev[ev["decisao"] <= corte].reset_index(drop=True)
    pd.testing.assert_frame_equal(antes, esperado, check_dtype=False)


def test_vies_maior_causal_so_muda_em_fechamentos_de_4h_ou_1d(df: pd.DataFrame) -> None:
    t, vies = pm.serie_vies_maior(df)
    assert (np.diff(t) > 0).all()
    assert set(vies) <= {"alta", "baixa", "neutro", "sem_dados"}
    assert (t % (240 * M) == 0).all()
    assert vies[0] == "sem_dados"  # sem 60 candles de 4h não há viés
    assert "sem_dados" not in set(vies[-5:])


def test_simulacao_usa_a_regra_da_exnova_e_um_segundo_de_preco(df: pd.DataFrame) -> None:
    ev = pm.todos_eventos(df)
    seg = np.arange(int(df.index[0]), int(df.index[-1]) + M, 1000, dtype="int64")
    minuto = ((seg - int(df.index[0])) // M).astype(int)
    c = df["c"].to_numpy()[np.clip(minuto, 0, len(df) - 1)]
    precos = SeriePrecos(seg, c, c, 1000)
    ops = pm.simular_grupos(df, ev[ev["grupo"] == ev["grupo"].iloc[0]], precos, Expiracao.M15)
    assert len(ops) > 0 and set(ops["resultado"]) <= {
        "WIN",
        "LOSS",
        "TIE",
        "FORA_DA_JANELA",
        "FORA_DA_TOLERANCIA",
        "SEM_DADO",
        "IGNORADO_ATIVO",
    }
    liquidadas = ops[ops["resultado"].isin(["WIN", "LOSS", "TIE"])]
    assert set(ops["exp"]) == {"15m"}  # o rótulo que avaliar_familia filtra
    assert len(liquidadas) > 0
    assert ((liquidadas["vencimento_t"] - liquidadas["decisao"]) <= 15 * M).all()
    assert EXNOVA.regras[Expiracao.M15].corte_ms == 5 * M


# ------------------------------------------------------------------ critérios de decisão
def _ops(grupo: str, ativo: str, wins: int, losses: int, mes: str = "2026-01") -> pd.DataFrame:
    """Operações i.i.d. entre dias (4 por dia), resultados embaralhados com semente fixa."""
    n = wins + losses
    ts = int(pd.Timestamp(f"{mes}-01", tz="UTC").value // 1_000_000)
    res = np.array(["WIN"] * wins + ["LOSS"] * losses)
    np.random.default_rng(len(grupo) + n).shuffle(res)
    return pd.DataFrame(
        {
            "ativo": ativo,
            "grupo": grupo,
            "exp": "15m",
            "decisao": ts + np.arange(n) * 6 * 60 * M,
            "direcao": 1,
            "resultado": res,
        }
    )


def _ops_em_blocos(
    grupo: str, ativo: str, dias: int, por_dia: int, dias_ganhos: int
) -> pd.DataFrame:
    """Cada dia inteiro ganha ou perde: eventos do mesmo regime, perfeitamente dependentes."""
    ts = int(pd.Timestamp("2026-01-01", tz="UTC").value // 1_000_000)
    dia = np.repeat(np.arange(dias), por_dia)
    ganha = dia < dias_ganhos
    return pd.DataFrame(
        {
            "ativo": ativo,
            "grupo": grupo,
            "exp": "15m",
            "decisao": ts + dia * 1440 * M + np.tile(np.arange(por_dia), dias) * 15 * M,
            "direcao": 1,
            "resultado": np.where(ganha, "WIN", "LOSS"),
        }
    )


def test_ponto_de_equilibrio_e_o_do_payout_086() -> None:
    assert pm.PAYOUT == 0.86
    assert pm.P_EQ == pytest.approx(0.537634, abs=1e-6)


def test_aprova_so_com_n_ic_por_dias_e_bh() -> None:
    g_bom, g_fraco, g_pequeno = "H1|15m|38.2-50", "H1|15m|50-61.8", "H1|5m|38.2-50"
    ops = pd.concat(
        [
            _ops(g_bom, "BTCUSDT", 700, 400),  # 63,6%: passa
            _ops(g_fraco, "BTCUSDT", 560, 540),  # 50,9%: abaixo do equilíbrio
            _ops(g_pequeno, "BTCUSDT", 150, 50),  # 75%, mas n = 200 < 300
        ]
    )
    r = pm.avaliar_familia(ops).set_index(["ativo", "grupo"])
    assert bool(r.loc[("BTCUSDT", g_bom), "aprovado"])
    assert not bool(r.loc[("BTCUSDT", g_fraco), "aprovado"])
    assert not bool(r.loc[("BTCUSDT", g_pequeno), "aprovado"])
    assert r.loc[("BTCUSDT", g_pequeno), "n"] == 200


def test_limite_inferior_do_ic_precisa_superar_o_equilibrio() -> None:
    # 56,5% com n = 400: o IC por dias ainda inclui o equilíbrio de 53,76%
    r = pm.avaliar_familia(_ops("H1|15m|38.2-50", "ETHUSDT", 226, 174)).set_index(
        ["ativo", "grupo"]
    )
    linha = r.loc[("ETHUSDT", "H1|15m|38.2-50")]
    assert linha["ic_inf"] < pm.P_EQ and not bool(linha["aprovado"])


def test_eventos_do_mesmo_dia_nao_valem_como_amostras_independentes() -> None:
    # 400 eventos a 60% parecem passar no Wilson ingênuo (inferior ~55%), mas são só 40 dias
    ops = _ops_em_blocos("H1|15m|38.2-50", "BTCUSDT", dias=40, por_dia=10, dias_ganhos=24)
    linha = pm.avaliar_familia(ops).set_index(["ativo", "grupo"]).loc[("BTCUSDT", "H1|15m|38.2-50")]
    assert linha["n"] == 400 and linha["wilson_inf"] > pm.P_EQ  # o ingênuo aprovaria
    assert linha["ic_inf"] < pm.P_EQ and not bool(linha["aprovado"])


def test_exige_dias_minimos_alem_do_n() -> None:
    ops = _ops_em_blocos("H1|15m|38.2-50", "BTCUSDT", dias=10, por_dia=60, dias_ganhos=10)
    linha = pm.avaliar_familia(ops).set_index(["ativo", "grupo"]).loc[("BTCUSDT", "H1|15m|38.2-50")]
    assert linha["n"] == 600 and linha["dias"] == 10 and not bool(linha["aprovado"])


def test_bootstrap_por_dia_e_deterministico() -> None:
    ops = _ops("H1|15m|38.2-50", "BTCUSDT", 700, 400)
    a, b = pm.avaliar_familia(ops), pm.avaliar_familia(ops)
    pd.testing.assert_frame_equal(a, b)


def test_familia_tem_tamanho_fixo_e_bh_conta_todos_os_testes() -> None:
    r = pm.avaliar_familia(pd.DataFrame(columns=_ops("x", "BTCUSDT", 1, 1).columns))
    assert len(r) == len(pm.familia()) == 32
    assert not r["aprovado"].any()
    assert (r["n"] == 0).all()


def test_h2_diferenca_a_favor_menos_contra() -> None:
    ops = pd.concat(
        [
            _ops("H2|a_favor", "BTCUSDT", 650, 450),
            _ops("H2|contra", "BTCUSDT", 520, 580),
        ]
    )
    r = pm.avaliar_familia(ops).set_index(["ativo", "grupo"])
    dif = r.loc[("BTCUSDT", "H2|dif")]
    assert dif["n"] == 2200 and bool(dif["aprovado"]) and dif["taxa"] > 0.1  # 0,59 − 0,47


def test_h2_diferenca_em_blocos_de_regime_nao_aprova() -> None:
    # a favor ganha nos mesmos dias em que contra perde: 30 dias não bastam para a diferença
    a = _ops_em_blocos("H2|a_favor", "BTCUSDT", 30, 20, 17)
    c = _ops_em_blocos("H2|contra", "BTCUSDT", 30, 20, 13)
    dif = (
        pm.avaliar_familia(pd.concat([a, c]))
        .set_index(["ativo", "grupo"])
        .loc[("BTCUSDT", "H2|dif")]
    )
    assert dif["taxa"] > 0 and not bool(dif["aprovado"])


# ------------------------------------------------------------------ honestidade do protocolo
def test_etapas_e_guarda_da_confirmatoria() -> None:
    pm.etapa_permitida("exploratoria", date(2026, 12, 8))
    pm.etapa_permitida("validacao", date(2026, 12, 8))
    with pytest.raises(PermissionError):
        pm.etapa_permitida("confirmatoria", date(2026, 12, 8))
    with pytest.raises(PermissionError):
        pm.etapa_permitida("confirmatoria", date(2027, 12, 31))
    pm.etapa_permitida("confirmatoria", date(2028, 1, 15))
    with pytest.raises(ValueError):
        pm.etapa_permitida("qualquer", date(2030, 1, 1))
    ex, va, co = (pm.ETAPAS[k] for k in ("exploratoria", "validacao", "confirmatoria"))
    assert ex[1] < va[0] and va[1] < co[0]  # sem sobreposição: o holdout não vaza para a descoberta


def test_parametros_congelados_batem_com_o_pre_registro() -> None:
    texto = json.dumps(pm.parametros_congelados(), sort_keys=True)
    assert pm.HASH_PARAMETROS == hashlib.sha256(texto.encode()).hexdigest()
    doc = Path(__file__).parents[4] / "docs" / "pesquisa" / "preregistro-pullback-mtf.md"
    assert pm.HASH_PARAMETROS in doc.read_text(encoding="utf-8")


def test_a_familia_do_doc_e_a_do_codigo() -> None:
    doc = Path(__file__).parents[4] / "docs" / "pesquisa" / "preregistro-pullback-mtf.md"
    texto = doc.read_text(encoding="utf-8")
    assert f"{len(pm.familia())} testes" in texto
    for grupo in sorted({g for _, g in pm.familia()}):
        assert grupo in texto, grupo


def test_relatorio_diz_claramente_quando_nada_passa() -> None:
    r = pm.avaliar_familia(_ops("H1|15m|38.2-50", "BTCUSDT", 500, 500))
    texto = pm.relatorio_md(r, "exploratoria")
    assert "nenhuma hipótese aprovada" in texto
    assert "não é sinal" in texto and pm.HASH_PARAMETROS in texto
    assert "nenhuma aprovação aqui vale como evidência" in texto
    assert texto.count("| BTCUSDT |") == 16 and texto.count("| ETHUSDT |") == 16


def test_relatorio_com_aprovado_nao_liga_sinal() -> None:
    r = pm.avaliar_familia(_ops("H1|15m|38.2-50", "BTCUSDT", 900, 500))
    texto = pm.relatorio_md(r, "confirmatoria")
    assert "BTCUSDT H1|15m|38.2-50" in texto and "não** liga nenhum sinal" in texto


def test_relatorio_de_rodada_sem_operacoes_e_invalido_e_nao_sem_vantagem() -> None:
    vazio = pm.avaliar_familia(pd.DataFrame(columns=_ops("x", "BTCUSDT", 1, 1).columns))
    texto = pm.relatorio_md(vazio, "exploratoria")
    assert "Rodada inválida" in texto and "nenhuma hipótese aprovada" not in texto


def test_ponta_a_ponta_simulacao_e_avaliacao_usam_o_mesmo_rotulo_de_expiracao() -> None:
    d = mercado(15 * 1440)
    ev = pm.todos_eventos(d)
    seg = np.arange(int(d.index[0]), int(d.index[-1]) + M, 1000, dtype="int64")
    c = d["c"].to_numpy()[np.clip(((seg - int(d.index[0])) // M).astype(int), 0, len(d) - 1)]
    ops = pm.simular_grupos(d, ev, SeriePrecos(seg, c, c, 1000), Expiracao.M15)
    r = pm.avaliar_familia(ops.assign(ativo="BTCUSDT"))
    assert r["n"].sum() > 0


# ------------------------------------------------------------------ lógica congelada (fontes)
DOC = Path(__file__).parents[4] / "docs" / "pesquisa" / "preregistro-pullback-mtf.md"


def test_fontes_dos_detectores_e_do_harness_batem_com_o_pre_registro() -> None:
    """Falha se a lógica mudar sem o pré-registro mudar junto (emenda datada)."""
    texto = DOC.read_text(encoding="utf-8")
    assert f"SHA256_FONTES: `{pm.hash_fontes()}`" in texto
    assert "COMMIT_CODIGO: `" in texto
    pm.verificar_codigo_congelado(DOC)  # não levanta


def test_confirmatoria_recusa_codigo_modificado(tmp_path: Path) -> None:
    falso = tmp_path / "doc.md"
    falso.write_text("SHA256_FONTES: `" + "0" * 64 + "`\n", encoding="utf-8")
    with pytest.raises(PermissionError, match="fontes"):
        pm.verificar_codigo_congelado(falso)
    with pytest.raises(PermissionError):
        pm.verificar_codigo_congelado(tmp_path / "ausente.md")


def test_hash_das_fontes_muda_com_o_conteudo(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("x = 1\n")
    h1 = pm.hash_fontes(tmp_path, ("a.py",))
    (tmp_path / "a.py").write_text("x = 2\n")
    assert pm.hash_fontes(tmp_path, ("a.py",)) != h1
    (tmp_path / "a.py").write_bytes(b"x = 2\r\n")  # fim de linha não conta
    assert pm.hash_fontes(tmp_path, ("a.py",)) == pm.hash_fontes(tmp_path, ("a.py",))
