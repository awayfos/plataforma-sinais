"""Processo do trader mental da IA (paper trading, só admin).

Lê ``analise.atualizada`` (a análise e as situações do mesmo fechamento), pensa, abre operações
de papel em modo sombra (liquidadas pelo liquidador existente) e, a cada ciclo, sincroniza
resultados, fixa o preço de entrada pelo tick e aprende (``ia_trader.aprendizado``).

Execução: ``python -m sinais.processos.ia_trader``.
"""

from __future__ import annotations

import asyncio
import os
import signal

from sinais.eventos.contratos import STREAM_ANALISE_ATUALIZADA
from sinais.logs import obter_logger

_log = obter_logger(__name__)
GRUPO = "ia_trader"
CICLO_S = 5.0


async def principal() -> None:  # pragma: no cover - ligação de I/O
    from redis.asyncio import Redis
    from redis.exceptions import ResponseError
    from sqlalchemy.ext.asyncio import create_async_engine

    from sinais.core.config import carregar_configuracao
    from sinais.core.tempo import RelogioSistema
    from sinais.eventos.ticks_recentes import ler_recentes
    from sinais.ia_trader.feed_redis import FeedRedis
    from sinais.ia_trader.servico import ServicoIATrader
    from sinais.logs import configurar_logs
    from sinais.persistencia.repositorio_ia_pg import RepositorioIAPg
    from sinais.persistencia.repositorio_sinais_pg import RepositorioSinaisPg
    from sinais.persistencia.url import url_async
    from sinais.processos.motor_analise import nome_consumidor

    cfg = carregar_configuracao()
    configurar_logs(cfg.nivel_log)
    engine = create_async_engine(url_async(cfg.database_url.get_secret_value()))
    redis = Redis.from_url(cfg.redis_url.get_secret_value(), decode_responses=True)
    relogio = RelogioSistema()
    servico = ServicoIATrader(
        RepositorioIAPg(engine),
        RepositorioSinaisPg(engine),
        FeedRedis(redis),
        relogio.agora_ms,
        lambda simbolo: ler_recentes(redis, simbolo),
    )
    await servico.iniciar()
    parar = asyncio.Event()
    laco = asyncio.get_running_loop()
    for s in (signal.SIGTERM, signal.SIGINT):
        laco.add_signal_handler(s, parar.set)
    try:
        await redis.xgroup_create(STREAM_ANALISE_ATUALIZADA, GRUPO, id="$", mkstream=True)
    except ResponseError as erro:
        if "BUSYGROUP" not in str(erro):
            raise
    nome = nome_consumidor(os.environ)
    _log.info("ia_trader.iniciado", extra={"campos": {"consumidor": nome}})
    proximo_ciclo = 0.0
    while not parar.is_set():
        try:
            resposta = await redis.xreadgroup(
                GRUPO, nome, {STREAM_ANALISE_ATUALIZADA: ">"}, count=50, block=2000
            )
            for _, lista in resposta or []:
                for id_, campos in lista:
                    await servico.processar(dict(campos))
                    await redis.xack(STREAM_ANALISE_ATUALIZADA, GRUPO, id_)
            if laco.time() >= proximo_ciclo:
                proximo_ciclo = laco.time() + CICLO_S
                await servico.ciclo()
        except Exception as erro:
            _log.error("ia_trader.laco_falhou", extra={"campos": {"erro": repr(erro)}})
            await asyncio.sleep(1)
    await redis.aclose()
    await engine.dispose()


if __name__ == "__main__":  # pragma: no cover
    asyncio.run(principal())
