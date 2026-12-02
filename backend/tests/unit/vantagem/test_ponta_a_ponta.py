"""Prova contra falso negativo da Fase 6d: um sinal plantado só no ``fs-3`` passa pelo caminho
inteiro (linhas da janela → OOF → primário/secundário → limiares da calibração → P1/recuo no 1 s) e
aparece nas operações de B e C; sem o sinal (embaralhado), não."""

import numpy as np
import pandas as pd

from sinais.backtest.precos import SeriePrecos
from sinais.backtest.walk_forward import Dobra
from sinais.core.dominio import Expiracao
from sinais.corretoras.regras import EXNOVA
from sinais.features.radar import CELULAS
from sinais.vantagem.avaliacao import DadosAtivo, avaliar

S = 1000
M = 60_000
D = 86_400_000
G = 15 * M
T0 = 1_748_736_000_000
DIAS = 19


def _dados(plantado: bool) -> DadosAtivo:
    rng = np.random.default_rng(0)
    t = T0 + S * np.arange(DIAS * 86_400)
    slot = (t // G + 1) * G
    slots = np.unique(slot)
    z = pd.Series(rng.choice([-1.0, 1.0], len(slots)), index=slots)
    # deriva só nos 5 min finais (depois de todas as decisões): só o fs-3 plantado a antecipa
    deriva = z.reindex(slot).to_numpy() * 8e-6 * ((slot - t) <= 5 * M)
    c = 100.0 * np.exp(np.cumsum(rng.normal(0, 4e-5, len(t)) + deriva))
    precos = SeriePrecos(t, c, c, 1000)
    q = pd.DataFrame({"c": c}, index=t)
    m = (t - T0) // M
    df = q.groupby(m)["c"].agg(["first", "max", "min", "last"])
    df.columns = ["o", "h", "l", "c"]
    df.index = pd.Index(T0 + M * df.index.to_numpy(), name="abertura")
    df["v"], df["vb"] = 10.0, 5.0
    n = len(df)
    decisao = df.index.to_numpy() + M
    sinal = z.reindex((decisao // G + 1) * G).to_numpy()
    if not plantado:
        sinal = rng.permutation(sinal)
    ruido = rng.normal(size=(n, 3)).astype("float32")
    return DadosAtivo(
        ativo="TESTE",
        df_1m=df,
        x_fs2=rng.normal(size=(n, 4)).astype("float32"),
        x_fs3=np.column_stack([sinal, ruido[:, 0]]).astype("float32"),
        x_radar=ruido[:, 1:2],
        x_sit=np.zeros((n, 1), "float32"),
        celulas=pd.DataFrame(0, index=df.index, columns=list(CELULAS)),
        regras=rng.choice([-1, 0, 1], size=(n, 3)).astype("int8"),
        nomes_regras=["a", "b", "c"],
        precos=precos,
        atr=np.full(n, 0.05),
        banda_incerta=np.full(n, 0.005),
    )


def _dobras() -> list[Dobra]:
    return [
        Dobra((T0, T0 + 12 * D), (T0 + 12 * D, T0 + 15 * D), (T0 + 15 * D, T0 + 17 * D)),
        Dobra((T0 + 2 * D, T0 + 14 * D), (T0 + 14 * D, T0 + 17 * D), (T0 + 17 * D, T0 + 19 * D)),
    ]


def _taxa(ops: pd.DataFrame, cfg: str, nivel: str) -> tuple[float, int]:
    o = ops[(ops["config"] == cfg) & (ops["nivel"] == nivel)]
    w, lo = (o["resultado"] == "WIN").sum(), (o["resultado"] == "LOSS").sum()
    return w / max(1, w + lo), int(w + lo)


def test_sinal_plantado_aparece_e_some_sem_ele() -> None:
    regra = EXNOVA.regras[Expiracao.M15]
    r = avaliar(_dados(True), regra, "15m", 0.86, _dobras(), None, T0 + 30 * D, log=lambda _: None)
    ops = pd.concat(r.operacoes)
    taxa_b, n_b = _taxa(ops, "B", "50%")
    taxa_c, _ = _taxa(ops, "C", "50%")
    taxa_a, _ = _taxa(ops, "A", "50%")
    taxa_c2, _ = _taxa(ops, "C2", "50%")
    assert n_b > 100
    assert taxa_b > 0.65 and taxa_c > 0.65 and taxa_c2 > 0.6
    assert taxa_a < 0.6  # A não tem o fs-3
    assert ops["slot"].groupby([ops["config"], ops["nivel"]]).apply(lambda s: s.is_unique).all()
    assert len(r.escolhas) == 2 and r.escolhas[0]["regra_I"] in {"a", "b", "c", None}
    r0 = avaliar(
        _dados(False), regra, "15m", 0.86, _dobras(), None, T0 + 30 * D, log=lambda _: None
    )
    taxa_b0, _ = _taxa(pd.concat(r0.operacoes), "B", "50%")
    assert taxa_b0 < 0.6


def test_relatorio_a_partir_das_operacoes() -> None:
    from sinais.vantagem.relatorio import gerar

    regra = EXNOVA.regras[Expiracao.M15]
    r = avaliar(_dados(True), regra, "15m", 0.86, _dobras(), None, T0 + 30 * D, log=lambda _: None)
    ops = pd.concat(r.operacoes)
    ops2 = ops.assign(ativo="ETHUSDT")
    texto = gerar(pd.concat([ops.assign(ativo="BTCUSDT"), ops2]), r.escolhas, [], 0.86, {"x": "y"})
    assert "família pré-registrada" in texto
    assert "| C2 | BTCUSDT | 20% |" in texto
    assert "Radar dos últimos 15 minutos" in texto
    assert "recuo (C2) vs imediata (C)" in texto
    assert "Cartão" in texto and "% de chance" in texto


def test_secao_confirmatoria() -> None:
    from sinais.vantagem.relatorio import secao_confirmatoria

    regra = EXNOVA.regras[Expiracao.M15]
    r = avaliar(
        _dados(True), regra, "15m", 0.86, _dobras(), None, T0, log=lambda _: None, novos_desde=T0
    )
    ops = pd.concat(r.operacoes).assign(ativo="ETHUSDT")
    assert set(ops["conjunto"]) == {"confirmatoria"}
    texto = "\n".join(secao_confirmatoria(ops, 0.86))
    assert "CONFIRMATÓRIA em meses novos" in texto
    assert "| B ETHUSDT 15m 5% |" in texto and "| B ETHUSDT 30m 2% |" in texto
