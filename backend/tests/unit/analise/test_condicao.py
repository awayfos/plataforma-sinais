"""Semáforo de condição: estado, checklist e níveis de referência (descritivos, nunca sinal)."""

import re
from typing import Any

from sinais.analise.condicao import AVISO_NIVEIS, derivar_condicao
from sinais.analise.leitura import ler
from sinais.api import esquemas as e

PROIBIDAS = re.compile(r"probabilidade|chance|melhor entrada|entre aqui|opere|entre agora", re.I)


def _vies(tempo: str, vies: str | None) -> e.ViesMaiorTempo:
    return e.ViesMaiorTempo(
        tempo=tempo,  # type: ignore[arg-type]
        vies=vies,  # type: ignore[arg-type]
        estrutura=0,
        medias=0,
        inclinacao_atr=0.0,
        candles=100,
    )


def _ctx(vies: str, h4: str | None = None, d1: str | None = None) -> e.ContextoMaior:
    return e.ContextoMaior(
        vies=vies,  # type: ignore[arg-type]
        pontuacao=0.0,
        h4=_vies("4h", h4 or (vies if vies != "sem_dados" else None)),
        d1=_vies("1d", d1 or (vies if vies != "sem_dados" else None)),
    )


def _analise(**sobre: Any) -> e.Analise:
    base: dict[str, Any] = {
        "simbolo": "BTCUSDT",
        "t": 1_700_000_000_000,
        "preco": "48802.35",
        "tendencia": {"1m": 0, "5m": 0, "15m": 0, "1h": 0},
        "forca_tendencia": 15.0,
        "regioes": e.Regioes(
            resistencia=e.Regiao(preco=48821.11, distancia_atr=3.0, toques=4),
            suporte=e.Regiao(preco=48774.69, distancia_atr=5.0, toques=5),
        ),
        "estrutura": e.Estrutura(ultimo_evento=None, topo=None, fundo=None),
        "volume": e.VolumeAnalise(relativo=1.0, pressao_compradora=0.0),
        "indicadores": e.Indicadores(rsi=50.0, macd_hist=0.0, estoc_k=50.0, bb_pct=0.5, atr=5.0),
        "price_action": e.PriceAction(impulso=0.2, desaceleracao=0.1, lateral=False),
        "resumo": [],
    }
    base.update(sobre)
    return e.Analise(**base)


def _cond(a: e.Analise, casas: int = 2, **leitura: Any) -> e.Condicao:
    lei = ler(a)
    if leitura:
        lei = lei.model_copy(update=leitura)
    return derivar_condicao(a, lei, casas)


def _baixa(**sobre: Any) -> e.Analise:
    """Todos os cinco itens ✓ para baixa; preço abaixo da resistência e acima do suporte."""
    base: dict[str, Any] = {
        "preco": "48766.10",
        "tendencia": {"1m": -1, "5m": -1, "15m": -1, "1h": 0},
        "contexto_maior": _ctx("baixa"),
        "estrutura": e.Estrutura(
            ultimo_evento="BOS_BAIXA", topo=48821.11, fundo=48700.0, evento_ha_min=5
        ),
        "volume": e.VolumeAnalise(relativo=1.4, pressao_compradora=-0.4),
        "regioes": e.Regioes(
            resistencia=e.Regiao(preco=48774.69, distancia_atr=1.72, toques=5),
            suporte=e.Regiao(preco=48740.0, distancia_atr=5.2, toques=3),
        ),
    }
    base.update(sobre)
    return _analise(**base)


def _alta(**sobre: Any) -> e.Analise:
    base: dict[str, Any] = {
        "preco": "48810.00",
        "tendencia": {"1m": 1, "5m": 1, "15m": 1, "1h": 0},
        "contexto_maior": _ctx("alta"),
        "estrutura": e.Estrutura(
            ultimo_evento="BOS_ALTA", topo=48900.0, fundo=48770.0, evento_ha_min=4
        ),
        "volume": e.VolumeAnalise(relativo=1.4, pressao_compradora=0.4),
        "regioes": e.Regioes(
            resistencia=e.Regiao(preco=48850.0, distancia_atr=8.0, toques=3),
            suporte=e.Regiao(preco=48800.0, distancia_atr=2.0, toques=4),
        ),
    }
    base.update(sobre)
    return _analise(**base)


def _pb(direcao: str, inicio: float, fim: float, retracao: float) -> e.PullbackAnalise:
    return e.PullbackAnalise(
        tempo="15m", direcao=direcao, t_inicio=1, t_fim=2,  # type: ignore[arg-type]
        preco_inicio=inicio, preco_fim=fim, tamanho_atr=4.0, retracao=retracao,
        retracao_max=retracao, fib_proxima=0.382, fib_distancia=round(retracao - 0.382, 4),
        estado="em_pullback", rotulo=f"pullback {round(retracao * 100)}% de {direcao}",
    )  # fmt: skip


def _ok(c: e.Condicao) -> dict[str, bool | None]:
    return {i.id: i.ok for i in c.checklist}


# ------------------------------------------------------------------ estados
def test_condicao_de_baixa_com_os_cinco_itens() -> None:
    c = _cond(_baixa())
    assert c.estado == "condicao_de_baixa" and c.rotulo == "CONDIÇÃO DE BAIXA"
    assert set(_ok(c).values()) == {True} and c.falta == []
    assert c.subtitulo == "Condições favoráveis à baixa"
    assert c.motivo == "4h/1D, 15m e 5m em baixa, com rompimento recente e volume acima da média."
    assert [i.rotulo for i in c.checklist] == [
        "4h/1D de baixa",
        "Tendência 15m",
        "Rompimento confirmado",
        "Volume",
        "5m alinhado ao 15m",
    ]
    assert "garantia" in c.nota and "Esperar continua sendo uma decisão válida" in c.nota
    assert c.expiracao.faixa == "5–15 min" and c.expiracao.texto == "condição de baixa"


def test_condicao_de_alta_com_os_cinco_itens() -> None:
    c = _cond(_alta())
    assert c.estado == "condicao_de_alta" and c.rotulo == "CONDIÇÃO DE ALTA"
    assert set(_ok(c).values()) == {True}
    assert c.checklist[0].rotulo == "4h/1D de alta"
    assert c.expiracao.estado == "condicao_de_alta" and c.expiracao.texto == "condição de alta"


def test_esperar_quando_o_5m_contraria_o_contexto_maior() -> None:
    a = _baixa(tendencia={"1m": 0, "5m": 1, "15m": -1, "1h": 0})
    c = _cond(a)
    assert c.estado == "esperar" and c.rotulo == "ESPERAR"
    assert c.motivo == "Contexto 4h/1D, 15m e estrutura recente em baixa, mas 5m em alta."
    assert _ok(c)["cinco_alinhado"] is False and _ok(c)["tendencia_15m"] is True
    assert c.falta == ["5m alinhado ao 15m"]
    assert c.expiracao.estado == "esperar" and c.expiracao.texto == "ESPERAR"
    assert "boa decisão" in c.nota  # ESPERAR é apresentado como resultado positivo


def test_esperar_sem_nenhuma_direcao_clara() -> None:
    a = _analise(contexto_maior=_ctx("neutro"))
    c = _cond(a)
    assert c.estado == "esperar"
    assert c.motivo == "Sem direção clara nos tempos gráficos."
    assert all(i.ok is False or i.id == "volume" for i in c.checklist)
    assert c.checklist[0].rotulo == "4h/1D com direção"


def test_esperar_com_direcao_so_parcial() -> None:
    a = _baixa(
        tendencia={"1m": 0, "5m": 0, "15m": -1, "1h": 0},
        estrutura=e.Estrutura(ultimo_evento=None, topo=None, fundo=None),
    )
    c = _cond(a)
    assert c.estado == "esperar"
    assert c.motivo == "Sem direção clara: só contexto 4h/1D e 15m em baixa; faltam confirmações."
    assert _ok(c)["rompimento"] is False
    assert c.falta == ["Rompimento confirmado", "5m alinhado ao 15m"]


def test_rompimento_velho_nao_confirma() -> None:
    velho = e.Estrutura(ultimo_evento="BOS_BAIXA", topo=None, fundo=None, evento_ha_min=40)
    c = _cond(_baixa(estrutura=velho))
    assert _ok(c)["rompimento"] is False and c.estado == "esperar"


def test_rompimento_na_direcao_oposta_nao_confirma() -> None:
    contra = e.Estrutura(ultimo_evento="BOS_ALTA", topo=None, fundo=None, evento_ha_min=2)
    c = _cond(_baixa(estrutura=contra))
    assert _ok(c)["rompimento"] is False and c.estado == "esperar"


def test_volume_na_media_ou_abaixo_nao_conta() -> None:
    c = _cond(_baixa(volume=e.VolumeAnalise(relativo=0.8, pressao_compradora=-0.4)))
    assert _ok(c)["volume"] is False and c.estado == "esperar"
    assert c.falta == ["Volume"]


def test_volume_sem_dado_vira_sem_dados_e_nunca_check() -> None:
    c = _cond(_baixa(volume=e.VolumeAnalise(relativo=None, pressao_compradora=-0.4)))
    assert _ok(c)["volume"] is None and c.estado == "esperar"
    assert c.falta == ["Volume (sem dados)"]
    assert "volume: sem dados" in c.detalhes.volume_fluxo


def test_leitura_contra_o_4h_1d_impede_a_condicao() -> None:
    c = _cond(_baixa(), contra_tendencia_maior=True)
    assert c.estado == "esperar"
    assert c.motivo == "Todos os itens estão ✓, mas a leitura aponta contra o 4h/1D."


def test_sem_condicao_so_para_dados_insuficientes() -> None:
    c = _cond(_baixa(contexto_maior=None))
    assert c.estado == "sem_condicao" and c.rotulo == "SEM CONDIÇÃO"
    assert c.motivo == "Sem dados suficientes de 4h/1D."
    assert _ok(c)["contexto_maior"] is None
    assert "4h/1D de baixa (sem dados)" in c.falta
    assert c.expiracao.texto == "sem dados suficientes"
    c2 = _cond(_baixa(contexto_maior=_ctx("sem_dados")))
    assert c2.estado == "sem_condicao"


def test_sem_condicao_quando_falta_a_tendencia_do_5m_ou_do_15m() -> None:
    sem_5m = _baixa(tendencia={"1m": -1, "15m": -1, "1h": 0})
    c = _cond(sem_5m)
    assert c.estado == "sem_condicao" and c.motivo == "Sem dados suficientes de 5m."
    assert _ok(c)["cinco_alinhado"] is None
    sem_ambos = _baixa(tendencia={"1m": -1, "1h": 0})
    assert _cond(sem_ambos).motivo == "Sem dados suficientes de 15m e 5m."


def test_nenhum_estado_diz_misto() -> None:
    for a in (_baixa(), _alta(), _analise(), _baixa(contexto_maior=None)):
        texto = _cond(a).model_dump_json()
        assert "MIST" not in texto.upper()
        assert not PROIBIDAS.search(texto)


# --------------------------------------------------------------- régua e barra
def test_regua_com_direcao_por_tempo_e_peso_maior_no_4h_e_1d() -> None:
    a = _analise(
        tendencia={"1m": 0, "5m": 1, "15m": -1, "1h": 0},
        contexto_maior=e.ContextoMaior(
            vies="baixa", pontuacao=-1.0, h4=_vies("4h", "baixa"), d1=_vies("1d", None)
        ),
    )
    r = {x.tempo: x for x in _cond(a).regua}
    assert list(r) == ["1m", "5m", "15m", "1h", "4h", "1D"]
    assert [r[t].direcao for t in r] == [
        "lateral",
        "alta",
        "baixa",
        "lateral",
        "baixa",
        "sem_dados",
    ]
    assert {t for t, x in r.items() if x.peso == "maior"} == {"4h", "1D"}


def test_regua_marca_sem_dados_quando_o_tempo_falta() -> None:
    a = _analise(tendencia={"1m": 1}, contexto_maior=None)
    assert [x.direcao for x in _cond(a).regua] == ["alta"] + ["sem_dados"] * 5


def test_barra_de_preco_dentro_da_faixa() -> None:
    f = _cond(_analise(contexto_maior=_ctx("neutro"))).faixa_preco
    assert f is not None and f.situacao == "dentro"
    assert (f.suporte, f.resistencia, f.suporte_toques, f.resistencia_toques) == (
        48774.69,
        48821.11,
        5,
        4,
    )
    assert f.suporte_pct is not None and f.resistencia_pct is not None
    assert 0 < f.suporte_pct < f.preco_pct < f.resistencia_pct < 100


def test_barra_estende_para_conter_o_preco_fora_da_faixa() -> None:
    abaixo = _cond(_analise(preco="48700.00")).faixa_preco
    assert abaixo is not None and abaixo.situacao == "abaixo" and abaixo.preco_pct >= 0
    acima = _cond(_analise(preco="48900.00")).faixa_preco
    assert acima is not None and acima.situacao == "acima" and acima.preco_pct <= 100


def test_barra_sem_regioes_e_sem_dados() -> None:
    a = _analise(regioes=e.Regioes(resistencia=None, suporte=None))
    assert _cond(a).faixa_preco is None


# ------------------------------------------------------------ níveis por estado
def test_niveis_de_baixa_zona_confirmacao_e_invalidacao() -> None:
    n = _cond(_baixa()).niveis
    assert n.aviso == AVISO_NIVEIS == "Níveis de estrutura — não são sinal nem garantia"
    assert not n.sem_dados
    assert [(x.papel, x.de, x.ate) for x in n.itens] == [
        ("zona", 48774.69, None),
        ("confirmacao", 48740.0, None),
        ("invalidacao", 48821.11, None),
    ]
    zona, confirmacao, invalidacao = n.itens
    assert zona.rotulo == "Zona de referência" and zona.origem == "resistência"
    assert zona.toques == 5
    assert (zona.distancia, zona.distancia_atr) == (8.59, 1.72)  # 48.774,69 − 48.766,10; ATR 5
    assert confirmacao.texto == "perda de 48.740,00 confirma a condição de baixa"
    assert confirmacao.distancia == 26.1
    assert invalidacao.origem == "topo da estrutura"
    assert invalidacao.texto == "acima de 48.821,11 a condição de baixa deixa de valer"


def test_niveis_de_alta_sao_o_espelho() -> None:
    n = _cond(_alta()).niveis
    assert [(x.papel, x.de) for x in n.itens] == [
        ("zona", 48800.0),
        ("confirmacao", 48850.0),
        ("invalidacao", 48770.0),
    ]
    assert n.itens[0].origem == "suporte" and n.itens[0].distancia == 10.0
    assert n.itens[1].texto == "rompimento de 48.850,00 confirma a condição de alta"
    assert n.itens[2].origem == "fundo da estrutura"
    assert n.itens[2].texto == "abaixo de 48.770,00 a condição de alta deixa de valer"


def test_niveis_do_esperar_usam_as_bordas_da_faixa() -> None:
    a = _analise(
        contexto_maior=_ctx("baixa"),
        indicadores=e.Indicadores(
            rsi=50.0, macd_hist=0.0, estoc_k=50.0, bb_pct=0.5, atr=5.0, atr_15m=100.0
        ),
        regioes=e.Regioes(
            resistencia=e.Regiao(preco=48821.11, distancia_atr=3.0, toques=4),
            suporte=e.Regiao(preco=48774.69, distancia_atr=5.0, toques=5),
            faixa=e.FaixaConsolidacao(
                inferior=48774.69,
                superior=48821.11,
                largura_atr_15m=0.46,
                toques_inferior=5,
                toques_superior=4,
            ),
        ),
    )
    c = _cond(a)
    assert c.estado == "esperar"
    acima, abaixo = c.niveis.itens
    assert (acima.papel, acima.de, acima.texto) == (
        "acima",
        48821.11,
        "acima de 48.821,11: condição de alta",
    )
    assert (abaixo.papel, abaixo.de, abaixo.texto) == (
        "abaixo",
        48774.69,
        "abaixo de 48.774,69: condição de baixa",
    )
    assert acima.origem == "topo da faixa de consolidação" and acima.toques == 4
    assert (acima.distancia, acima.distancia_atr) == (18.76, 3.75)
    assert (
        c.o_que_esperar == "Rompimento de 48.821,11 com volume — ou perda de 48.774,69 com volume"
    )
    assert c.detalhes.regioes.startswith("faixa de consolidação —")


def test_niveis_do_esperar_com_so_um_lado_omitem_o_outro() -> None:
    a = _analise(
        contexto_maior=_ctx("neutro"),
        regioes=e.Regioes(
            resistencia=e.Regiao(preco=48821.11, distancia_atr=3, toques=2), suporte=None
        ),
    )
    n = _cond(a).niveis
    assert [x.papel for x in n.itens] == ["acima"] and not n.sem_dados


def test_sem_condicao_nao_tem_niveis() -> None:
    n = _cond(_baixa(contexto_maior=None)).niveis
    assert n.itens == [] and n.sem_dados is True and n.aviso == AVISO_NIVEIS


def test_nivel_ausente_e_omitido_nunca_inventado() -> None:
    sem_suporte = _baixa(
        regioes=e.Regioes(
            resistencia=e.Regiao(preco=48774.69, distancia_atr=1.72, toques=5), suporte=None
        ),
        estrutura=e.Estrutura(ultimo_evento="BOS_BAIXA", topo=None, fundo=None, evento_ha_min=5),
    )
    n = _cond(sem_suporte).niveis
    assert [x.papel for x in n.itens] == ["zona"]  # sem suporte e sem topo: só a zona
    sem_nada = _baixa(
        regioes=e.Regioes(resistencia=None, suporte=None),
        estrutura=e.Estrutura(ultimo_evento="BOS_BAIXA", topo=None, fundo=None, evento_ha_min=5),
    )
    c = _cond(sem_nada)
    assert c.estado == "condicao_de_baixa"
    assert c.niveis.itens == [] and c.niveis.sem_dados is True


def test_zona_vem_do_nivel_do_bos_rompido_quando_ele_esta_acima_do_preco() -> None:
    camadas = e.Camadas(
        eventos=[e.EventoCamada(tipo="BOS", sentido=-1, preco=48774.69, t_origem=1, t=2)]
    )
    a = _baixa(
        camadas=camadas,
        regioes=e.Regioes(
            resistencia=e.Regiao(preco=48821.11, distancia_atr=11.0, toques=4),
            suporte=e.Regiao(preco=48740.0, distancia_atr=5.2, toques=3),
        ),
    )
    zona, confirmacao, invalidacao = _cond(a).niveis.itens
    assert (zona.de, zona.origem, zona.rompido_ha_min) == (
        48774.69,
        "nível do BOS/CHoCH rompido",
        5,
    )
    assert confirmacao.de == 48740.0 and invalidacao.de == 48821.11


def test_zona_de_fibonacci_do_pullback_e_uma_faixa_de_precos() -> None:
    a = _baixa(
        regioes=e.Regioes(
            resistencia=None, suporte=e.Regiao(preco=48740.0, distancia_atr=5, toques=3)
        ),
        estrutura=e.Estrutura(ultimo_evento="BOS_BAIXA", topo=None, fundo=None, evento_ha_min=5),
        pullbacks=[_pb("baixa", 48900.0, 48700.0, 0.33)],
    )
    c = _cond(a)
    zona = c.niveis.itens[0]
    assert (zona.papel, zona.de, zona.ate) == ("zona", 48776.4, 48823.6)
    assert zona.origem == "zona de Fibonacci 38,2%–61,8% do pullback"
    assert zona.texto == "48.776,40 – 48.823,60" and zona.distancia == 10.3
    invalidacao = c.niveis.itens[-1]
    assert (invalidacao.papel, invalidacao.de) == ("invalidacao", 48900.0)
    assert invalidacao.origem == "início do impulso do pullback"
    assert c.detalhes.pullback == "de baixa no 15m — recuo de 33%, entre 23,6% e 38,2%."


def test_niveis_arredondados_ao_tick_do_ativo() -> None:
    n = _cond(_baixa(), casas=1).niveis
    assert [x.de for x in n.itens] == [48774.7, 48740.0, 48821.1]
    assert n.itens[0].distancia == 8.6
    n0 = _cond(_baixa(), casas=0).niveis
    assert n0.itens[0].de == 48775.0


def test_distancia_em_atr_e_nula_sem_atr() -> None:
    ind = e.Indicadores(rsi=50.0, macd_hist=0.0, estoc_k=50.0, bb_pct=0.5, atr=None)
    n = _cond(_baixa(indicadores=ind)).niveis
    assert all(x.distancia_atr is None and x.distancia > 0 for x in n.itens)


def test_o_que_esperar_por_estado() -> None:
    assert _cond(_baixa()).o_que_esperar == (
        "Acompanhar se o preço se mantém abaixo de 48.774,69. "
        "Fechamento de 1m acima desse nível desfaz a leitura."
    )
    assert _cond(_alta()).o_que_esperar.startswith(
        "Acompanhar se o preço se mantém acima de 48.800,00."
    )
    assert "sem dados suficientes" in _cond(_baixa(contexto_maior=None)).o_que_esperar


# ---------------------------------------------------------------------- detalhes
def test_detalhes_regioes_estrutura_e_fluxo() -> None:
    d = _cond(_baixa()).detalhes
    assert d.regioes == "regiões — resistência 48.774,69 (5 toques); suporte 48.740,00 (3 toques)."
    assert d.estrutura == "BOS de baixa há 5 min."
    assert d.volume_fluxo == "agressão vendedora predominante; volume acima da média."
    assert d.pullback == "sem pullback em andamento."


def test_detalhes_com_dados_faltando_dizem_sem_dados() -> None:
    a = _analise(
        regioes=e.Regioes(resistencia=None, suporte=None),
        volume=e.VolumeAnalise(relativo=None, pressao_compradora=None),
    )
    d = _cond(a).detalhes
    assert d.regioes == "regiões — resistência: sem dados; suporte: sem dados."
    assert d.volume_fluxo == "agressão: sem dados; volume: sem dados."
    assert d.estrutura == "sem BOS/CHoCH recente."


def test_aviso_permanente() -> None:
    assert _cond(_analise()).aviso == "Leitura descritiva — não é sinal"


# ---------------------------------------------------- dica de amplitude (só magnitude)
def _amp(q50_5m: float, limiar: float | None = 5.0) -> e.AmplitudeProximoCandle:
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
    return e.AmplitudeProximoCandle(itens=[item], limiar_empate=limiar, aviso="a")


def test_esperar_com_movimento_esperado_pequeno_ganha_a_dica() -> None:
    a = _baixa(
        tendencia={"1m": 0, "5m": 1, "15m": -1, "1h": 0},
        amplitude=_amp(8.0),
    )
    c = _cond(a)
    assert c.estado == "esperar"
    assert c.motivo.endswith("Movimento esperado pequeno — fechamento perto da entrada.")
    assert c.motivo.startswith("Contexto 4h/1D, 15m e estrutura recente em baixa, mas 5m em alta.")


def test_esperar_com_movimento_grande_ou_sem_amplitude_nao_ganha_a_dica() -> None:
    contra_5m = {"1m": 0, "5m": 1, "15m": -1, "1h": 0}
    for amplitude in (_amp(50.0), None, _amp(1.0, limiar=None)):
        c = _cond(_baixa(tendencia=contra_5m, amplitude=amplitude))
        assert c.estado == "esperar" and "Movimento esperado" not in c.motivo


def test_a_dica_so_aparece_no_esperar() -> None:
    c = _cond(_baixa(amplitude=_amp(1.0)))
    assert c.estado == "condicao_de_baixa" and "Movimento esperado" not in c.motivo
    sem = _cond(_baixa(contexto_maior=None, amplitude=_amp(1.0)))
    assert sem.estado == "sem_condicao" and "Movimento esperado" not in sem.motivo
