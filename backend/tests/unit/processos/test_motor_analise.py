import asyncio
import json
import math
import re
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from sinais.api.esquemas import Analise
from sinais.dados.modelos import Candle
from sinais.eventos.contratos import (
    STREAM_ANALISE_ATUALIZADA,
    evento_candle_fechado,
)
from sinais.eventos.memoria import PublicadorMemoria
from sinais.persistencia.analises import ArmazemAnalisesMemoria
from sinais.persistencia.memoria import RepositorioCandlesMemoria
from sinais.processos.motor_analise import MotorAnalise, montar_analise, montar_resumo

from ..analise.sinteticos import passeio

T0 = 1795575600000
M = 60_000


def linha(**valores: float) -> pd.DataFrame:
    """Snapshot de uma linha com os campos usados; o resto NaN."""
    base: dict[str, float] = {
        "ind_rsi": 72.346,
        "ind_macd_hist": -0.5,
        "ind_bb_pct": 0.91,
        "ind_atr_rel": 0.001,
        "ind_adx": 31.234,
        "ind_estoc_k": 88.8,
        "est_tendencia": 1.0,
        "est_bos": 0.0,
        "est_choch": 0.0,
        "est_dist_topo": 2.0,
        "est_dist_fundo": 3.0,
        "vol_relativo": 1.8,
        "vol_pressao": 0.45,
        "reg_res_dist": 0.4,
        "reg_sup_dist": 1.25,
        "reg_res_toques": 5.0,
        "reg_sup_toques": 1.0,
        "pa_impulso": 2.5,
        "pa_desaceleracao": -0.3,
        "pa_lateral": 0.0,
        "m5_est_tendencia": 1.0,
        "m15_est_tendencia": 1.0,
        "h1_est_tendencia": 1.0,
    }
    base.update(valores)
    return pd.DataFrame([base], index=pd.Index([T0], name="abertura"))


def test_montar_analise_mapeia_snapshot_para_contrato() -> None:
    a = montar_analise("BTCUSDT", linha(), "50000.10")
    assert a.simbolo == "BTCUSDT" and a.t == T0 and a.preco == "50000.10"
    assert a.tendencia == {"1m": 1, "5m": 1, "15m": 1, "1h": 1}
    assert a.forca_tendencia == 31.23
    atr = 50000.10 * 0.001
    assert a.indicadores.atr == pytest.approx(atr, abs=1e-4)
    assert a.indicadores.macd_hist == pytest.approx(-0.5 * atr, abs=1e-4)
    assert (a.indicadores.rsi, a.indicadores.bb_pct, a.indicadores.estoc_k) == (72.35, 0.91, 88.8)
    assert a.regioes.resistencia is not None
    assert a.regioes.resistencia.preco == pytest.approx(50000.10 + 0.4 * atr, abs=0.01)
    assert (a.regioes.resistencia.distancia_atr, a.regioes.resistencia.toques) == (0.4, 5)
    assert a.regioes.suporte is not None and a.regioes.suporte.toques == 1
    assert a.estrutura.topo == pytest.approx(50000.10 + 2 * atr, abs=0.01)
    assert a.estrutura.fundo == pytest.approx(50000.10 - 3 * atr, abs=0.01)
    assert a.estrutura.ultimo_evento is None
    assert (a.volume.relativo, a.volume.pressao_compradora) == (1.8, 0.45)
    assert (a.price_action.impulso, a.price_action.desaceleracao) == (2.5, -0.3)
    assert a.price_action.lateral is False


def test_ultimo_evento_procura_para_tras_e_choch_vence() -> None:
    s = pd.concat([linha(est_bos=1.0), linha(est_choch=-1.0, est_bos=-1.0), linha(), linha()])
    s.index = pd.Index([T0, T0 + M, T0 + 2 * M, T0 + 3 * M], name="abertura")
    a = montar_analise("BTCUSDT", s, "1")
    assert a.t == T0 + 3 * M
    assert a.estrutura.ultimo_evento == "CHOCH_BAIXA"
    assert montar_analise("BTCUSDT", s.iloc[:1], "1").estrutura.ultimo_evento == "BOS_ALTA"


def test_valores_ausentes_viram_null_e_tendencia_sem_contexto_zero() -> None:
    nan = math.nan
    s = linha(
        ind_rsi=nan,
        ind_atr_rel=nan,
        h1_est_tendencia=nan,
        reg_res_dist=nan,
        reg_sup_toques=0.0,
        pa_lateral=nan,
        est_dist_topo=nan,
    )
    a = montar_analise("ETHUSDT", s, "3000")
    assert a.indicadores.rsi is None and a.indicadores.atr is None
    assert a.indicadores.macd_hist is None
    assert a.tendencia["1h"] == 0
    assert a.regioes.resistencia is None and a.regioes.suporte is None
    assert a.estrutura.topo is None
    assert a.price_action.lateral is False
    texto = a.model_dump_json()
    assert "NaN" not in texto and "Infinity" not in texto


def _numeros(texto: str) -> list[float]:
    return [float(n.replace(",", ".")) for n in re.findall(r"-?\d+(?:,\d+)?", texto)]


def _valores(a: Analise) -> set[float]:
    vals: set[float] = set()

    def visitar(x: object) -> None:
        if isinstance(x, dict):
            for v in x.values():
                visitar(v)
        elif isinstance(x, list):
            for v in x:
                visitar(v)
        elif isinstance(x, (int, float)) and not isinstance(x, bool):
            vals.add(float(x))
            vals.add(abs(float(x)))

    d = a.model_dump()
    d.pop("resumo")
    visitar(d)
    return vals


@pytest.mark.parametrize(
    "valores",
    [
        {},
        {"est_tendencia": -1.0, "m5_est_tendencia": -1.0, "m15_est_tendencia": 0.0},
        {"ind_rsi": 25.0, "vol_relativo": 0.4, "vol_pressao": -0.5, "pa_lateral": 1.0},
        {"ind_adx": 12.0, "reg_res_toques": 1.0, "est_choch": 1.0},
        {"ind_adx": 15.0, "pa_lateral": 1.0, "est_bos": 1.0, "est_choch": 0.0},
        {
            f: 0.0
            for f in ("est_tendencia", "m5_est_tendencia", "m15_est_tendencia", "h1_est_tendencia")
        },
    ],
)
def test_resumo_nunca_inventa_numeros(valores: dict[str, float]) -> None:
    a = montar_analise("BTCUSDT", linha(**valores), "50000.10")
    assert a.resumo == montar_resumo(a)
    assert a.resumo
    conhecidos = _valores(a) | {1.0, 5.0, 15.0}  # rótulos de tempo gráfico (1m, 5m, 15m, 1h)
    for frase in a.resumo:
        for n in _numeros(frase):
            assert n in conhecidos, (frase, n)


def test_resumo_frases_do_contrato() -> None:
    a = montar_analise("BTCUSDT", linha(m5_est_tendencia=0.0), "50000.10")
    assert "Tendência de alta em 1m, 15m e 1h" in a.resumo
    assert "Preço a 0,4 ATR de uma resistência tocada 5 vezes" in a.resumo
    assert "Preço a 1,25 ATR de um suporte tocado 1 vez" in a.resumo
    assert "RSI em 72,35: região de sobrecompra" in a.resumo


def test_lateral_com_tendencia_ou_bos_nao_diz_mercado_lateral() -> None:
    """Pedido do cliente: alta em 1m/5m/15m + BOS de alta + "Mercado lateral" (ADX 15) se
    contradizia. Com BOS ou tendência em ≥ 2 tempos, a frase vira força de tendência baixa."""
    base = {"est_tendencia": 1.0, "m5_est_tendencia": 1.0, "m15_est_tendencia": 1.0,
            "ind_adx": 15.0, "pa_lateral": 1.0, "est_bos": 1.0, "est_choch": 0.0}  # fmt: skip
    a = montar_analise("BTCUSDT", linha(**base), "50000.10")
    assert "Mercado lateral" not in a.resumo
    assert "Força de tendência baixa (ADX 15 no 1m) — movimento ainda sem confirmação" in a.resumo
    assert not any(f.startswith("Tendência fraca") for f in a.resumo)  # sem repetir o ADX
    # só BOS, sem tendência alinhada
    so_bos = {**base, "est_tendencia": 0.0, "m5_est_tendencia": 0.0, "m15_est_tendencia": 0.0,
              "h1_est_tendencia": 0.0}  # fmt: skip
    assert "Mercado lateral" not in montar_analise("BTCUSDT", linha(**so_bos), "50000.10").resumo
    # sem BOS e sem tendência alinhada: lateral de verdade
    lateral = {**so_bos, "est_bos": 0.0}
    r = montar_analise("BTCUSDT", linha(**lateral), "50000.10").resumo
    assert "Mercado lateral" in r and not any("sem confirmação" in f for f in r)


# ----------------------------------------------------------------- motor ao vivo


def vela(i: int, df: pd.DataFrame) -> Candle:
    r = df.iloc[i]
    return Candle(
        "BTCUSDT",
        M,
        int(df.index[i]),
        Decimal(f"{r['o']:.2f}"),
        Decimal(f"{max(r['h'], r['o'], r['c']):.2f}") + Decimal("0.01"),
        Decimal(f"{min(r['l'], r['o'], r['c']):.2f}") - Decimal("0.01"),
        Decimal(f"{r['c']:.2f}"),
        Decimal(f"{r['v']:.4f}"),
        Decimal("1"),
        1,
        Decimal(f"{r['vb']:.4f}"),
        "binance",
    )


async def preparar(n: int = 400) -> tuple[RepositorioCandlesMemoria, list[Candle], pd.DataFrame]:
    df = passeio(n + 5)
    velas = [vela(i, df) for i in range(n + 5)]
    repo = RepositorioCandlesMemoria()
    await repo.inserir(velas[:n])
    return repo, velas, df


def test_motor_carrega_calcula_publica_e_guarda() -> None:
    async def caso() -> None:
        repo, velas, _ = await preparar()
        pub, armazem = PublicadorMemoria(), ArmazemAnalisesMemoria()
        motor = MotorAnalise(["BTCUSDT"], repo, armazem, pub, janela_min=300)
        await motor.carregar(velas[399].fechamento_ms)
        assert motor.ultima_abertura("BTCUSDT") == velas[399].abertura
        await repo.inserir([velas[400]])
        n = await motor.processar_lote([evento_candle_fechado(velas[400])])
        assert n == 1
        assert [s for s, _ in pub.publicados] == [STREAM_ANALISE_ATUALIZADA]
        campos = pub.publicados[0][1]
        assert campos["simbolo"] == "BTCUSDT" and campos["t"] == str(velas[400].abertura)
        guardada = await armazem.obter("BTCUSDT")
        assert guardada is not None and json.loads(guardada)["t"] == velas[400].abertura
        assert json.loads(campos["analise"]) == json.loads(guardada)
        assert Decimal(json.loads(guardada)["preco"]) == velas[400].fechamento
        assert len(motor.janela("BTCUSDT")) == 300

    asyncio.run(caso())


def test_motor_ignora_repetidos_outros_intervalos_e_simbolos() -> None:
    async def caso() -> None:
        repo, velas, _ = await preparar()
        pub, armazem = PublicadorMemoria(), ArmazemAnalisesMemoria()
        motor = MotorAnalise(["BTCUSDT"], repo, armazem, pub, janela_min=300)
        await motor.carregar(velas[399].fechamento_ms)
        ev_1s = dict(evento_candle_fechado(velas[399]), intervalo_ms="1000")
        ev_eth = dict(evento_candle_fechado(velas[399]), simbolo="ETHUSDT")
        assert await motor.processar_lote([evento_candle_fechado(velas[399]), ev_1s, ev_eth]) == 0
        assert pub.publicados == []

    asyncio.run(caso())


def test_motor_preenche_lacuna_pelo_banco_e_calcula_uma_vez_por_lote() -> None:
    async def caso() -> None:
        repo, velas, df = await preparar()
        pub, armazem = PublicadorMemoria(), ArmazemAnalisesMemoria()
        motor = MotorAnalise(["BTCUSDT"], repo, armazem, pub, janela_min=300)
        await motor.carregar(velas[399].fechamento_ms)
        await repo.inserir(velas[400:405])
        # só chegaram os eventos dos candles 402 e 404 (os outros se perderam)
        n = await motor.processar_lote(
            [evento_candle_fechado(velas[402]), evento_candle_fechado(velas[404])]
        )
        assert n == 1
        assert motor.ultima_abertura("BTCUSDT") == velas[404].abertura
        janela = motor.janela("BTCUSDT")
        assert [c.abertura for c in janela[-5:]] == [v.abertura for v in velas[400:405]]
        # o resultado é idêntico ao cálculo do zero com os mesmos 300 minutos
        do_zero = MotorAnalise(
            ["BTCUSDT"], repo, ArmazemAnalisesMemoria(), PublicadorMemoria(), 300
        )
        await do_zero.carregar(velas[404].fechamento_ms)
        assert do_zero.calcular("BTCUSDT") == motor.calcular("BTCUSDT")
        del df

    asyncio.run(caso())


def test_motor_sem_dados_nao_publica() -> None:
    async def caso() -> None:
        pub = PublicadorMemoria()
        motor = MotorAnalise(
            ["BTCUSDT"], RepositorioCandlesMemoria(), ArmazemAnalisesMemoria(), pub, 300
        )
        await motor.carregar(T0)
        assert motor.calcular("BTCUSDT") is None
        assert np.isnan(np.nan)

    asyncio.run(caso())


def test_decimal_texto_sem_zeros_e_sem_expoente() -> None:
    from sinais.api.esquemas import decimal_texto

    assert decimal_texto(Decimal("50000.100000000000")) == "50000.1"
    assert decimal_texto(Decimal("30000.000000000000")) == "30000"
    assert decimal_texto(Decimal("0E-12")) == "0"
    assert decimal_texto(Decimal("0.000012340000")) == "0.00001234"


def test_evento_envenenado_e_descartado_sem_travar_o_lote() -> None:
    async def caso() -> None:
        repo, velas, _ = await preparar()
        pub, armazem = PublicadorMemoria(), ArmazemAnalisesMemoria()
        motor = MotorAnalise(["BTCUSDT"], repo, armazem, pub, janela_min=300)
        await motor.carregar(velas[399].fechamento_ms)
        await repo.inserir([velas[400]])
        ruim = dict(evento_candle_fechado(velas[400]), abertura="nao-e-numero")
        r = await motor.processar_entradas(
            [("1-0", ruim), ("2-0", evento_candle_fechado(velas[400]))]
        )
        assert (r.publicadas, r.descartadas, r.falhas) == (1, ["1-0"], [])

    asyncio.run(caso())


def test_falha_de_calculo_deixa_so_os_eventos_do_simbolo_para_nova_tentativa() -> None:
    async def caso() -> None:
        repo, velas, _ = await preparar()
        pub, armazem = PublicadorMemoria(), ArmazemAnalisesMemoria()
        motor = MotorAnalise(["BTCUSDT", "ETHUSDT"], repo, armazem, pub, janela_min=300)
        await motor.carregar(velas[399].fechamento_ms)
        await repo.inserir([velas[400]])
        original = repo.listar

        async def listar(simbolo, *args):  # type: ignore[no-untyped-def]
            if simbolo == "ETHUSDT":
                raise RuntimeError("banco fora")
            return await original(simbolo, *args)

        repo.listar = listar  # type: ignore[method-assign]
        eth = dict(evento_candle_fechado(velas[400]), simbolo="ETHUSDT")
        r = await motor.processar_entradas(
            [("1-0", evento_candle_fechado(velas[400])), ("2-0", eth)]
        )
        assert (r.publicadas, r.descartadas, r.falhas) == (1, [], ["2-0"])

    asyncio.run(caso())


def test_pendentes_entregues_demais_vao_para_a_fila_morta() -> None:
    from sinais.processos.motor_analise import decidir_pendentes

    reprocessar, desistir = decidir_pendentes([("1-0", 1), ("2-0", 5), ("3-0", 4)], maximo=5)
    assert reprocessar == ["1-0", "3-0"] and desistir == ["2-0"]


def test_nome_do_consumidor_vem_do_ambiente_ou_do_host() -> None:
    import socket

    from sinais.processos.motor_analise import nome_consumidor

    assert nome_consumidor({"SINAIS_CONSUMIDOR": "motor-a"}) == "motor-a"
    assert nome_consumidor({}) == f"motor-{socket.gethostname()}"


def test_resumo_separa_sem_tendencia_de_sem_dados() -> None:
    a = montar_analise(
        "BTCUSDT",
        linha(
            est_tendencia=0.0,
            m5_est_tendencia=0.0,
            m15_est_tendencia=1.0,
            h1_est_tendencia=math.nan,
        ),
        "50000.10",
    )
    assert "Tendência de alta em 15m" in a.resumo
    assert "Sem tendência definida em 1m e 5m" in a.resumo
    assert "Sem dados de tendência em 1h" in a.resumo
    tudo_nan = {
        c: math.nan
        for c in ("est_tendencia", "m5_est_tendencia", "m15_est_tendencia", "h1_est_tendencia")
    }
    b = montar_analise("BTCUSDT", linha(**tudo_nan), "50000.10")
    assert "Sem dados de tendência em 1m, 5m, 15m e 1h" in b.resumo
    assert not any(f.startswith("Sem tendência definida") for f in b.resumo)


def test_resumo_nunca_diz_distancia_negativa() -> None:
    a = montar_analise(
        "BTCUSDT", linha(reg_res_dist=-0.3, reg_sup_dist=-0.2, vol_pressao=-0.5), "50000.10"
    )
    texto = " | ".join(a.resumo)
    assert "-0," not in texto and "a -" not in texto
    assert "Agressão vendedora predominante (0,5)" in a.resumo


def test_falha_no_calculo_depois_de_ler_o_banco_nao_pula_a_nova_tentativa() -> None:
    """A janela só avança depois do cálculo e da publicação: a nova tentativa do mesmo evento
    (pendente sem ACK) recalcula em vez de ser ignorada como repetida."""

    async def caso() -> None:
        repo, velas, _ = await preparar()
        pub, armazem = PublicadorMemoria(), ArmazemAnalisesMemoria()
        motor = MotorAnalise(["BTCUSDT"], repo, armazem, pub, janela_min=300)
        await motor.carregar(velas[399].fechamento_ms)
        await repo.inserir([velas[400]])
        original = motor.calcular
        chamadas = {"n": 0}

        def calcular_instavel(simbolo, velas_=None, agregados=None, cobertura=None):  # type: ignore[no-untyped-def]
            chamadas["n"] += 1
            if chamadas["n"] == 1:
                raise RuntimeError("falha passageira")
            return original(simbolo, velas_, agregados, cobertura)

        motor.calcular = calcular_instavel  # type: ignore[method-assign,assignment]
        ev = evento_candle_fechado(velas[400])
        r = await motor.processar_entradas([("1-0", ev)])
        assert (r.publicadas, r.falhas) == (0, ["1-0"])
        assert motor.ultima_abertura("BTCUSDT") == velas[399].abertura
        r = await motor.processar_entradas([("1-0", ev)])  # XCLAIM entrega de novo
        assert (r.publicadas, r.falhas) == (1, [])
        assert motor.ultima_abertura("BTCUSDT") == velas[400].abertura

    asyncio.run(caso())


def test_calcular_inclui_camadas_e_serializa_compativel() -> None:
    from sinais.analise.quadro import para_quadro  # noqa: F401

    a = montar_analise("BTCUSDT", linha(), "1")
    assert a.camadas is None  # sem candles, o campo novo é opcional (retrocompatível)
    assert '"camadas":null' in a.model_dump_json()


# ---------------------------------------------------- leitura da IA e correções do painel
def test_parcela_compradora_e_o_saldo_reescalado_de_0_a_1() -> None:
    a = montar_analise("BTCUSDT", linha(vol_pressao=-0.17), "50000")
    assert a.volume.pressao_compradora == -0.17  # campo antigo: saldo -1..1, inalterado
    assert a.volume.parcela_compradora == pytest.approx(0.415)
    assert (
        montar_analise("BTCUSDT", linha(vol_pressao=math.nan), "50000").volume.parcela_compradora
        is None
    )


def test_forca_da_tendencia_diz_de_que_tempo_grafico_e() -> None:
    assert montar_analise("BTCUSDT", linha(), "50000").forca_tendencia_tempo == "1m"


def test_atr_15m_e_faixa_de_consolidacao() -> None:
    s = linha(m15_ind_atr_rel=0.004, reg_res_dist=0.4, reg_sup_dist=0.4, reg_sup_toques=7.0)
    a = montar_analise("BTCUSDT", s, "50000")
    assert a.indicadores.atr_15m == pytest.approx(200.0)
    atr1 = 50000 * 0.001
    # 0,8 ATR(1m) = 40 USD entre as regiões, 0,2 ATR(15m): uma faixa só
    assert a.regioes.faixa is not None
    assert a.regioes.faixa.largura_atr_15m == pytest.approx(0.2)
    assert a.regioes.faixa.superior - a.regioes.faixa.inferior == pytest.approx(
        0.8 * atr1, abs=0.02
    )
    longe = montar_analise("BTCUSDT", linha(m15_ind_atr_rel=0.0002, reg_sup_dist=0.4), "50000")
    assert longe.regioes.faixa is None


def test_analise_traz_a_leitura_e_a_fase_do_price_action() -> None:
    a = montar_analise("BTCUSDT", linha(pa_impulso=2.5, pa_desaceleracao=-0.3), "50000")
    assert a.price_action.fase == "Impulso forte perdendo força"
    assert a.leitura is not None and a.leitura.aviso == "Leitura descritiva — não é sinal"
    assert Analise.model_validate_json(a.model_dump_json()) == a


def test_idade_do_ultimo_evento_em_minutos() -> None:
    s = pd.concat([linha(est_bos=1.0), linha(), linha(), linha()])
    s.index = pd.Index([T0 + i * M for i in range(4)], name="abertura")
    assert montar_analise("BTCUSDT", s, "1").estrutura.evento_ha_min == 3
    assert montar_analise("BTCUSDT", s.iloc[:1], "1").estrutura.evento_ha_min == 0
    assert montar_analise("BTCUSDT", linha(), "1").estrutura.evento_ha_min is None


def test_resumo_diz_o_tempo_do_adx() -> None:
    a = montar_analise("BTCUSDT", linha(ind_adx=26.98), "50000")
    assert "Tendência forte (ADX 26,98 no 1m)" in a.resumo


def test_motor_guarda_e_publica_as_situacoes_agora() -> None:
    from sinais.situacoes.eventos import evento, quadro_eventos

    async def caso() -> None:
        repo, velas, _ = await preparar()
        pub, armazem, sit = PublicadorMemoria(), ArmazemAnalisesMemoria(), ArmazemAnalisesMemoria()
        decisao = velas[400].abertura + M

        def detectar(df: pd.DataFrame) -> pd.DataFrame:
            assert df.index[-1] == velas[400].abertura  # só dados fechados até a decisão
            return quadro_eventos([evento(decisao, "S8", "S8", "fundo", nivel=1.5)])

        motor = MotorAnalise(
            ["BTCUSDT"], repo, armazem, pub, janela_min=300, situacoes=sit, detectar=detectar
        )
        await motor.carregar(velas[399].fechamento_ms)
        await repo.inserir([velas[400]])
        await motor.processar_lote([evento_candle_fechado(velas[400])])
        guardada = json.loads(await sit.obter("BTCUSDT") or "null")
        assert guardada["t"] == decisao and guardada["itens"][0]["variacao"] == "S8"
        assert json.loads(pub.publicados[0][1]["situacoes"]) == guardada

    asyncio.run(caso())


def test_falha_do_detector_nao_derruba_a_analise() -> None:
    async def caso() -> None:
        repo, velas, _ = await preparar()
        pub, armazem, sit = PublicadorMemoria(), ArmazemAnalisesMemoria(), ArmazemAnalisesMemoria()

        def quebra(df: pd.DataFrame) -> pd.DataFrame:
            raise RuntimeError("falhou")

        motor = MotorAnalise(
            ["BTCUSDT"], repo, armazem, pub, janela_min=300, situacoes=sit, detectar=quebra
        )
        await motor.carregar(velas[399].fechamento_ms)
        await repo.inserir([velas[400]])
        assert await motor.processar_lote([evento_candle_fechado(velas[400])]) == 1
        assert await sit.obter("BTCUSDT") is None
        assert "situacoes" not in pub.publicados[0][1]

    asyncio.run(caso())


# ------------------------------------------- contexto 4h/1D, pullbacks e consolidação no motor
def _velas_tendencia(n: int) -> list[Candle]:
    """Alta contínua com ondas (n minutos terminando num múltiplo de 4 h, para fechar blocos)."""
    from ..analise.sinteticos import quadro

    t0 = (T0 // (240 * M)) * 240 * M
    c = 1000 + 0.02 * np.arange(n) + 3 * np.sin(np.arange(n) / 40)
    df = quadro(c.tolist(), amplitude=0.6, t0=t0)
    return [vela(i, df) for i in range(n)]


def test_calcular_traz_contexto_maior_pullbacks_e_consolidacoes() -> None:
    velas = _velas_tendencia(18_000)
    motor = MotorAnalise(["BTCUSDT"], RepositorioCandlesMemoria(), ArmazemAnalisesMemoria(),
                         PublicadorMemoria())  # fmt: skip
    a = motor.calcular("BTCUSDT", velas)
    assert a is not None and a.contexto_maior is not None
    assert a.contexto_maior.h4 is not None and a.contexto_maior.h4.candles >= 60
    assert a.contexto_maior.vies in ("alta", "baixa", "neutro", "sem_dados")
    assert a.leitura is not None and a.leitura.alinhamento in (None, "a_favor", "contra", "neutro")
    assert a.camadas is not None
    assert all(c.tipo == "consolidacao" for c in a.camadas.consolidacoes)
    assert all(p.tempo in ("1m", "5m", "15m") for p in a.pullbacks)
    json.loads(a.model_dump_json())  # serializa


def test_calcular_usa_agregados_do_timescaledb_quando_fornecidos() -> None:
    from ..analise.test_mtf import serie_4h

    velas = _velas_tendencia(600)
    motor = MotorAnalise(["BTCUSDT"], RepositorioCandlesMemoria(), ArmazemAnalisesMemoria(),
                         PublicadorMemoria())  # fmt: skip
    longo = serie_4h(+3.0, n=200)
    longo.index = pd.Index(longo.index.to_numpy() - 200 * 240 * M, name="abertura")  # passado
    a = motor.calcular("BTCUSDT", velas, {"4h": longo, "1d": longo.iloc[::6]})
    assert a is not None and a.contexto_maior is not None
    assert a.contexto_maior.h4 is not None and a.contexto_maior.h4.candles == len(longo)
    # só 600 minutos de 1m: sem os agregados não haveria 4h suficiente
    sem = motor.calcular("BTCUSDT", velas)
    assert sem is not None and sem.contexto_maior is not None
    assert sem.contexto_maior.vies == "sem_dados"


def test_motor_busca_agregados_pelo_provedor_antes_de_calcular() -> None:
    from ..analise.test_mtf import serie_4h

    async def caso() -> None:
        repo, velas, _ = await preparar()
        chamadas: list[tuple[str, int]] = []

        async def maiores(simbolo: str, agora: int) -> dict[str, pd.DataFrame]:
            chamadas.append((simbolo, agora))
            return {"4h": serie_4h(+3.0, n=100)}  # no futuro: fica de fora (só fechados)

        motor = MotorAnalise(["BTCUSDT"], repo, ArmazemAnalisesMemoria(), PublicadorMemoria(),
                             janela_min=300, maiores=maiores)  # fmt: skip
        await motor.carregar(velas[399].fechamento_ms)
        await repo.inserir([velas[400]])
        assert await motor.processar_lote([evento_candle_fechado(velas[400])]) == 1
        assert chamadas == [("BTCUSDT", velas[400].fechamento_ms)]

    asyncio.run(caso())


def test_provedor_de_agregados_usa_so_blocos_completos_de_4h_e_1d() -> None:
    from sinais.persistencia.consultas_mercado import ConsultasMercadoMemoria
    from sinais.processos.motor_analise import provedor_agregados

    async def caso() -> None:
        n = 3 * 1440 + 100  # 3 dias e um pouco, alinhados ao início de um dia
        t0 = (T0 // (1440 * M)) * 1440 * M
        from ..analise.sinteticos import quadro

        df = quadro((1000 + 0.01 * np.arange(n)).tolist(), amplitude=0.5, t0=t0)
        repo = RepositorioCandlesMemoria()
        await repo.inserir([vela(i, df) for i in range(n)])
        agora = t0 + n * M
        quadros = await provedor_agregados(ConsultasMercadoMemoria(repo))("BTCUSDT", agora)
        assert len(quadros["1d"]) == 3  # o dia em formação fica de fora
        assert len(quadros["4h"]) == n // 240  # 18 blocos completos de 4 h (o 19º está pela metade)
        assert int(quadros["4h"].index[-1]) + 240 * M <= agora

    asyncio.run(caso())


def test_agregados_com_lacuna_geram_aviso_e_flag_incompleto(
    caplog: pytest.LogCaptureFixture,
) -> None:
    import logging

    from ..analise.test_mtf import serie_4h

    velas = _velas_tendencia(600)
    motor = MotorAnalise(["BTCUSDT"], RepositorioCandlesMemoria(), ArmazemAnalisesMemoria(),
                         PublicadorMemoria())  # fmt: skip
    longo = serie_4h(+3.0, n=200)
    longo.index = pd.Index(longo.index.to_numpy() - 200 * 240 * M, name="abertura")
    furado = longo.drop(longo.index[100])
    with caplog.at_level(logging.WARNING):
        a = motor.calcular("BTCUSDT", velas, {"4h": furado})
    assert a is not None and a.contexto_maior is not None and a.contexto_maior.incompleto
    assert any("lacuna" in r.getMessage() or "lacuna" in str(r.__dict__) for r in caplog.records)


def test_estruturas_menores_fatiam_o_1m_antes_de_agregar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from sinais.features.snapshot import agregar_quadro as original
    from sinais.processos import motor_analise as ma

    from ..analise.sinteticos import quadro

    chamadas: list[int] = []

    def espia(q: pd.DataFrame, tg: object) -> pd.DataFrame:
        chamadas.append(len(q))
        return original(q, tg)  # type: ignore[arg-type]

    monkeypatch.setattr(ma, "agregar_quadro", espia)
    ma.estruturas_menores(quadro((1000 + np.arange(18_000) * 0.01).tolist()), "neutro")
    assert chamadas and max(chamadas) <= 4_600  # 15m: 300 candles; nunca as 18 mil linhas


# --------------------------------------------- amplitude do próximo candle (só magnitude)
def test_motor_calcula_a_amplitude_e_rastreia_a_cobertura() -> None:
    async def caso() -> None:
        repo, velas, _ = await preparar(3000)
        await repo.inserir(velas[3000:3002])
        pub, armazem = PublicadorMemoria(), ArmazemAnalisesMemoria()
        motor = MotorAnalise(["BTCUSDT"], repo, armazem, pub, janela_min=3000)
        await motor.carregar(velas[2999].fechamento_ms)
        n = await motor.processar_lote([evento_candle_fechado(velas[3000])])
        assert n == 1
        guardada = json.loads(str(await armazem.obter("BTCUSDT")))
        amp = guardada["amplitude"]
        assert [i["tempo"] for i in amp["itens"]] == ["1m", "5m", "15m"]
        assert amp["itens"][0]["cobertura"]["texto"] == "calibrando (n<300)"
        assert "direcao" not in json.dumps(amp)
        assert guardada["leitura"]["condicao"]["estado"] in {
            "condicao_de_alta",
            "condicao_de_baixa",
            "esperar",
            "sem_condicao",
        }
        # cada minuto fechado emite uma previsão de 1m, resolvida quando o candle fecha
        rastreio = motor._cobertura
        pend = await rastreio._arm.pendente("BTCUSDT", "1m")
        assert pend is not None and pend["t_abre"] == velas[3000].abertura + M
        assert (await rastreio.cobertura("BTCUSDT", velas[3000].fechamento_ms))["1m:abs"] == (0, 0)
        n = await motor.processar_lote([evento_candle_fechado(velas[3001])])
        assert n == 1
        cob = await rastreio.cobertura("BTCUSDT", velas[3001].fechamento_ms)
        assert cob["1m:abs"][0] == 1 and cob["1m:rng"][0] == 1

    asyncio.run(caso())


def test_calcular_sem_historico_suficiente_deixa_a_amplitude_nula() -> None:
    async def caso() -> None:
        repo, velas, _ = await preparar(400)
        motor = MotorAnalise(["BTCUSDT"], repo, ArmazemAnalisesMemoria(), PublicadorMemoria())
        a = motor.calcular("BTCUSDT", velas[:400])
        assert a is not None and a.amplitude is None  # < 2 dias: "sem dados", nada inventado

    asyncio.run(caso())
