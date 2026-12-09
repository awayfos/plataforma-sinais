"""Processo do motor de sinais ao vivo (modo sombra).

Consome ``candle.fechado`` (grupo ``motor_sinais``), mantém a janela de 1m de cada ativo (o banco
é a fonte da verdade, como no ``motor_analise``) e, a cada minuto novo **recente**, roda as
estratégias e grava os candidatos em ``sinais_ao_vivo``. Minutos antigos (fila acumulada depois
de uma parada) só atualizam a janela: decisão atrasada não é sinal ao vivo.

Execução: ``python -m sinais.processos.motor_sinais``.
"""

from __future__ import annotations

import asyncio
import os
import signal
from collections import deque
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any

from sinais.core.tempo import Relogio
from sinais.dados.modelos import Candle, IntervaloColeta
from sinais.eventos.contratos import STREAM_CANDLE_FECHADO
from sinais.logs import obter_logger
from sinais.operacoes.estrategias import BuscaCampeao
from sinais.operacoes.modelos import SinalRegistrado
from sinais.operacoes.motor import MotorSinais
from sinais.persistencia.repositorio import RepositorioCandles

_log = obter_logger(__name__)
_M = 60_000
GRUPO = "motor_sinais"
JANELA_MIN = 1440
ATRASO_MAXIMO_MS = 45_000  # decisão mais velha que isto não vira sinal


def aprovada_pelo_registro(campeao: BuscaCampeao) -> Any:
    """Só o campeão aprovado do registro (``modelo_v2:<versão>``) pode ser público. Situações e
    qualquer outra estratégia ficam em sombra até uma aprovação registrada."""

    def aprovada(estrategia: str, simbolo: str, expiracao: str) -> bool:
        if not estrategia.startswith("modelo_v2:"):
            return False
        return campeao(simbolo, expiracao) == estrategia.removeprefix("modelo_v2:")

    return aprovada


class ConsumidorSinais:
    def __init__(
        self,
        simbolos: Sequence[str],
        candles: RepositorioCandles,
        motor: MotorSinais,
        relogio: Relogio,
        janela_min: int = JANELA_MIN,
        sombra: Callable[[str, Sequence[Candle]], Awaitable[object]] | None = None,
    ) -> None:
        self._sombra = sombra
        self._sombras: set[asyncio.Task[None]] = set()
        self._candles = candles
        self._motor = motor
        self._relogio = relogio
        self._janela_min = janela_min
        self._janelas: dict[str, deque[Candle]] = {s: deque(maxlen=janela_min) for s in simbolos}

    async def carregar(self) -> None:
        agora = self._relogio.agora_ms()
        fim = agora - agora % _M
        for simbolo, janela in self._janelas.items():
            janela.clear()
            janela.extend(
                await self._candles.listar(
                    simbolo, IntervaloColeta.M1, fim - self._janela_min * _M, fim
                )
            )

    def _lancar_sombra(self, simbolo: str, velas: Sequence[Candle]) -> None:
        """Estratégias só de sombra (T1–T3) esperam fontes ao vivo: rodam numa tarefa à parte,
        depois do sinal público, para que uma fonte lenta ou fora do ar nunca atrase o campeão."""
        sombra = self._sombra
        if sombra is None:
            return

        async def rodar(copia: list[Candle]) -> None:
            try:
                await sombra(simbolo, copia)
            except asyncio.CancelledError:
                raise
            except Exception as erro:
                _log.error(
                    "motor_sinais.sombra_falhou",
                    extra={"campos": {"simbolo": simbolo, "erro": repr(erro)}},
                )

        tarefa = asyncio.create_task(rodar(list(velas)))
        self._sombras.add(tarefa)
        tarefa.add_done_callback(self._sombras.discard)

    async def aguardar_sombras(self) -> None:
        if self._sombras:
            await asyncio.gather(*self._sombras, return_exceptions=True)

    def cancelar_sombras(self) -> None:
        for t in list(self._sombras):
            t.cancel()

    async def processar(self, eventos: Sequence[Mapping[str, str]]) -> list[SinalRegistrado]:
        alvo: dict[str, int] = {}
        for ev in eventos:
            try:
                if ev.get("intervalo_ms") != str(_M) or ev["simbolo"] not in self._janelas:
                    continue
                abertura = int(ev["abertura"])
            except (KeyError, ValueError):
                continue
            alvo[ev["simbolo"]] = max(abertura, alvo.get(ev["simbolo"], abertura))
        gravados: list[SinalRegistrado] = []
        for simbolo, abertura in alvo.items():
            janela = self._janelas[simbolo]
            if janela and abertura <= janela[-1].abertura:
                continue
            inicio = janela[-1].abertura + _M if janela else abertura - self._janela_min * _M
            novos = await self._candles.listar(simbolo, IntervaloColeta.M1, inicio, abertura + _M)
            velas = [*janela, *novos][-self._janela_min :]
            if (
                velas
                and velas[-1].abertura == abertura
                and (self._relogio.agora_ms() - (abertura + _M) <= ATRASO_MAXIMO_MS)
            ):
                gravados.extend(await self._motor.processar(simbolo, velas))
                self._lancar_sombra(simbolo, velas)  # DEPOIS do público, sem esperá-lo
            # Só depois do processamento: uma falha deixa a janela como estava e a nova
            # tentativa do mesmo evento recalcula o minuto.
            janela.extend(novos)
        return gravados


async def principal() -> None:  # pragma: no cover - ligação de I/O
    from redis.asyncio import Redis
    from redis.exceptions import ResponseError
    from sqlalchemy.ext.asyncio import create_async_engine

    from sinais.api.sinais_ao_vivo import campeao_do_registro
    from sinais.core.config import carregar_configuracao
    from sinais.core.dominio import ATIVOS_V1
    from sinais.core.tempo import RelogioSistema
    from sinais.logs import configurar_logs
    from sinais.operacoes.estrategias import estrategias_padrao
    from sinais.persistencia.repositorio_pg import RepositorioCandlesPg
    from sinais.persistencia.repositorio_sinais_pg import RepositorioSinaisPg
    from sinais.persistencia.url import url_async
    from sinais.processos.motor_analise import nome_consumidor

    cfg = carregar_configuracao()
    configurar_logs(cfg.nivel_log)
    engine = create_async_engine(url_async(cfg.database_url.get_secret_value()))
    redis = Redis.from_url(cfg.redis_url.get_secret_value(), decode_responses=True)
    parar = asyncio.Event()
    laco = asyncio.get_running_loop()
    for s in (signal.SIGTERM, signal.SIGINT):
        laco.add_signal_handler(s, parar.set)
    try:
        await redis.xgroup_create(STREAM_CANDLE_FECHADO, GRUPO, id="$", mkstream=True)
    except ResponseError as erro:
        if "BUSYGROUP" not in str(erro):
            raise
    campeao = campeao_do_registro(os.environ.get("SINAIS_REGISTRO_MODELOS", "/app/registro"))
    relogio = RelogioSistema()
    from sinais.modelos.registro import Registro
    from sinais.persistencia.repositorio_futuros_pg import RepositorioFuturosPg
    from sinais.vantagem.fontes_vivas import ProvedorFontesBanco
    from sinais.vantagem.vivo import ATIVO as ATIVO_VANTAGEM
    from sinais.vantagem.vivo import EstrategiaVantagem

    # T1–T3 (Fase 6d) só em sombra, agora com 1 s e derivativos ao vivo (Fase 18). Sem alguma
    # fonte do minuto, ``obter`` devolve None e a estratégia não emite.
    repo_candles = RepositorioCandlesPg(engine)
    fontes = ProvedorFontesBanco(repo_candles, RepositorioFuturosPg(engine), relogio)
    vantagem = EstrategiaVantagem(
        Registro(os.environ.get("SINAIS_REGISTRO_MODELOS", "/app/registro")), fontes
    )
    repo_sinais = RepositorioSinaisPg(engine)
    motor = MotorSinais(estrategias_padrao(campeao), repo_sinais, aprovada_pelo_registro(campeao))
    motor_sombra = MotorSinais([vantagem], repo_sinais, aprovada_pelo_registro(campeao))

    async def sombra(simbolo: str, velas: Sequence[Candle]) -> None:
        if simbolo != ATIVO_VANTAGEM:
            return
        await fontes.preparar(simbolo, velas)
        await motor_sombra.processar(simbolo, velas)

    consumidor = ConsumidorSinais(
        [a.simbolo for a in ATIVOS_V1],
        repo_candles,
        motor,
        relogio,
        sombra=sombra,
    )
    await consumidor.carregar()
    nome = nome_consumidor(os.environ)
    _log.info("motor_sinais.iniciado", extra={"campos": {"consumidor": nome}})
    reler_pendentes = True  # na subida e depois de uma falha: os entregues e não confirmados
    while not parar.is_set():
        try:
            desde = "0" if reler_pendentes else ">"
            resposta = await redis.xreadgroup(
                GRUPO, nome, {STREAM_CANDLE_FECHADO: desde}, count=500, block=2000
            )
            entradas = [(i, c) for _, lista in resposta or [] for i, c in lista if c]
            reler_pendentes = False
            if entradas:
                gravados = await consumidor.processar([c for _, c in entradas])
                # ACK só depois do processamento com sucesso.
                await redis.xack(STREAM_CANDLE_FECHADO, GRUPO, *[i for i, _ in entradas])
                if gravados:
                    _log.info("motor_sinais.gravados", extra={"campos": {"n": len(gravados)}})
        except Exception as erro:
            reler_pendentes = True
            _log.error("motor_sinais.laco_falhou", extra={"campos": {"erro": repr(erro)}})
            await asyncio.sleep(1)
    consumidor.cancelar_sombras()
    await redis.aclose()
    await engine.dispose()


if __name__ == "__main__":  # pragma: no cover
    asyncio.run(principal())
