"""Auditoria do terminal (fase 1): reproduções de problemas do gráfico do lado do backend.

Reproduções da fase 1 (``docs/auditoria/2026-12-01-terminal-pro.md``), agora passando com as
correções da fase 2 (B4, B5), e o que foi conferido e está certo (alinhamento de 4h, 1d e 1w
igual ao da Binance; lacuna sem nenhum minuto não cria barra).
"""

import asyncio
from datetime import UTC, datetime

from sinais.api import esquemas as e
from sinais.api.velas import dados_periodo_fechado
from sinais.core.dominio import TempoGrafico, abertura_candle
from sinais.dados.vela_formacao import VelaEmFormacao
from sinais.persistencia.consultas_mercado import ConsultasMercadoMemoria
from sinais.persistencia.memoria import RepositorioCandlesMemoria

from ...contrato.repositorio_candles import T0, M, vela

M15 = 15 * M


def _ms(texto: str) -> int:
    return int(datetime.fromisoformat(texto).replace(tzinfo=UTC).timestamp() * 1000)


def test_rest_e_ws_concordam_sobre_bloco_15m_com_minuto_faltando() -> None:
    """B5 corrigido: REST e ``fechado: true`` do WS (GestorVelas) seguem a mesma regra."""
    velas = [vela(i, preco=str(100 + i)) for i in range(30) if i != 7]  # falta o minuto 7

    async def rest() -> list[tuple[int, int, bool]]:
        repo = RepositorioCandlesMemoria()
        await repo.inserir(velas)
        lidos = await ConsultasMercadoMemoria(repo).candles(
            "BTCUSDT", TempoGrafico.M15, T0 + 60 * M, 500, T0 + 60 * M
        )
        return [(v.candle.abertura, v.minutos, v.parcial) for v in lidos]

    b = VelaEmFormacao("BTCUSDT", (TempoGrafico.M15,))
    b.carregar([])
    for v in velas:
        b.fechar_1m(v)
    ws = [
        (p.vela.t, d["n"], d["parcial"])
        for p in b.drenar_fechados()
        for d in [dados_periodo_fechado(p)]
    ]
    assert ws == [(T0, 14, True), (T0 + M15, 15, False)]
    assert asyncio.run(rest()) == ws


def test_ativo_expoe_precisao_do_preco() -> None:
    """B4 corrigido."""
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
        return [v.candle.abertura for v in lidos]

    assert asyncio.run(caso()) == [T0, T0 + 3 * M15]
