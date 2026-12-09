"""Coletor dos derivativos USD-M ao vivo (Fase 18): mark price 1 s, liquidações, velas de 1m dos
futuros e do índice de prêmio, funding, OI (1 min) e razões de 5 min (``futures/data``).

- WebSocket (``@markPrice@1s`` e ``@forceOrder``) pelo mesmo ``ConsumidorStreams`` do coletor
  spot (reconexão com backoff, renovação antes de 24 h). Liquidações e mark price são **só ao
  vivo**: o que passa sem conexão não existe para recuperar.
- REST com preenchimento de lacuna: velas, prêmio, funding e métricas são relidos do último
  instante gravado até agora, em toda reconexão e a cada ciclo. Só entram velas **fechadas**.
- Inserção idempotente: repetir uma janela nunca altera o que já foi gravado.

Execução: ``python -m sinais.processos.coletor_futuros``.
"""

from __future__ import annotations

import asyncio
import signal
from collections.abc import Awaitable, Callable, Sequence
from typing import Protocol

from sinais.core.tempo import InstanteMs, Relogio
from sinais.dados.futuros import (
    ErroFuturos,
    Funding,
    Liquidacao,
    MarkPrice,
    Metrica,
    OiInstantaneo,
    VelaFuturos,
    de_force_order_ws,
    de_mark_price_ws,
    so_fechadas,
)
from sinais.dados.provedores.erros import ErroLimiteTaxa
from sinais.logs import obter_logger
from sinais.persistencia.repositorio_futuros import RepositorioFuturos

_log = obter_logger(__name__)
M = 60_000
CINCO_MIN = 5 * M
DIA_MS = 86_400_000
HISTORICO_VELAS_MS = 3 * DIA_MS  # cobre a janela de 1440 min + folga do fs-3
HISTORICO_FUNDING_MS = 3 * DIA_MS
HISTORICO_METRICAS_MS = 3 * DIA_MS
RETENCAO_METRICAS_MS = 29 * DIA_MS  # a API de futures/data guarda só os últimos 30 dias
PAGINA_METRICAS = 500  # teto de linhas por chamada (≈ 41,6 h de janelas de 5 min)
MAX_MARKS = 20_000  # buffer se o banco cair (≈ 2,8 h de 2 ativos a 1 s); o mais antigo sai
MAX_LIQUIDACOES = 5_000
ATRASO_CICLO_MS = 3_000  # espera depois da virada do minuto: a Binance fecha a vela
LOTE_MARK = 2.0  # s entre gravações do mark price em lote
type Dormir = Callable[[float], Awaitable[None]]


class FonteFuturos(Protocol):
    async def klines(
        self, simbolo: str, inicio: InstanteMs, fim: InstanteMs
    ) -> list[VelaFuturos]: ...
    async def premio(
        self, simbolo: str, inicio: InstanteMs, fim: InstanteMs
    ) -> list[VelaFuturos]: ...
    async def funding(self, simbolo: str, inicio: InstanteMs) -> list[Funding]: ...
    async def oi_instantaneo(self, simbolo: str) -> OiInstantaneo: ...
    async def metricas(
        self,
        simbolo: str,
        observado_em: InstanteMs,
        limite: int = 12,
        inicio: InstanteMs | None = None,
        fim: InstanteMs | None = None,
    ) -> list[Metrica]: ...


def nomes_streams_futuros(simbolos: Sequence[str]) -> list[str]:
    return [f"{s.lower()}@{tipo}" for s in simbolos for tipo in ("markPrice@1s", "forceOrder")]


class ColetorFuturos:
    def __init__(
        self,
        simbolos: Sequence[str],
        fonte: FonteFuturos,
        repo: RepositorioFuturos,
        relogio: Relogio,
    ) -> None:
        self._simbolos = list(simbolos)
        self._fonte = fonte
        self._repo = repo
        self._relogio = relogio
        self._marks: list[MarkPrice] = []
        self._liquidacoes: list[Liquidacao] = []
        self._ultimo_lote_ms = 0
        self.descartadas = 0

    # --- WebSocket -------------------------------------------------------------------------
    async def ao_mensagem(self, texto: str) -> None:
        """Nunca levanta por falha de banco: o WebSocket continua e o que não gravou fica no
        buffer para a próxima tentativa (com teto; o mais antigo sai)."""
        try:
            if '"forceOrder"' in texto:
                liq = de_force_order_ws(texto)
                if liq is not None and liq.simbolo in self._simbolos:
                    self._liquidacoes.append(liq)
                    del self._liquidacoes[:-MAX_LIQUIDACOES]
                    await self._gravar_liquidacoes()
                return
            mark = de_mark_price_ws(texto)
        except ErroFuturos as erro:
            self.descartadas += 1
            _log.error("futuros.mensagem_invalida", extra={"campos": {"erro": str(erro)}})
            return
        if mark is None or mark.simbolo not in self._simbolos:
            return
        self._marks.append(mark)
        del self._marks[:-MAX_MARKS]
        if self._relogio.agora_ms() - self._ultimo_lote_ms >= LOTE_MARK * 1000:
            await self.gravar_marks()

    async def _gravar_liquidacoes(self) -> None:
        lote, self._liquidacoes = self._liquidacoes, []
        try:
            await self._repo.inserir("liquidacoes", lote)
        except asyncio.CancelledError:
            raise
        except Exception as erro:
            self._liquidacoes = lote + self._liquidacoes
            _log.error(
                "futuros.gravacao_falhou",
                extra={
                    "campos": {"tipo": "liquidacoes", "erro": repr(erro), "pendentes": len(lote)}
                },
            )

    async def gravar_marks(self) -> None:
        """Grava o lote de mark price; em falha registra e mantém o lote (nunca levanta)."""
        lote, self._marks = self._marks, []
        self._ultimo_lote_ms = self._relogio.agora_ms()
        if not lote:
            return
        try:
            await self._repo.inserir("mark", lote)
        except asyncio.CancelledError:
            raise
        except Exception as erro:
            self._marks = (lote + self._marks)[-MAX_MARKS:]
            _log.error(
                "futuros.gravacao_falhou",
                extra={"campos": {"tipo": "mark", "erro": repr(erro), "pendentes": len(lote)}},
            )
        if self._liquidacoes:
            await self._gravar_liquidacoes()

    async def ao_reconectar(self) -> None:
        """Preenche pelo REST o que fechou enquanto não havia conexão (mark e liquidações não).
        Falha do REST (451, 429, rede) é registrada e NÃO impede o stream; o ciclo refaz."""
        for passo in (self.sincronizar_velas, self.sincronizar_funding, self.sincronizar_metricas):
            try:
                await passo()
            except asyncio.CancelledError:
                raise
            except Exception as erro:
                _log.error(
                    "futuros.ressincronizacao_falhou",
                    extra={"campos": {"passo": passo.__name__, "erro": repr(erro)}},
                )

    # --- REST ------------------------------------------------------------------------------
    async def _preencher_velas(self, tipo: str, simbolo: str) -> int:
        agora = self._relogio.agora_ms()
        fim = agora - agora % M  # só até a vela que acabou de fechar
        ultimo = await self._repo.ultimo_instante(tipo, simbolo)  # type: ignore[arg-type]
        inicio = ultimo + M if ultimo is not None else fim - HISTORICO_VELAS_MS
        buscar = self._fonte.klines if tipo == "klines" else self._fonte.premio
        novos = 0
        while inicio < fim:
            velas = so_fechadas(await buscar(simbolo, inicio, fim), agora)
            if not velas:
                break
            novos += await self._repo.inserir(tipo, velas)  # type: ignore[arg-type]
            proximo = velas[-1].abertura + M
            if proximo <= inicio:
                break
            inicio = proximo
        return novos

    async def sincronizar_velas(self) -> None:
        for simbolo in self._simbolos:
            for tipo in ("klines", "premio"):
                await self._preencher_velas(tipo, simbolo)

    async def sincronizar_funding(self) -> None:
        for simbolo in self._simbolos:
            agora = self._relogio.agora_ms()
            ultimo = await self._repo.ultimo_instante("funding", simbolo)
            inicio = ultimo + 1 if ultimo is not None else agora - HISTORICO_FUNDING_MS
            liquidados = [
                f for f in await self._fonte.funding(simbolo, inicio) if f.calc_time <= agora
            ]
            if liquidados:
                await self._repo.inserir("funding", liquidados)

    async def sincronizar_metricas(self) -> None:
        """Do último carimbo gravado até agora, em páginas de ``PAGINA_METRICAS`` janelas, sem
        passar do que a API ainda guarda (29 dias). Primeira vez: os últimos 3 dias."""
        for simbolo in self._simbolos:
            agora = self._relogio.agora_ms()
            ultimo = await self._repo.ultimo_instante("metricas", simbolo)
            base = ultimo + CINCO_MIN if ultimo is not None else agora - HISTORICO_METRICAS_MS
            inicio = max(base, agora - RETENCAO_METRICAS_MS)
            while inicio < agora:
                fim = min(
                    inicio + (PAGINA_METRICAS - 1) * CINCO_MIN, agora
                )  # extremos inclusos: ≤ 500
                linhas = await self._fonte.metricas(simbolo, agora, PAGINA_METRICAS, inicio, fim)
                novas = [m for m in linhas if inicio <= m.carimbo <= fim]
                if novas:
                    await self._repo.inserir("metricas", novas)
                inicio = fim + 1  # avança pelo tempo, não pelos dados (pode haver buracos)

    async def coletar_oi(self) -> None:
        for simbolo in self._simbolos:
            await self._repo.inserir("oi", [await self._fonte.oi_instantaneo(simbolo)])

    async def ciclo(self, minuto_ms: InstanteMs) -> None:
        """Um ciclo por minuto: velas e OI sempre; funding e métricas a cada 5 min."""
        await self.sincronizar_velas()
        await self.coletar_oi()
        if (minuto_ms // M) % 5 == 0:
            await self.sincronizar_metricas()
            await self.sincronizar_funding()


async def laco_ciclos(
    coletor: ColetorFuturos,
    relogio: Relogio,
    parar: asyncio.Event,
    dormir: Dormir = asyncio.sleep,
) -> None:  # pragma: no cover - laço de I/O; a lógica do ciclo é testada
    """Acorda 3 s depois de cada virada de minuto. Falha de um ciclo é registrada e o seguinte
    recompõe (as leituras vão do último instante gravado); bloqueio 418 espera o tempo pedido."""
    while not parar.is_set():
        agora = relogio.agora_ms()
        proximo = agora - agora % M + M
        await dormir((proximo + ATRASO_CICLO_MS - agora) / 1000)
        try:
            await coletor.ciclo(proximo)
        except asyncio.CancelledError:
            raise
        except ErroLimiteTaxa as erro:
            _log.error("futuros.bloqueio", extra={"campos": {"espera_s": erro.espera_s}})
            await dormir(erro.espera_s)
        except Exception as erro:
            _log.error("futuros.ciclo_falhou", extra={"campos": {"erro": repr(erro)}})


async def principal() -> None:  # pragma: no cover - ligação de I/O
    import httpx
    from sqlalchemy.ext.asyncio import create_async_engine

    from sinais.core.config import carregar_configuracao
    from sinais.core.dominio import ATIVOS_V1
    from sinais.core.tempo import RelogioSistema
    from sinais.dados.provedores.binance.rest_futuros import ClienteRestFuturos
    from sinais.dados.provedores.binance.streams import (
        ConsumidorStreams,
        conector_websockets,
        url_combinada,
    )
    from sinais.logs import configurar_logs
    from sinais.persistencia.repositorio_futuros_pg import RepositorioFuturosPg
    from sinais.persistencia.url import url_async

    cfg = carregar_configuracao()
    configurar_logs(cfg.nivel_log)
    simbolos = [a.simbolo_provedor for a in ATIVOS_V1]
    engine = create_async_engine(url_async(cfg.database_url.get_secret_value()))
    parar = asyncio.Event()
    laco = asyncio.get_running_loop()
    for sinal in (signal.SIGTERM, signal.SIGINT):
        laco.add_signal_handler(sinal, parar.set)
    relogio = RelogioSistema()
    async with httpx.AsyncClient() as http:
        coletor = ColetorFuturos(
            simbolos,
            ClienteRestFuturos(cfg.binance_futuros_rest_url, http),
            RepositorioFuturosPg(engine),
            relogio,
        )
        _log.info("futuros.iniciando", extra={"campos": {"simbolos": simbolos}})
        url = url_combinada(cfg.binance_futuros_ws_url, nomes_streams_futuros(simbolos))
        ws = ConsumidorStreams(
            url, conector_websockets, relogio, coletor.ao_mensagem, coletor.ao_reconectar
        ).executar(parar)
        await asyncio.gather(ws, laco_ciclos(coletor, relogio, parar))
    await coletor.gravar_marks()
    await engine.dispose()
    _log.info("futuros.encerrado")


if __name__ == "__main__":  # pragma: no cover
    asyncio.run(principal())
