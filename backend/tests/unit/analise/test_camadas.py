import math

import pandas as pd

from sinais.analise.camadas import montar_camadas

from .sinteticos import T0, M, quadro


def zigzag() -> pd.DataFrame:
    """60 candles em alta em zigue-zague seguidos de 60 em baixa."""
    c = [100 + 0.9 * j + 4 * math.sin(2 * math.pi * j / 10) for j in range(60)]
    topo = c[-1]
    c += [topo - 0.9 * j + 4 * math.sin(2 * math.pi * j / 10) for j in range(1, 61)]
    return quadro(c, amplitude=0.5)


def test_pivos_trazem_instante_do_pivo_e_rotulo() -> None:
    cam = montar_camadas(zigzag(), casas_preco=2)
    assert cam.pivos, "esperava pivôs"
    rotulos = {p.rotulo for p in cam.pivos}
    assert rotulos <= {"HH", "HL", "LH", "LL"}
    assert {"HH", "HL"} <= rotulos and {"LH", "LL"} <= rotulos
    # o instante é o do candle do pivô (k=3 antes da confirmação), nunca depois do último candle
    ultimo = T0 + 119 * M
    assert all(T0 <= p.t <= ultimo - 3 * M for p in cam.pivos)
    assert [p.t for p in cam.pivos] == sorted(p.t for p in cam.pivos)


def test_eventos_bos_choch_tem_origem_antes_do_rompimento() -> None:
    cam = montar_camadas(zigzag(), casas_preco=2)
    assert cam.eventos
    for e in cam.eventos:
        assert e.tipo in ("BOS", "CHOCH") and e.sentido in (-1, 1)
        assert e.t_origem < e.t
    assert any(e.tipo == "BOS" and e.sentido == 1 for e in cam.eventos)
    assert any(e.tipo == "CHOCH" and e.sentido == -1 for e in cam.eventos)


def test_zonas_tem_faixa_toques_forca_e_tipo() -> None:
    c = [100.0, 104, 100, 96, 100, 104.1, 100, 96.1, 100, 103.9, 100, 96, 100, 104, 100, 98, 101]
    cam = montar_camadas(quadro(c, amplitude=0.4), casas_preco=2)
    assert cam.zonas
    for z in cam.zonas:
        assert z.de < z.ate and z.toques >= 1
        assert z.forca in ("fraca", "moderada", "forte")
        assert z.tipo in ("oferta", "demanda")
        assert z.t_inicio <= T0 + 16 * M
    assert any(z.tipo == "oferta" and z.toques >= 2 for z in cam.zonas)
    assert any(z.tipo == "demanda" for z in cam.zonas)


def test_regimes_sao_faixas_ordenadas_sem_sobreposicao() -> None:
    cam = montar_camadas(zigzag(), casas_preco=2)
    assert {r.tendencia for r in cam.regimes} == {1, -1}
    for r in cam.regimes:
        assert r.t_ini <= r.t_fim and r.tendencia in (-1, 1)
    for a, b in zip(cam.regimes, cam.regimes[1:], strict=False):
        assert a.t_fim < b.t_ini


def test_limites_e_serie_curta() -> None:
    assert montar_camadas(quadro([1.0, 2.0]), casas_preco=2).pivos == []
    cam = montar_camadas(zigzag(), casas_preco=2, max_pivos=2, max_eventos=1)
    assert len(cam.pivos) <= 2 and len(cam.eventos) <= 1
