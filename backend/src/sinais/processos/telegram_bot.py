"""Processo do bot do Telegram (Fase 19): atualizações, fila de saída, notificações e canal.

Desligado sem ``SINAIS_TELEGRAM_TOKEN``: só publica o estado "inativo" no Redis (a página do admin
mostra o aviso) e espera. Long polling por padrão; webhook se ``SINAIS_TELEGRAM_WEBHOOK_URL``
estiver definida (a API recebe, confere o segredo e repassa pelo Redis).

Execução: ``python -m sinais.processos.telegram_bot``.
"""

from __future__ import annotations

import asyncio
import json
import signal
from collections.abc import Awaitable, Callable
from typing import Any

from sinais.logs import obter_logger
from sinais.telegram.servico_api import CHAVE_STATUS, CHAVE_UPDATES

_log = obter_logger(__name__)
STATUS_TTL_S = 120


async def repetir(
    nome: str, intervalo_s: float, passo: Callable[[], Awaitable[object]], parar: asyncio.Event
) -> None:
    """Executa ``passo`` a cada ``intervalo_s``; uma falha é registrada e não derruba o processo."""
    while not parar.is_set():
        try:
            await passo()
        except Exception as erro:
            _log.error(
                "telegram.passo_falhou",
                extra={"campos": {"passo": nome, "erro": type(erro).__name__}},
            )
        try:
            await asyncio.wait_for(parar.wait(), intervalo_s)
        except TimeoutError:
            pass


async def principal() -> None:  # pragma: no cover - ligação de I/O
    import httpx
    from redis.asyncio import Redis
    from sqlalchemy.ext.asyncio import create_async_engine

    from sinais.api.sinais_ao_vivo import campeao_do_registro
    from sinais.core.config import carregar_configuracao
    from sinais.core.dominio import ATIVOS_V1
    from sinais.core.tempo import RelogioSistema
    from sinais.diario.estatisticas import relatorio_semanal
    from sinais.eventos.ticks_recentes import ler_recentes
    from sinais.logs import configurar_logs
    from sinais.negocio.saude import verificar_saude
    from sinais.negocio.sondas import sondas_producao
    from sinais.persistencia.analises import CHAVE, CHAVE_SITUACOES, ArmazemAnalisesRedis
    from sinais.persistencia.repositorio_contas_pg import RepositorioContasPg
    from sinais.persistencia.repositorio_diario_pg import RepositorioDiarioPg
    from sinais.persistencia.repositorio_ia_pg import RepositorioAlertasPg, RepositorioIAPg
    from sinais.persistencia.repositorio_negocio_pg import RepositorioNegocioPg
    from sinais.persistencia.repositorio_sinais_pg import RepositorioSinaisPg
    from sinais.persistencia.repositorio_telegram_pg import RepositorioTelegramPg
    from sinais.persistencia.url import url_async
    from sinais.telegram.avisos_admin import AvisosAdmin
    from sinais.telegram.canal import Canal
    from sinais.telegram.cliente import ClienteTelegram, ErroRede, ErroTelegram
    from sinais.telegram.comandos import COMANDOS, Bot, Dependencias
    from sinais.telegram.config import carregar_configuracao_telegram
    from sinais.telegram.fila import FilaRedis, Remetente
    from sinais.telegram.ligacao import ServicoLigacao
    from sinais.telegram.notificacoes import ConferenciaEnvio, Mercado, Notificador
    from sinais.telegram.partida import identificar

    cfg = carregar_configuracao()
    configurar_logs(cfg.nivel_log)
    tg = carregar_configuracao_telegram()
    redis: Any = Redis.from_url(cfg.redis_url.get_secret_value(), decode_responses=True)
    relogio = RelogioSistema()
    parar = asyncio.Event()
    laco = asyncio.get_running_loop()
    for s in (signal.SIGTERM, signal.SIGINT):
        laco.add_signal_handler(s, parar.set)

    async def publicar_status(dados: dict[str, Any]) -> None:
        await redis.set(CHAVE_STATUS, json.dumps(dados), ex=STATUS_TTL_S)

    if tg is None:
        _log.warning(
            "telegram.desligado", extra={"campos": {"motivo": "SINAIS_TELEGRAM_TOKEN ausente"}}
        )
        await repetir("status", 30, lambda: publicar_status({"ativo": False}), parar)
        await redis.aclose()
        return

    engine = create_async_engine(url_async(cfg.database_url.get_secret_value()))
    simbolos = tuple(a.simbolo for a in ATIVOS_V1)
    repo = RepositorioTelegramPg(engine)
    contas = RepositorioContasPg(engine)
    alertas = RepositorioAlertasPg(engine)
    sinais = RepositorioSinaisPg(engine)
    diario = RepositorioDiarioPg(engine)
    fila = FilaRedis(redis)
    analises = ArmazemAnalisesRedis(redis, CHAVE)
    situacoes = ArmazemAnalisesRedis(redis, CHAVE_SITUACOES)

    async def mercado(simbolo: str) -> Mercado:
        m = Mercado()
        ticks = await ler_recentes(redis, simbolo)
        if ticks:
            m.preco = float(json.loads(ticks[-1])["preco"])
        bruto = await analises.obter(simbolo)
        m.analise = json.loads(bruto) if bruto else None
        bruto = await situacoes.obter(simbolo)
        m.situacoes = json.loads(bruto) if bruto else None
        return m

    async def relatorio(uid: int) -> Any:
        return relatorio_semanal(await diario.listar(uid), relogio.agora_ms())

    async def saude() -> dict[str, Any]:
        _, completas = sondas_producao(engine, redis, simbolos, relogio, "/backups/ultimo.json")
        return await verificar_saude(completas)

    async with httpx.AsyncClient() as http:
        cli = ClienteTelegram(tg.token, http, tg.api_url)

        async def esperar(segundos: float) -> bool:
            try:
                await asyncio.wait_for(parar.wait(), segundos)
            except TimeoutError:
                return False
            return True

        usuario_bot = await identificar(cli, publicar_status, esperar)
        if usuario_bot is None:  # token inválido (ocioso até parar) ou encerrando
            await engine.dispose()
            await redis.aclose()
            return
        try:
            await cli.definir_comandos(COMANDOS)
            if tg.webhook_url and tg.webhook_segredo:
                await cli.definir_webhook(tg.webhook_url, tg.webhook_segredo)
            else:
                await cli.remover_webhook()
        except (ErroTelegram, ErroRede) as erro:
            _log.error(
                "telegram.config_inicial_falhou", extra={"campos": {"erro": type(erro).__name__}}
            )

        bot = Bot(
            Dependencias(
                repo, ServicoLigacao(repo), contas, alertas, sinais,
                campeao_do_registro("/app/registro"), relatorio, fila, relogio.agora_ms, simbolos,
            )
        )  # fmt: skip
        notificador = Notificador(
            repo, contas, alertas, sinais, fila, mercado, relatorio, simbolos,
            RepositorioNegocioPg(engine),
        )  # fmt: skip
        remetente = Remetente(
            fila, cli, notificador.desvincular_chat, ConferenciaEnvio(repo, contas)
        )
        canal = (
            Canal(repo, fila, tg.canal_id, sinais, mercado, simbolos, cfg_url())
            if tg.canal_id
            else None
        )
        admin = (
            AvisosAdmin(repo, fila, tg.admin_chat_id, RepositorioIAPg(engine), sinais, saude)
            if tg.admin_chat_id
            else None
        )
        _log.info(
            "telegram.iniciado",
            extra={"campos": {"modo": tg.modo, "canal": bool(canal), "admin": bool(admin)}},
        )

        async def tratar(update: dict[str, Any]) -> None:
            if cb := update.get("callback_query"):
                try:
                    await cli.responder_callback(str(cb["id"]))
                except (ErroTelegram, ErroRede):
                    pass
            await bot.tratar(update)

        offset: list[int | None] = [None]

        async def polling() -> None:
            for u in await cli.get_updates(offset[0], 25):
                offset[0] = int(u["update_id"]) + 1
                await tratar(u)

        async def webhook() -> None:
            item = await redis.blpop([CHAVE_UPDATES], timeout=5)
            if item:
                await tratar(json.loads(item[1]))

        async def status() -> None:
            await publicar_status(
                {"ativo": True, "modo": tg.modo, "bot": usuario_bot, "canal": bool(canal),
                 "admin": bool(admin), "t": relogio.agora_ms()}
            )  # fmt: skip

        passos: list[Awaitable[None]] = [
            repetir("status", 30, status, parar),
            repetir(
                "receber",
                0.1 if tg.modo == "polling" else 0.0,
                polling if tg.modo == "polling" else webhook,
                parar,
            ),
            repetir("enviar", 0.4, lambda: remetente.rodada(relogio.agora_ms()), parar),
            repetir("sinais", 5, lambda: notificador.varrer_sinais(relogio.agora_ms()), parar),
            repetir("alertas", 5, lambda: notificador.varrer_alertas(relogio.agora_ms()), parar),
            repetir("semanal", 60, lambda: notificador.varrer_semanal(relogio.agora_ms()), parar),
            repetir("conta", 300, lambda: notificador.varrer_conta(relogio.agora_ms()), parar),
        ]
        if canal:
            passos.append(repetir("canal", 60, lambda: canal.rodar(relogio.agora_ms()), parar))
        if admin:
            passos.append(repetir("admin", 30, lambda: admin.rodar(relogio.agora_ms()), parar))
        await asyncio.gather(*passos)
    await engine.dispose()
    await redis.aclose()


def cfg_url() -> str:  # pragma: no cover - leitura de ambiente
    from sinais.negocio.config import carregar_configuracao_negocio

    return carregar_configuracao_negocio().url_publica


if __name__ == "__main__":  # pragma: no cover
    asyncio.run(principal())
