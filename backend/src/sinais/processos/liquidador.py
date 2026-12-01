"""Processo do liquidador: a cada segundo, liquida os sinais vencidos (e roda o monitor de
desligamento) e as operações do diário pela Binance.

Execução: ``python -m sinais.processos.liquidador``.
"""

from __future__ import annotations

import asyncio
import signal

from sinais.diario.repositorio import RepositorioDiario
from sinais.diario.servico import LiquidadorDiario
from sinais.logs import obter_logger
from sinais.operacoes.liquidador import Liquidador

_log = obter_logger(__name__)
INTERVALO_S = 1.0


async def rodada(sinais: Liquidador, diario: LiquidadorDiario) -> tuple[int, int]:
    """Uma rodada; a falha de um lado não impede o outro."""
    feitos = [0, 0]
    lados: tuple[Liquidador | LiquidadorDiario, ...] = (sinais, diario)
    for i, liq in enumerate(lados):
        try:
            feitos[i] = await liq.rodar_uma_vez()
        except Exception as erro:
            _log.error(
                "liquidador.falhou",
                extra={"campos": {"lado": type(liq).__name__, "erro": type(erro).__name__}},
            )
    return feitos[0], feitos[1]


GC_PRINTS_MS = 24 * 3_600_000


async def limpar_prints(repo: RepositorioDiario, agora: int) -> int:
    """Apaga prints sem operação há mais de 24 h (envio abandonado). Falha só registra."""
    try:
        n = await repo.apagar_prints_orfaos(agora - GC_PRINTS_MS)
    except Exception as erro:
        _log.error("liquidador.gc_prints_falhou", extra={"campos": {"erro": type(erro).__name__}})
        return 0
    if n:
        _log.info("liquidador.gc_prints", extra={"campos": {"apagados": n}})
    return n


async def principal() -> None:  # pragma: no cover - ligação de I/O
    from sqlalchemy.ext.asyncio import create_async_engine

    from sinais.core.config import carregar_configuracao
    from sinais.core.tempo import RelogioSistema
    from sinais.logs import configurar_logs
    from sinais.operacoes.payouts import payout_exnova
    from sinais.persistencia.repositorio_contas_pg import RepositorioContasPg
    from sinais.persistencia.repositorio_diario_pg import RepositorioDiarioPg
    from sinais.persistencia.repositorio_pg import RepositorioCandlesPg
    from sinais.persistencia.repositorio_sinais_pg import RepositorioSinaisPg
    from sinais.persistencia.url import url_async

    cfg = carregar_configuracao()
    configurar_logs(cfg.nivel_log)
    engine = create_async_engine(url_async(cfg.database_url.get_secret_value()))
    relogio = RelogioSistema()
    candles = RepositorioCandlesPg(engine)
    sinais = Liquidador(
        RepositorioSinaisPg(engine),
        candles,
        payout_exnova(RepositorioContasPg(engine), relogio),
        relogio,
    )
    diario = LiquidadorDiario(RepositorioDiarioPg(engine), candles, relogio)
    parar = asyncio.Event()
    laco = asyncio.get_running_loop()
    for s in (signal.SIGTERM, signal.SIGINT):
        laco.add_signal_handler(s, parar.set)
    _log.info("liquidador.iniciado")
    repo_diario = RepositorioDiarioPg(engine)
    proxima_limpeza = 0.0
    while not parar.is_set():
        if laco.time() >= proxima_limpeza:
            await limpar_prints(repo_diario, relogio.agora_ms())
            proxima_limpeza = laco.time() + 3600
        a, b = await rodada(sinais, diario)
        if a or b:
            _log.info("liquidador.liquidados", extra={"campos": {"sinais": a, "diario": b}})
        try:
            await asyncio.wait_for(parar.wait(), INTERVALO_S)
        except TimeoutError:
            pass
    await engine.dispose()


if __name__ == "__main__":  # pragma: no cover
    asyncio.run(principal())
