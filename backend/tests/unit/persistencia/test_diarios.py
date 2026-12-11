"""1D/1W: histórico diário da Binance mesclado aos 1m (demonstração com poucos dias de 1m)."""

import asyncio

from sinais.core.dominio import TempoGrafico
from sinais.core.tempo import RelogioFixo
from sinais.dados.modelos import Candle, IntervaloColeta
from sinais.eventos.memoria import PublicadorMemoria
from sinais.persistencia.consultas_mercado import ConsultasMercadoMemoria
from sinais.persistencia.memoria import RepositorioCandlesMemoria
from sinais.processos.coletor_binance import Coletor

from ..dados.fonte_falsa import FonteFalsa, sintetico

D = 86_400_000
M = 60_000
# segunda-feira 00:00 UTC (a época, 1970-01-01, foi uma quinta)
SEG = 1_767_571_200_000
SEG = SEG - SEG % (7 * D) + 4 * D


def diario(t: int) -> Candle:
    return sintetico("BTCUSDT", IntervaloColeta.D1, t)


def minuto(t: int) -> Candle:
    return sintetico("BTCUSDT", IntervaloColeta.M1, t)


def _montar(
    dias_diarios: range, dias_1m: range, inicio_1m_parcial: bool
) -> ConsultasMercadoMemoria:
    repo = RepositorioCandlesMemoria()
    base = (SEG // D) * D
    asyncio.run(repo.inserir([diario(base + d * D) for d in dias_diarios]))
    minutos: list[Candle] = []
    for d in dias_1m:
        ini = base + d * D + (12 * 60 * M if inicio_1m_parcial and d == dias_1m.start else 0)
        minutos += [minuto(t) for t in range(ini, base + (d + 1) * D, M)]
    asyncio.run(repo.inserir(minutos))
    return ConsultasMercadoMemoria(repo)


def test_1d_vai_alem_dos_1m_guardados_e_o_dia_parcial_cede_ao_diario() -> None:
    base = (SEG // D) * D
    # 40 dias diários (0..39); 1m só nos 3 últimos dias (37..39), com o primeiro pela metade
    consultas = _montar(range(0, 40), range(37, 40), True)
    agora = base + 40 * D + 3600_000
    velas = asyncio.run(consultas.candles("BTCUSDT", TempoGrafico.D1, agora, 500, agora))
    aberturas = [v.candle.abertura for v in velas]
    assert aberturas == [base + d * D for d in range(40)]
    assert all(v.minutos == v.esperado for v in velas)  # nenhuma barra parcial sobrou


def test_1d_paginacao_continua_sem_buraco_nem_repeticao() -> None:
    base = (SEG // D) * D
    consultas = _montar(range(0, 40), range(37, 40), True)
    agora = base + 40 * D + 3600_000
    todas: list[int] = []
    ate = agora
    for _ in range(20):
        pagina = asyncio.run(consultas.candles("BTCUSDT", TempoGrafico.D1, ate, 7, agora))
        if not pagina:
            break
        ab = [v.candle.abertura for v in pagina]
        assert ab == sorted(set(ab))
        todas = ab + todas
        ate = ab[0]
    assert todas == [base + d * D for d in range(40)]


def test_1w_usa_semanas_completas_do_historico_diario() -> None:
    base = (SEG // D) * D
    consultas = _montar(range(0, 35), range(32, 35), False)
    agora = base + 35 * D + 3600_000
    velas = asyncio.run(consultas.candles("BTCUSDT", TempoGrafico.W1, agora, 50, agora))
    aberturas = [v.candle.abertura for v in velas]
    assert aberturas[:5] == [base + s * 7 * D for s in range(5)]
    assert len(aberturas) == len(set(aberturas))


def test_coletor_baixa_historico_diario_e_retoma_do_ultimo_dia() -> None:
    agora = (SEG // D) * D + 30 * D + 5 * 3600_000
    fonte, repo = FonteFalsa(), RepositorioCandlesMemoria()
    c = Coletor(
        ["BTCUSDT"],
        [IntervaloColeta.M1],
        fonte,
        repo,
        PublicadorMemoria(),
        RelogioFixo(agora),
        historico_dias=1,
        historico_dias_1s=1,
        historico_dias_1d=10,
    )
    asyncio.run(c.sincronizar())
    hoje = agora - agora % D
    assert asyncio.run(repo.ultima_abertura("BTCUSDT", IntervaloColeta.D1)) == hoje - D
    diarios = asyncio.run(repo.listar("BTCUSDT", IntervaloColeta.D1, 0, hoje + D))
    assert [x.abertura for x in diarios] == [hoje - k * D for k in range(10, 0, -1)]
