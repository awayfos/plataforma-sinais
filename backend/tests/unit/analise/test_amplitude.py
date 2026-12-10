"""Amplitude do próximo candle: causalidade, quantis, calibração e textos (só magnitude)."""

import numpy as np
import pandas as pd
import pytest

from sinais.analise import amplitude as amp
from sinais.api import esquemas as e

T0 = 1795575600000  # alinhado à hora (e a 15 min)
M = 60_000


def serie(
    n: int = 60_000, semente: int = 11, cauda: tuple[int, float] | None = None
) -> pd.DataFrame:
    """Candles de 1m SINTÉTICOS: volatilidade estocástica (AR(1) em log), sazonalidade horária
    forte (pico às 06h UTC) e inovações t de Student. Nunca dados reais."""
    rng = np.random.default_rng(semente)
    idx = T0 + np.arange(n) * M
    hora = (idx // 3_600_000) % 24
    saz = 1 + 0.6 * np.sin(2 * np.pi * hora / 24)
    logv = np.zeros(n)
    ruido = rng.normal(0, 0.08, n)
    for t in range(1, n):
        logv[t] = 0.97 * logv[t - 1] + ruido[t]
    sigma = 0.0005 * np.exp(logv) * saz
    if cauda is not None:
        sigma[-cauda[0] :] *= cauda[1]
    r = sigma * rng.standard_t(6, n) / np.sqrt(6 / 4)
    c = 50_000 * np.exp(np.cumsum(r))
    o = np.concatenate([[50_000.0], c[:-1]])
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.3, n)) * sigma)
    lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.3, n)) * sigma)
    indice = pd.Index(idx, name="abertura", dtype="int64")
    return pd.DataFrame({"o": o, "h": h, "l": lo, "c": c}, index=indice)


@pytest.fixture(scope="module")
def historico() -> pd.DataFrame:
    return serie()


# ------------------------------------------------------------------ dados insuficientes
def test_sem_dois_dias_de_historico_nao_ha_previsao() -> None:
    curto = serie(2_000)
    assert amp.ajustar(curto) is None
    assert amp.prever(curto) is None
    assert amp.construir_amplitude(curto, "BTCUSDT") is None


# ------------------------------------------------------------------ quantis
def test_quantis_ordenados_nao_negativos_e_crescem_com_o_tempo(historico: pd.DataFrame) -> None:
    previsoes = amp.prever(historico.iloc[-18_000:])
    assert previsoes is not None and [p.tempo for p in previsoes] == ["1m", "5m", "15m"]
    for p in previsoes:
        for q in (p.amplitude, p.faixa):
            assert len(q) == 5 and all(x >= 0 for x in q)
            assert list(q) == sorted(q)
        assert p.faixa[2] >= p.amplitude[2]  # a faixa máx−mín é maior que |c−o|
    q50 = [p.amplitude[2] for p in previsoes]
    assert q50[0] < q50[1] < q50[2]  # 1m < 5m < 15m (≈ √k)


def test_residuos_de_treino_tem_80_por_cento_dentro_do_intervalo(historico: pd.DataFrame) -> None:
    p = amp.ajustar(historico)
    assert p is not None
    idx = historico.index.to_numpy(dtype="int64")
    r = np.diff(np.log(historico["c"].to_numpy()))
    ew = amp._ewma(r, amp._hora(idx)[1:], p.sazonal)
    for k in (1, 5, 15):
        _, za, _ = amp._residuos(historico, k, p.sazonal, ew)
        q = p.z_abs[k]
        dentro = float(np.mean((za >= q[0]) & (za <= q[-1])))
        assert 0.78 <= dentro <= 0.82
        assert abs(float(np.mean(za <= q[2])) - 0.5) < 0.02  # q50 é a mediana


def test_sazonalidade_por_hora_do_dia(historico: pd.DataFrame) -> None:
    p = amp.ajustar(historico)
    assert p is not None and len(p.sazonal) == 24
    assert p.sazonal[6] > 1.5 > 0.5 > p.sazonal[18]  # pico às 06h UTC, vale às 18h UTC


# ------------------------------------------------------------------ causalidade
def test_parametros_usam_so_o_historico_de_treino(historico: pd.DataFrame) -> None:
    corte = 20_000
    futuro_alterado = historico.copy()
    futuro_alterado.iloc[corte:] = futuro_alterado.iloc[corte:] * 3
    a = amp.ajustar(historico.iloc[:corte])
    b = amp.ajustar(futuro_alterado.iloc[:corte])
    assert a is not None and b is not None
    assert np.array_equal(a.sazonal, b.sazonal)
    for k in (1, 5, 15):
        assert np.array_equal(a.z_abs[k], b.z_abs[k]) and np.array_equal(a.z_rng[k], b.z_rng[k])


def test_ewma_e_residuos_de_um_candle_nao_dependem_do_futuro(historico: pd.DataFrame) -> None:
    n, corte = 30_000, 20_000
    df = historico.iloc[:n]
    alterado = df.copy()
    alterado.iloc[corte:] = alterado.iloc[corte:] * 2
    p = amp.ajustar(historico.iloc[:10_000])
    assert p is not None
    saidas = []
    for d in (df, alterado):
        idx = d.index.to_numpy(dtype="int64")
        ew = amp._ewma(np.diff(np.log(d["c"].to_numpy())), amp._hora(idx)[1:], p.sazonal)
        saidas.append((ew, amp._residuos(d, 5, p.sazonal, ew)))
    (ew1, (i1, za1, _)), (ew2, (i2, za2, _)) = saidas
    assert np.array_equal(ew1[: corte - 1], ew2[: corte - 1])
    # candles que fecham antes do corte têm exatamente o mesmo resíduo
    antes = i1 + 5 <= corte
    assert np.array_equal(za1[antes], za2[: antes.sum()])


# ------------------------------------------------------------------ calibração offline
@pytest.mark.parametrize("tempo", ["1m", "5m", "15m"])
def test_walk_forward_cobertura_do_intervalo_de_80(historico: pd.DataFrame, tempo: str) -> None:
    """Treina na 1ª metade e mede na 2ª: o intervalo de 80% deve cobrir ~80% (sintético)."""
    r = amp.cobertura_walk_forward(historico, tempo)  # type: ignore[arg-type]
    print(
        f"cobertura walk-forward {tempo}: n={r['n']:.0f} |c-o|={r['amplitude_80']:.3f}"
        f" máx-mín={r['faixa_80']:.3f}"
    )  # noqa: T201
    assert r["n"] > 1_000
    assert 0.74 <= r["amplitude_80"] <= 0.86
    assert 0.74 <= r["faixa_80"] <= 0.86


# ------------------------------------------------------------------ regime
def test_regime_alta_e_baixa_por_percentil() -> None:
    alta = amp.prever(serie(20_000, cauda=(300, 6.0)))
    baixa = amp.prever(serie(20_000, cauda=(300, 0.15)))
    assert alta is not None and baixa is not None
    assert alta[1].regime == "alta" and alta[1].percentil >= amp.PERCENTIL_ALTA
    assert baixa[1].regime == "baixa" and baixa[1].percentil <= amp.PERCENTIL_BAIXA
    assert alta[1].amplitude[2] > baixa[1].amplitude[2]


# ------------------------------------------------------------------ API e textos
def test_texto_calibrando_com_poucas_amostras(historico: pd.DataFrame) -> None:
    r = amp.construir_amplitude(historico.iloc[-18_000:], "BTCUSDT")
    assert r is not None and r.limiar_empate == 5.0
    item = next(i for i in r.itens if i.tempo == "5m")
    assert item.cobertura.calibrado is False and item.cobertura.acerto is None
    assert item.cobertura.texto == "calibrando (n<300)"
    assert item.texto.startswith("Próximo candle (5m): amplitude esperada ±US$ ")
    assert "volatilidade " in item.texto and item.texto.endswith("calibrando (n<300)")
    assert (
        r.aviso
        == "Só a magnitude esperada do movimento — não é previsão de sentido nem de resultado"
    )


def test_texto_calibrado_com_cobertura_de_30_dias(historico: pd.DataFrame) -> None:
    cob = {"5m:abs": (1000, 790), "5m:rng": (1000, 700), "1m:abs": (299, 250)}
    r = amp.construir_amplitude(historico.iloc[-18_000:], "BTCUSDT", cobertura=cob)
    assert r is not None
    cinco = next(i for i in r.itens if i.tempo == "5m")
    assert cinco.cobertura.calibrado is True and cinco.cobertura.acerto == 0.79
    assert cinco.cobertura.acerto_faixa == 0.7
    assert cinco.cobertura.texto == "intervalo de 80% acertou 79% (30d)"
    assert cinco.texto.endswith("intervalo de 80% acertou 79% (30d)")
    um = next(i for i in r.itens if i.tempo == "1m")  # 299 amostras: ainda calibrando
    assert um.cobertura.calibrado is False and um.cobertura.amostras == 299
    assert um.cobertura.texto == "calibrando (n<300)"
    exato = amp.construir_amplitude(
        historico.iloc[-18_000:], "BTCUSDT", cobertura={"5m:abs": (300, 240)}
    )
    assert exato is not None and next(i for i in exato.itens if i.tempo == "5m").cobertura.calibrado


def test_so_magnitude_sem_direcao_nem_probabilidade(historico: pd.DataFrame) -> None:
    r = amp.construir_amplitude(historico.iloc[-18_000:], "ETHUSDT")
    assert r is not None
    texto = r.model_dump_json().lower()
    for proibida in (
        "compra",
        "venda",
        "direcao",
        "direção",
        "sentido_",
        "probabilidade",
        "chance",
    ):
        assert proibida not in texto
    assert r.limiar_empate == 0.5
    assert all(i.amplitude.q10 >= 0 for i in r.itens)


def test_ativo_sem_limiar_de_empate(historico: pd.DataFrame) -> None:
    r = amp.construir_amplitude(historico.iloc[-18_000:], "XRPUSDT")
    assert r is not None and r.limiar_empate is None and not amp.movimento_pequeno(r)


def _amplitude(q50_5m: float, limiar: float | None) -> e.AmplitudeProximoCandle:
    def q(v: float) -> e.QuantisAmplitude:
        return e.QuantisAmplitude(q10=v / 4, q25=v / 2, q50=v, q75=v * 2, q90=v * 3)

    cob = e.CoberturaAmplitude(
        amostras=0, acerto=None, acerto_faixa=None, calibrado=False, janela_dias=30,
        minimo_amostras=300, texto="calibrando (n<300)",
    )  # fmt: skip
    item = e.AmplitudeTempo(
        tempo="5m", amplitude=q(q50_5m), faixa=q(q50_5m * 2), regime="baixa",
        percentil_volatilidade=10.0, cobertura=cob, texto="x",
    )  # fmt: skip
    return e.AmplitudeProximoCandle(itens=[item], limiar_empate=limiar, aviso=amp.AVISO)


def test_movimento_pequeno_perto_do_empate_proximo() -> None:
    assert amp.movimento_pequeno(_amplitude(8.0, 5.0))  # ≤ 2 × US$ 5
    assert amp.movimento_pequeno(_amplitude(10.0, 5.0))
    assert not amp.movimento_pequeno(_amplitude(10.1, 5.0))
    assert amp.movimento_pequeno(_amplitude(0.9, 0.5)) and not amp.movimento_pequeno(
        _amplitude(1.5, 0.5)
    )
    assert not amp.movimento_pequeno(None)
