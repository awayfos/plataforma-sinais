"""Processo do livro ao vivo: ``depth20@100ms`` da Binance → Pub/Sub ``livro:{SIMBOLO}``.

Efêmero (não grava): quem grava o livro para pesquisa é o ``gravador_livro`` (perfil
``pesquisa``). Usa o mesmo consumidor de streams do coletor (reconexão com backoff, renovação
antes de 24 h). Execução: ``python -m sinais.processos.livro_ao_vivo``.
"""

from __future__ import annotations

import asyncio
import signal


async def principal() -> None:  # pragma: no cover - ligação de I/O
    from redis.asyncio import Redis

    from sinais.core.config import carregar_configuracao
    from sinais.core.dominio import ATIVOS_V1
    from sinais.core.tempo import RelogioSistema
    from sinais.dados.provedores.binance.streams import (
        ConsumidorStreams,
        conector_websockets,
        url_combinada,
    )
    from sinais.livro.ao_vivo import PublicadorLivro, nomes_streams_livro
    from sinais.logs import configurar_logs, obter_logger

    cfg = carregar_configuracao()
    configurar_logs(cfg.nivel_log)
    log = obter_logger(__name__)
    simbolos = [a.simbolo_provedor for a in ATIVOS_V1]
    redis = Redis.from_url(cfg.redis_url.get_secret_value(), decode_responses=True)
    relogio = RelogioSistema()
    parar = asyncio.Event()
    laco = asyncio.get_running_loop()
    for sinal in (signal.SIGTERM, signal.SIGINT):
        laco.add_signal_handler(sinal, parar.set)

    async def publicar(canal: str, payload: str) -> None:
        await redis.publish(canal, payload)

    async def nada() -> None:
        return None

    pub = PublicadorLivro(simbolos, publicar, relogio)
    url = url_combinada(cfg.binance_ws_url, nomes_streams_livro(simbolos))
    log.info("livro_vivo.iniciando", extra={"campos": {"simbolos": simbolos}})
    await ConsumidorStreams(url, conector_websockets, relogio, pub.ao_mensagem, nada).executar(
        parar
    )
    await redis.aclose()
    log.info("livro_vivo.encerrado", extra={"campos": {"publicadas": pub.publicadas}})


if __name__ == "__main__":  # pragma: no cover
    asyncio.run(principal())
