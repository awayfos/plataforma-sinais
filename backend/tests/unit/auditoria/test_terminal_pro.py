"""Auditoria do terminal (fase 1): reproduções de problemas do gráfico do lado do backend.

Os testes marcados com ``xfail(strict=True)`` reproduzem problemas abertos (ver
``docs/auditoria/2026-12-01-terminal-pro.md``). Quando a correção entrar, o teste passa e o
``strict`` derruba o CI: aí é só remover a marcação. Os demais registram o que foi conferido e
está certo (alinhamento de 4h, 1d e 1w igual ao da Binance).
"""

import asyncio
from datetime import UTC, datetime

import pytest

from sinais.api import esquemas as e
from sinais.core.dominio import TempoGrafico, abertura_candle
from sinais.dados.agregacao import AgregadorIncremental, agregar
from sinais.persistencia.consultas_mercado import ConsultasMercadoMemoria
from sinais.persistencia.memoria import RepositorioCandlesMemoria

from ...contrato.repositorio_candles import T0, M, vela

M15 = 15 * M


def _ms(texto: str) -> int:
    return int(datetime.fromisoformat(texto).replace(tzinfo=UTC).timestamp() * 1000)


@pytest.mark.xfail(
    strict=True,
    reason="B5: REST agrega bloco de 15m incompleto; o fechado:true do WS o omite",
)
def test_rest_e_ws_concordam_sobre_bloco_15m_com_minuto_faltando() -> None:
    velas = [vela(i, preco=str(100 + i)) for i in range(30) if i != 7]  # falta o minuto 7

    async def rest() -> list[int]:
        repo = RepositorioCandlesMemoria()
        await repo.inserir(velas)
        lidos = await ConsultasMercadoMemoria(repo).candles(
            "BTCUSDT", TempoGrafico.M15, T0 + 60 * M, 500, T0 + 60 * M
        )
        return [c.abertura for c in lidos]

    ag = AgregadorIncremental(TempoGrafico.M15)
    ws = [c.abertura for c in (ag.adicionar(v) for v in velas) if c is not None]
    assert [c.abertura for c in agregar(velas, TempoGrafico.M15)] == ws == [T0 + M15]
    # O gráfico recarregado (REST) mostra o bloco de T0 com 14 minutos; ao vivo ele nunca
    # recebe o fechado:true dessa barra. As duas fontes deveriam concordar (ou o REST marcar
    # o candle como parcial).
    assert asyncio.run(rest()) == ws


@pytest.mark.xfail(
    strict=True,
    reason="B4: /api/ativos não expõe precisão/tick do preço; o gráfico usa 2 casas fixas",
)
def test_ativo_expoe_precisao_do_preco() -> None:
    assert "precisao_preco" in e.Ativo.model_fields or "tick" in e.Ativo.model_fields


def test_4h_e_1d_alinham_em_utc_e_1w_na_segunda() -> None:
    """Conferido: igual à Binance (4h em 00/04/08… UTC, dia 00:00, semana na segunda)."""
    t = _ms("2026-11-27T05:30:00")  # sexta-feira
    assert abertura_candle(t, TempoGrafico.H4) == _ms("2026-11-27T04:00:00")
    assert abertura_candle(t, TempoGrafico.D1) == _ms("2026-11-27T00:00:00")
    assert abertura_candle(t, TempoGrafico.W1) == _ms("2026-11-23T00:00:00")  # segunda


def test_rest_15m_com_lacuna_de_coleta_nao_cria_barra_nem_marca_o_buraco() -> None:
    """Conferido (comportamento atual, base do bug B3 no front): 30 min sem coleta somem do
    eixo; as barras vizinhas ficam coladas e a diferença de preço vira um "degrau"."""
    velas = [vela(i, preco="100") for i in range(15)] + [
        vela(i, preco="200") for i in range(45, 60)
    ]

    async def caso() -> list[int]:
        repo = RepositorioCandlesMemoria()
        await repo.inserir(velas)
        lidos = await ConsultasMercadoMemoria(repo).candles(
            "BTCUSDT", TempoGrafico.M15, T0 + 60 * M, 500, T0 + 60 * M
        )
        return [c.abertura for c in lidos]

    assert asyncio.run(caso()) == [T0, T0 + 3 * M15]
