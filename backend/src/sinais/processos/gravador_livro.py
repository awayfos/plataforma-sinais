"""Processo do gravador do livro de ofertas (``python -m sinais.processos.gravador_livro``)."""

from __future__ import annotations

import asyncio
import os
import signal


async def principal() -> None:  # pragma: no cover - ligação de I/O
    from pathlib import Path

    import httpx

    from sinais.core.tempo import RelogioSistema
    from sinais.dados.provedores.binance.streams import ConsumidorStreams, conector_websockets
    from sinais.livro.escritor import EscritorHorario
    from sinais.livro.gravador import GravadorLivro, carregar_config_livro, urls_streams
    from sinais.logs import configurar_logs, obter_logger

    configurar_logs(os.environ.get("SINAIS_NIVEL_LOG", "INFO"))
    log = obter_logger(__name__)
    cfg = carregar_config_livro(os.environ)
    relogio = RelogioSistema()
    escritor = EscritorHorario(Path(cfg.diretorio), "livro", cfg.limite_bytes, relogio)
    parar = asyncio.Event()
    laco = asyncio.get_running_loop()
    for sinal in (signal.SIGTERM, signal.SIGINT):
        laco.add_signal_handler(sinal, parar.set)

    async with httpx.AsyncClient(timeout=15) as http:

        async def buscar(url: str) -> object:
            r = await http.get(url)
            r.raise_for_status()
            return r.json()

        gravador = GravadorLivro(cfg, escritor, buscar)

        async def nada() -> None:
            return None

        def consumidor(origem: str, url: str) -> ConsumidorStreams:
            async def ao_mensagem(texto: str) -> None:
                await gravador.ao_mensagem(origem, texto)

            return ConsumidorStreams(url, conector_websockets, relogio, ao_mensagem, nada)

        spot, fut = urls_streams(cfg)
        tarefas = [consumidor("spot", spot).executar(parar), gravador.fotografias(parar)]
        if fut:
            tarefas.append(consumidor("futuros", fut).executar(parar))
        log.info("livro.iniciado", extra={"campos": {"simbolos": list(cfg.simbolos)}})
        try:
            await asyncio.gather(*tarefas)
        finally:
            escritor.fechar()
            log.info("livro.parado", extra={"campos": {"recebidas": gravador.recebidas}})


if __name__ == "__main__":  # pragma: no cover
    asyncio.run(principal())
