"""Processo da API (FastAPI + Uvicorn).

Execução: ``python -m sinais.processos.api`` (escuta em 0.0.0.0:8000 dentro do contêiner; o
Compose publica só em 127.0.0.1:8000).
"""

from __future__ import annotations

from typing import Any


def montar_servicos() -> Any:  # pragma: no cover - ligação de I/O
    from redis.asyncio import Redis
    from sqlalchemy.ext.asyncio import create_async_engine

    from sinais.api.config import carregar_configuracao_api
    from sinais.api.eventos_redis import fonte_redis
    from sinais.api.servicos import Servicos
    from sinais.api.sinais_ao_vivo import campeao_do_registro
    from sinais.contas.admin import ServicoAdmin
    from sinais.contas.seguranca import CifraSegredos
    from sinais.contas.senhas import HasherArgon2
    from sinais.contas.servico import ParametrosContas, ServicoContas
    from sinais.contas.totp import TotpPyotp
    from sinais.core.config import carregar_configuracao
    from sinais.core.dominio import ATIVOS_V1
    from sinais.core.tempo import RelogioSistema
    from sinais.logs import configurar_logs
    from sinais.persistencia.analises import CHAVE_SITUACOES, ArmazemAnalisesRedis
    from sinais.persistencia.consultas_mercado import ConsultasMercadoPg
    from sinais.persistencia.limites_redis import ContadorRedis
    from sinais.persistencia.repositorio_contas_pg import RepositorioContasPg
    from sinais.persistencia.url import url_async

    cfg = carregar_configuracao()
    api = carregar_configuracao_api()
    configurar_logs(cfg.nivel_log)
    engine = create_async_engine(url_async(cfg.database_url.get_secret_value()), pool_pre_ping=True)
    redis = Redis.from_url(cfg.redis_url.get_secret_value(), decode_responses=True)
    hora = 3_600_000
    contas = ServicoContas(
        RepositorioContasPg(engine),
        HasherArgon2(),
        TotpPyotp(),
        CifraSegredos.de_base64(api.chave_cifra.get_secret_value()),
        ContadorRedis(redis),
        RelogioSistema(),
        ParametrosContas(
            sessao_duracao_ms=api.sessao_horas * hora,
            sessao_ociosa_ms=api.sessao_ociosa_horas * hora,
            sessoes_simultaneas=api.sessoes_simultaneas,
        ),
    )
    from sinais.api.eventos_redis import fonte_livro, fonte_negocios, fonte_ticks
    from sinais.api.livro_ws import EstadoLivro
    from sinais.api.velas import GestorVelas
    from sinais.api.ws_canais import Distribuidor
    from sinais.aprender.progresso import ServicoAprender
    from sinais.persistencia.leitor_derivativos_pg import LeitorDerivativosPg
    from sinais.persistencia.repositorio_educacao_pg import (
        LimitesHistoricoPg,
        RepositorioProgressoPg,
        RepositorioTreinoPg,
    )
    from sinais.persistencia.repositorio_pg import RepositorioCandlesPg
    from sinais.treino.servico import ServicoTreino

    distribuidor = Distribuidor()
    livro = EstadoLivro(tuple(a.simbolo for a in ATIVOS_V1))
    admin = ServicoAdmin(contas, [a.simbolo for a in ATIVOS_V1])
    mercado = ConsultasMercadoPg(engine)

    async def payout_exnova(simbolo: str, expiracao: str) -> float | None:
        itens = await admin.payouts()
        return next(
            (i.payout for i in itens if i.simbolo == simbolo and i.expiracao == expiracao), None
        )

    velas = GestorVelas(
        [a.simbolo for a in ATIVOS_V1], RepositorioCandlesPg(engine), RelogioSistema(), distribuidor
    )
    from sinais.diario.servico import ServicoDiario
    from sinais.ia_trader.feed_redis import FeedRedis
    from sinais.operacoes.payouts import payout_vigente
    from sinais.persistencia.repositorio_diario_pg import RepositorioDiarioPg
    from sinais.persistencia.repositorio_ia_pg import RepositorioAlertasPg, RepositorioIAPg
    from sinais.persistencia.repositorio_sinais_pg import RepositorioSinaisPg

    relogio = RelogioSistema()
    diario = ServicoDiario(
        RepositorioDiarioPg(engine),
        relogio,
        lambda simbolo: velas.preco_recente(simbolo, relogio.agora_ms()),
        payout_vigente(contas.repo, relogio),
        limitar=contas.contador.incrementar,
    )
    negocio = montar_negocio(engine, redis, contas)
    from sinais.telegram.montagem import montar_telegram_api

    return Servicos(
        negocio=negocio,
        telegram=montar_telegram_api(engine, redis),
        sinais=RepositorioSinaisPg(engine),
        diario=diario,
        distribuidor=distribuidor,
        velas=velas,
        livro=livro,
        derivativos=LeitorDerivativosPg(engine),
        tarefas=[
            ("velas", velas.executar),
            ("ticks", fonte_ticks(redis, velas, livro)),
            ("livro", fonte_livro(redis, livro, distribuidor)),
            ("negocios", fonte_negocios(livro, distribuidor)),
        ],
        contas=contas,
        admin=admin,
        mercado=mercado,
        aprender=ServicoAprender(RepositorioProgressoPg(engine), RelogioSistema()),
        treino=ServicoTreino(
            RepositorioTreinoPg(engine),
            mercado,
            LimitesHistoricoPg(engine),
            RelogioSistema(),
            payout=payout_exnova,
        ),
        analises=ArmazemAnalisesRedis(redis),
        alertas=RepositorioAlertasPg(engine),
        ia=RepositorioIAPg(engine),
        feed_ia=FeedRedis(redis),
        situacoes=ArmazemAnalisesRedis(redis, CHAVE_SITUACOES),
        campeao=campeao_do_registro(api.registro_modelos),
        cookie_seguro=api.cookie_seguro,
        ws_verificacao_s=api.ws_verificacao_s,
        origens_permitidas=api.origens_permitidas or (),
        proxies_confiaveis=api.proxies_confiaveis,
        documentacao=api.documentacao,
        fonte_eventos=fonte_redis(redis),
    )


def montar_negocio(engine: Any, redis: Any, contas: Any) -> Any:  # pragma: no cover - I/O
    """Cadastro, pagamentos (Mercado Pago, se configurado), LGPD e sondas de saúde."""
    from sinais.core.dominio import ATIVOS_V1
    from sinais.logs import obter_logger
    from sinais.negocio.cadastro import ServicoCadastro
    from sinais.negocio.config import carregar_configuracao_negocio
    from sinais.negocio.lgpd import ServicoLgpd, lgpd_do_diario
    from sinais.negocio.mercadopago import ClienteMercadoPago
    from sinais.negocio.pagamentos import ServicoPagamentos
    from sinais.negocio.servicos import ServicosNegocio
    from sinais.negocio.sondas import sondas_producao
    from sinais.persistencia.limites_redis import ContadorRedis
    from sinais.persistencia.repositorio_diario_pg import RepositorioDiarioPg
    from sinais.persistencia.repositorio_negocio_pg import RepositorioNegocioPg

    cfg = carregar_configuracao_negocio()
    repo = RepositorioNegocioPg(engine)
    cadastro = ServicoCadastro(repo, contas, cfg.email, ContadorRedis(redis), cfg.url_publica)
    mp = ClienteMercadoPago(cfg.mp_access_token, cfg.mp_api_url) if cfg.mp_access_token else None
    pagamentos = ServicoPagamentos(
        repo, contas, cadastro, mp, cfg.url_publica, cfg.mp_webhook_segredo
    )
    log = obter_logger(__name__)
    if mp is None:
        log.warning("negocio.pagamentos_desligados")
    if cfg.email is None:
        log.warning("negocio.cadastro_desligado")
    publicas, completas = sondas_producao(
        engine, redis, [a.simbolo for a in ATIVOS_V1], contas.relogio, cfg.backup_status
    )
    fontes, apagadores = lgpd_do_diario(RepositorioDiarioPg(engine))
    from sinais.persistencia.repositorio_telegram_pg import RepositorioTelegramPg
    from sinais.telegram.lgpd import lgpd_do_telegram

    fontes_tg, apagadores_tg = lgpd_do_telegram(RepositorioTelegramPg(engine))
    fontes, apagadores = [*fontes, *fontes_tg], [*apagadores, *apagadores_tg]
    return ServicosNegocio(
        repo=repo,
        cadastro=cadastro,
        pagamentos=pagamentos,
        lgpd=ServicoLgpd(repo, contas.repo, contas.relogio, fontes, apagadores),
        sondas_publicas=publicas,
        sondas=completas,
        versao=cfg.versao,
    )


def criar() -> Any:  # pragma: no cover - fábrica do uvicorn
    from sinais.api.app import criar_app

    return criar_app(montar_servicos())


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    uvicorn.run(
        "sinais.processos.api:criar",
        factory=True,
        host="0.0.0.0",  # noqa: S104 - dentro do contêiner; o Compose publica só em 127.0.0.1
        port=8000,
        proxy_headers=False,
        server_header=False,
        log_config=None,
    )
