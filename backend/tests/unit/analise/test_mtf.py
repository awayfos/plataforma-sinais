import numpy as np
import pandas as pd

from sinais.analise.mtf import alinhamento_de, contexto_maior, vies_do_tempo

from .sinteticos import T0, M, quadro

H4 = 240 * M
DIA = 1440 * M


def serie_4h(inclinacao: float, n: int = 80, ruido: float = 1.0, semente: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(semente)
    onda = ruido * np.sin(2 * np.pi * np.arange(n) / 16)
    c = 1000 + inclinacao * np.arange(n) + onda + rng.normal(0, 0.05, n) * (1 if ruido else 0)
    df = quadro(c.tolist(), amplitude=2.0)
    df.index = pd.Index((T0 - T0 % H4) + np.arange(n) * H4, name="abertura")
    return df


def test_vies_de_alta_baixa_e_neutro() -> None:
    alta = vies_do_tempo(serie_4h(+3.0), "4h")
    baixa = vies_do_tempo(serie_4h(-3.0), "4h")
    lateral = vies_do_tempo(serie_4h(0.0, ruido=0.0), "4h")
    assert alta.vies == 1 and baixa.vies == -1 and lateral.vies == 0
    assert alta.candles == 80 and alta.inclinacao_atr > 0 > baixa.inclinacao_atr


def test_sem_candles_suficientes_nao_inventa_vies() -> None:
    curto = vies_do_tempo(serie_4h(+3.0, n=30), "4h")
    assert curto.vies is None


def test_contexto_combina_4h_e_1d_com_peso_maior_no_4h() -> None:
    alta4, baixa4 = serie_4h(+3.0), serie_4h(-3.0)
    assert contexto_maior({"4h": alta4}).vies == "alta"
    assert contexto_maior({"4h": alta4, "1d": alta4}).vies == "alta"
    # 4h de alta contra 1D de baixa: o conflito vira neutro (pesos 0,6 e 0,4)
    assert contexto_maior({"4h": alta4, "1d": baixa4}).vies == "neutro"
    assert contexto_maior({"4h": baixa4, "1d": baixa4}).vies == "baixa"
    assert contexto_maior({}).vies == "sem_dados"


def test_so_usa_periodos_fechados() -> None:
    df = serie_4h(+3.0)
    agora_meio_do_ultimo = int(df.index[-1]) + H4 // 2
    c_fechado = contexto_maior({"4h": df}, agora=agora_meio_do_ultimo)
    assert c_fechado.h4 is not None and c_fechado.h4.candles == len(df) - 1


def test_alinhamento_relativo_ao_vies_maior() -> None:
    assert alinhamento_de(1, "alta") == "a_favor"
    assert alinhamento_de(-1, "alta") == "contra"
    assert alinhamento_de(1, "baixa") == "contra"
    assert alinhamento_de(-1, "baixa") == "a_favor"
    assert alinhamento_de(1, "neutro") == "neutro"
    assert alinhamento_de(1, "sem_dados") is None
    assert alinhamento_de(0, "alta") == "neutro"


def test_agregacao_a_partir_de_1m_so_com_blocos_completos() -> None:
    n = 4 * 240 * 12  # 12 dias de 1m, alinhados ao início de um dia
    t0 = T0 - T0 % DIA
    c = (1000 + 0.05 * np.arange(n // 4)).repeat(4)[:n]
    df = quadro(c.tolist(), amplitude=1.0, t0=t0)
    ctx = contexto_maior({}, df_1m=df)
    assert ctx.h4 is not None and ctx.h4.candles == n // 240
    assert ctx.d1 is None or ctx.d1.vies is None  # 12 dias: poucos candles diários


def test_lacuna_nos_agregados_marca_incompleto() -> None:
    cheio = serie_4h(+3.0, n=80)
    assert contexto_maior({"4h": cheio}).incompleto is False
    furado = cheio.drop(cheio.index[40])
    ctx = contexto_maior({"4h": furado})
    assert ctx.incompleto is True and ctx.vies != "sem_dados"  # ainda calcula, mas avisa
