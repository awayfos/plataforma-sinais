"""Leitura da IA: síntese determinística da ``Analise`` (descritiva, nunca um sinal)."""

import re
from typing import Any

import pytest

from sinais.analise.leitura import AVISO, ler
from sinais.api import esquemas as e


def _analise(**sobre: Any) -> e.Analise:
    base: dict[str, Any] = {
        "simbolo": "BTCUSDT",
        "t": 1_700_000_000_000,
        "preco": "47411.20",
        "tendencia": {"1m": 0, "5m": 0, "15m": 0, "1h": 0},
        "forca_tendencia": 15.0,
        "forca_tendencia_tempo": "1m",
        "regioes": e.Regioes(resistencia=None, suporte=None),
        "estrutura": e.Estrutura(ultimo_evento=None, topo=None, fundo=None),
        "volume": e.VolumeAnalise(relativo=1.0, pressao_compradora=0.0),
        "indicadores": e.Indicadores(rsi=50.0, macd_hist=0.0, estoc_k=50.0, bb_pct=0.5, atr=45.0),
        "price_action": e.PriceAction(impulso=0.2, desaceleracao=0.1, lateral=False),
        "resumo": [],
    }
    base.update(sobre)
    return e.Analise(**base)


def _caso_do_cliente() -> e.Analise:
    return _analise(
        tendencia={"1m": -1, "5m": 0, "15m": -1, "1h": 0},
        forca_tendencia=26.98,
        regioes=e.Regioes(
            resistencia=e.Regiao(preco=47429.54, distancia_atr=0.4, toques=7),
            suporte=e.Regiao(preco=47393.79, distancia_atr=0.4, toques=7),
        ),
        estrutura=e.Estrutura(ultimo_evento="CHOCH_ALTA", topo=47500.0, fundo=47300.0),
        volume=e.VolumeAnalise(relativo=1.1, pressao_compradora=-0.17),
        indicadores=e.Indicadores(
            rsi=44.0, macd_hist=-1.2, estoc_k=30.0, bb_pct=0.4, atr=45.0, atr_15m=120.0
        ),
        price_action=e.PriceAction(impulso=0.8, desaceleracao=-0.3, lateral=False),
    )


def test_caso_do_cliente_vira_zona_de_decisao_com_texto_pronto() -> None:
    r = ler(_caso_do_cliente())
    assert r.contexto == "zona_de_decisao"
    assert r.o_que_esperar == (
        "Zona de decisão: preço entre resistência (47.429,54) e suporte (47.393,79) "
        "com 7 toques cada — aguardar rompimento com volume"
    )
    assert r.aviso == AVISO == "Leitura descritiva — não é sinal"
    assert r.vies in ("comprador", "vendedor", "neutro")


def test_zona_de_decisao_exige_faixa_menor_que_meio_atr_15m() -> None:
    larga = _caso_do_cliente().model_copy(
        update={
            "indicadores": e.Indicadores(
                rsi=44.0, macd_hist=0, estoc_k=30, bb_pct=0.4, atr=45.0, atr_15m=50.0
            )
        }
    )
    assert ler(larga).contexto != "zona_de_decisao"  # 35,75 > 0,5 × 50


def test_sem_atr_15m_nao_ha_zona_de_decisao() -> None:
    a = _caso_do_cliente()
    sem = a.model_copy(update={"indicadores": a.indicadores.model_copy(update={"atr_15m": None})})
    assert ler(sem).contexto != "zona_de_decisao"


def test_choch_contra_a_tendencia_maior_vira_ponto_contra_e_nao_reverte() -> None:
    a = _analise(
        tendencia={"1m": -1, "5m": -1, "15m": -1, "1h": -1},
        forca_tendencia=30.0,
        estrutura=e.Estrutura(ultimo_evento="CHOCH_ALTA", topo=None, fundo=None, evento_ha_min=3),
    )
    r = ler(a)
    assert r.vies == "vendedor"
    texto = " ".join(r.pontos_contra)
    assert "CHoCH de alta" in texto and "15m" in texto and "1h" in texto
    assert "não confirmada" in texto


def test_choch_a_favor_da_tendencia_vai_em_pontos_a_favor() -> None:
    a = _analise(
        tendencia={"1m": 1, "5m": 1, "15m": 1, "1h": 1},
        forca_tendencia=30.0,
        estrutura=e.Estrutura(ultimo_evento="BOS_ALTA", topo=None, fundo=None, evento_ha_min=2),
    )
    r = ler(a)
    assert r.vies == "comprador" and r.forca == "forte"
    assert any("BOS de alta" in p for p in r.pontos_a_favor)


def test_lateral_com_adx_alto_e_contradicao_declarada() -> None:
    a = _analise(
        forca_tendencia=31.5,
        price_action=e.PriceAction(impulso=0.2, desaceleracao=0.0, lateral=True),
    )
    r = ler(a)
    assert r.contexto != "lateral"
    assert any("lateral" in p and "ADX" in p and "31,5" in p for p in r.pontos_contra)
    assert r.nivel_de_confianca_da_leitura == "baixa"


def test_lateral_coerente_com_adx_baixo() -> None:
    a = _analise(
        forca_tendencia=14.0,
        price_action=e.PriceAction(impulso=0.1, desaceleracao=0.0, lateral=True),
    )
    assert ler(a).contexto == "lateral"


def test_impulso_forte_desacelerando_vira_uma_frase_so() -> None:
    a = _analise(
        tendencia={"1m": 1, "5m": 1, "15m": 1, "1h": 1},
        forca_tendencia=30.0,
        indicadores=e.Indicadores(rsi=78.0, macd_hist=1, estoc_k=90, bb_pct=1, atr=45.0),
        price_action=e.PriceAction(impulso=0.9, desaceleracao=-0.4, lateral=False),
    )
    r = ler(a)
    assert r.contexto == "exaustao"
    contra = " ".join(r.pontos_contra)
    assert "Impulso forte perdendo força" in contra
    assert "perdendo força" in r.o_que_esperar or "Exaustão" in r.o_que_esperar


def test_impulso_forte_sem_desaceleracao_nao_e_exaustao() -> None:
    a = _analise(
        tendencia={"1m": 1, "5m": 1, "15m": 1, "1h": 1},
        forca_tendencia=30.0,
        price_action=e.PriceAction(impulso=0.9, desaceleracao=0.4, lateral=False),
    )
    r = ler(a)
    assert r.contexto == "tendencia"
    assert not any("perdendo força" in p for p in r.pontos_contra)


def test_tendencias_mistas_dao_vies_neutro_e_confianca_baixa() -> None:
    a = _analise(tendencia={"1m": 1, "5m": -1, "15m": 1, "1h": -1}, forca_tendencia=22.0)
    r = ler(a)
    assert r.vies == "neutro" and r.nivel_de_confianca_da_leitura == "baixa"


def test_confianca_nao_e_probabilidade() -> None:
    r = ler(_caso_do_cliente())
    assert r.nivel_de_confianca_da_leitura in ("baixa", "media", "alta")
    assert 0 <= r.sinais_concordantes <= r.sinais_considerados <= 4
    dump = r.model_dump_json().lower()
    assert "probabilidade" not in dump.replace("não é probabilidade", "")
    assert "compra" not in dump and "venda" not in dump


def test_determinismo() -> None:
    a = _caso_do_cliente()
    assert ler(a) == ler(a)
    assert ler(a).model_dump_json() == ler(a.model_copy()).model_dump_json()


def _numeros(texto: str) -> set[float]:
    sem_rotulos = re.sub(r"\b(1m|5m|15m|1h)\b", "", texto)
    saida = set()
    for m in re.findall(r"\d[\d.]*(?:,\d+)?", sem_rotulos):
        saida.add(float(m.replace(".", "").replace(",", ".")))
    return saida


def _permitidos(a: e.Analise) -> set[float]:
    v: set[float] = set()
    for r in (a.regioes.resistencia, a.regioes.suporte):
        if r:
            v |= {r.preco, r.distancia_atr, float(r.toques)}
    for x in (
        a.forca_tendencia,
        a.indicadores.rsi,
        a.indicadores.atr,
        a.indicadores.atr_15m,
        a.volume.relativo,
        a.estrutura.topo,
        a.estrutura.fundo,
        a.price_action.impulso,
        a.price_action.desaceleracao,
        a.estrutura.evento_ha_min,
    ):
        if x is not None:
            v.add(round(abs(float(x)), 2))
    if a.estrutura.evento_ha_min is not None:
        v.add(float(a.estrutura.evento_ha_min))
    return {round(x, 2) for x in v}


@pytest.mark.parametrize(
    "a",
    [
        _caso_do_cliente(),
        _analise(
            tendencia={"1m": 1, "5m": 1, "15m": 1, "1h": 1},
            forca_tendencia=31.5,
            regioes=e.Regioes(
                resistencia=e.Regiao(preco=48000.0, distancia_atr=2.5, toques=4),
                suporte=e.Regiao(preco=47000.0, distancia_atr=3.7, toques=2),
            ),
            estrutura=e.Estrutura(
                ultimo_evento="BOS_ALTA", topo=48100.0, fundo=46900.0, evento_ha_min=12
            ),
            indicadores=e.Indicadores(rsi=78.0, macd_hist=1, estoc_k=90, bb_pct=1, atr=45.0),
            price_action=e.PriceAction(impulso=0.9, desaceleracao=-0.4, lateral=True),
        ),
    ],
)
def test_nenhum_numero_inventado(a: e.Analise) -> None:
    r = ler(a)
    textos = [r.o_que_esperar, *r.pontos_a_favor, *r.pontos_contra]
    permitidos = _permitidos(a)
    for t in textos:
        for n in _numeros(t):
            assert round(n, 2) in permitidos, f"{n} em {t!r} não vem da entrada"


# ------------------------------------------------- hierarquia top-down (4h/1D → 1h/15m → 5m/1m)
def _alta_forte(**sobre: Any) -> e.Analise:
    return _analise(
        tendencia={"1m": 1, "5m": 1, "15m": 1, "1h": 1},
        forca_tendencia=30.0,
        volume=e.VolumeAnalise(relativo=1.2, pressao_compradora=0.4),
        **sobre,
    )


def _ctx(vies: str, pont: float) -> e.ContextoMaior:
    return e.ContextoMaior(vies=vies, pontuacao=pont)  # type: ignore[arg-type]


def test_sem_contexto_maior_a_leitura_nao_muda_e_alinhamento_e_nulo() -> None:
    r = ler(_alta_forte())
    assert r.alinhamento is None and r.contra_tendencia_maior is False
    assert r.vies == "comprador"


def test_a_favor_do_4h_1d_nao_infla_a_pontuacao() -> None:
    sem = ler(_alta_forte())
    com = ler(_alta_forte(contexto_maior=_ctx("alta", 1.0)))
    assert com.alinhamento == "a_favor" and not com.contra_tendencia_maior
    assert com.pontuacao == sem.pontuacao
    assert any("4h/1D" in p for p in com.pontos_a_favor)


def test_contra_o_4h_1d_so_sinaliza_e_nao_altera_a_pontuacao() -> None:
    sem = ler(_alta_forte())
    for vies, pont in (("baixa", -1.0), ("alta", 1.0), ("neutro", 0.0), ("sem_dados", 0.0)):
        com = ler(_alta_forte(contexto_maior=_ctx(vies, pont)))
        assert com.pontuacao == sem.pontuacao
        assert com.vies == sem.vies and com.forca == sem.forca
        assert com.nivel_de_confianca_da_leitura == sem.nivel_de_confianca_da_leitura
    contra = ler(_alta_forte(contexto_maior=_ctx("baixa", -1.0)))
    assert contra.alinhamento == "contra" and contra.contra_tendencia_maior
    assert any("contra a tendência maior" in p for p in contra.pontos_contra)
    assert not any("peso" in p for p in contra.pontos_contra)


def test_4h_1d_neutro_ou_sem_dados() -> None:
    neutro = ler(_alta_forte(contexto_maior=_ctx("neutro", 0.0)))
    assert neutro.alinhamento == "neutro" and not neutro.contra_tendencia_maior
    sem_dados = ler(_alta_forte(contexto_maior=_ctx("sem_dados", 0.0)))
    assert sem_dados.alinhamento is None


def test_leitura_neutra_tem_alinhamento_neutro() -> None:
    r = ler(_analise(contexto_maior=_ctx("alta", 1.0)))
    assert r.vies == "neutro" and r.alinhamento == "neutro"


def test_pullback_aparece_como_ponto_descritivo_sem_probabilidade() -> None:
    pb = e.PullbackAnalise(
        tempo="15m", direcao="alta", t_inicio=1, t_fim=2, preco_inicio=1.0, preco_fim=2.0,
        tamanho_atr=4.0, retracao=0.38, retracao_max=0.4, fib_proxima=0.382, fib_distancia=0.0,
        estado="em_pullback", rotulo="pullback 38% de alta", alinhamento="a_favor",
    )  # fmt: skip
    r = ler(_alta_forte(contexto_maior=_ctx("alta", 1.0), pullbacks=[pb]))
    textos = " ".join(r.pontos_a_favor + r.pontos_contra)
    assert "pullback 38% de alta" in textos.lower() and "15m" in textos
    assert "%" not in textos.replace("38%", "").replace("38,2%", "")


def _pb(retracao: float, fib_proxima: float, estado: str = "em_pullback") -> e.PullbackAnalise:
    return e.PullbackAnalise(
        tempo="15m", direcao="alta", t_inicio=1, t_fim=2, preco_inicio=1.0, preco_fim=2.0,
        tamanho_atr=4.0, retracao=retracao, retracao_max=retracao, fib_proxima=fib_proxima,
        fib_distancia=round(retracao - fib_proxima, 4), estado=estado,  # type: ignore[arg-type]
        rotulo=f"pullback {round(retracao * 100)}% de alta", alinhamento="a_favor",
    )  # fmt: skip


def _textos_pullback(pb: e.PullbackAnalise) -> str:
    r = ler(_alta_forte(contexto_maior=_ctx("alta", 1.0), pullbacks=[pb]))
    return " ".join(r.pontos_a_favor + r.pontos_contra)


def test_pullback_raso_longe_de_23_6_nao_diz_perto() -> None:
    textos = _textos_pullback(_pb(0.05, 0.236))
    assert "recuo raso (5%), abaixo de 23,6%" in textos
    assert "perto de" not in textos


def test_pullback_perto_de_um_nivel_de_fibonacci_diz_perto() -> None:
    textos = _textos_pullback(_pb(0.37, 0.382))
    assert "recuo perto de 38,2% de Fibonacci" in textos


def test_pullback_entre_dois_niveis_longe_do_mais_proximo_nao_diz_perto() -> None:
    textos = _textos_pullback(_pb(0.31, 0.236))  # 7,4 pontos acima de 23,6%
    assert "perto de" not in textos
    assert "recuo de 31%, entre 23,6% e 38,2%" in textos
