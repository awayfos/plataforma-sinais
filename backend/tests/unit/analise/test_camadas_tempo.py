"""Camadas por tempo gráfico: só períodos encerrados (causal) e instantes alinhados ao tempo."""

import math
from decimal import Decimal

import pytest

from sinais.analise.camadas import montar_camadas_tempo
from sinais.dados.modelos import Candle

H = 3_600_000
DIA = 86_400_000
T0 = 1795564800000  # múltiplo de 1 dia (UTC)


def velas(intervalo: int, n: int, t0: int = T0) -> list[Candle]:
    c = [100 + 0.9 * j + 4 * math.sin(2 * math.pi * j / 10) for j in range(n // 2)]
    topo = c[-1]
    c += [topo - 0.9 * j + 4 * math.sin(2 * math.pi * j / 10) for j in range(1, n - n // 2 + 1)]
    saida = []
    for i, fech in enumerate(c):
        ab = c[i - 1] if i else fech
        saida.append(
            Candle(
                simbolo="BTCUSDT",
                intervalo_ms=intervalo,
                abertura=t0 + i * intervalo,
                abertura_preco=Decimal(str(round(ab, 2))),
                maxima=Decimal(str(round(max(ab, fech) + 0.3, 2))),
                minima=Decimal(str(round(min(ab, fech) - 0.3, 2))),
                fechamento=Decimal(str(round(fech, 2))),
                volume=Decimal(10),
                volume_cotacao=Decimal(1000),
                negocios=10,
                volume_compra_agressora=Decimal(5),
                fonte="agregado",
            )
        )
    return saida


@pytest.mark.parametrize("intervalo", [H, DIA])
def test_instantes_das_camadas_alinhados_ao_tempo_grafico(intervalo: int) -> None:
    lista = velas(intervalo, 120)
    agora = lista[-1].abertura + intervalo
    cam = montar_camadas_tempo(lista, agora)
    assert cam.pivos and cam.eventos
    instantes = [p.t for p in cam.pivos]
    instantes += [e.t for e in cam.eventos] + [e.t_origem for e in cam.eventos]
    assert all(t % intervalo == 0 and T0 <= t < agora for t in instantes)
    # um pivô de 1h cobre horas, não minutos: espaçamento mínimo de 1 período
    assert all(b.t - a.t >= intervalo for a, b in zip(cam.pivos, cam.pivos[1:], strict=False))


def test_periodo_em_formacao_fica_de_fora() -> None:
    lista = velas(H, 120)
    ultimo = lista[-1]
    # relógio no meio do último período: ele ainda não fechou
    parcial = montar_camadas_tempo(lista, ultimo.abertura + H // 2)
    sem_ultimo = montar_camadas_tempo(lista[:-1], ultimo.abertura + H)
    assert parcial == sem_ultimo


def test_causal_candle_futuro_nao_muda_as_camadas() -> None:
    lista = velas(H, 120)
    agora = lista[80].abertura + H
    com_futuro = montar_camadas_tempo(lista, agora)
    sem_futuro = montar_camadas_tempo(lista[:81], agora)
    assert com_futuro == sem_futuro


def test_serie_curta_devolve_camadas_vazias() -> None:
    lista = velas(H, 120)[:5]
    cam = montar_camadas_tempo(lista, lista[-1].abertura + H)
    assert not (cam.pivos or cam.eventos or cam.zonas or cam.regimes)


def test_janela_das_camadas_cobre_o_mesmo_tempo_que_o_1m() -> None:
    from sinais.api.rotas.mercado import LIMITE_CANDLES, PERIODOS_CAMADAS, periodos_camadas
    from sinais.core.dominio import TempoGrafico

    # 15m: 300 períodos (3 dias) deixavam o gráfico sem zonas; agora cobre os ~12,5 dias do 1m
    assert periodos_camadas(TempoGrafico("15m")) >= 1000
    assert periodos_camadas(TempoGrafico("5m")) > periodos_camadas(TempoGrafico("15m"))
    for tg in TempoGrafico:
        assert PERIODOS_CAMADAS <= periodos_camadas(tg) <= LIMITE_CANDLES


def test_janela_longa_acha_zonas_que_a_curta_nao_ve() -> None:
    m15 = 900_000
    # lateral: os níveis são tocados muitas vezes
    faixa = [100 + 4 * math.sin(2 * math.pi * j / 10) for j in range(900)]
    subida = [faixa[-1] + 0.8 * j + 4 * math.sin(2 * math.pi * j / 10) for j in range(1, 301)]
    todas = velas_de(faixa + subida, m15)
    agora = todas[-1].abertura + m15
    assert [z for z in montar_camadas_tempo(todas, agora).zonas if z.toques >= 2]
    assert not montar_camadas_tempo(todas[-300:], agora).zonas


def velas_de(fechamentos: list[float], intervalo: int) -> list[Candle]:
    saida = []
    for i, fech in enumerate(fechamentos):
        ab = fechamentos[i - 1] if i else fech
        saida.append(
            Candle(
                simbolo="BTCUSDT",
                intervalo_ms=intervalo,
                abertura=T0 + i * intervalo,
                abertura_preco=Decimal(str(round(ab, 2))),
                maxima=Decimal(str(round(max(ab, fech) + 0.3, 2))),
                minima=Decimal(str(round(min(ab, fech) - 0.3, 2))),
                fechamento=Decimal(str(round(fech, 2))),
                volume=Decimal(10),
                volume_cotacao=Decimal(1000),
                negocios=10,
                volume_compra_agressora=Decimal(5),
                fonte="agregado",
            )
        )
    return saida
