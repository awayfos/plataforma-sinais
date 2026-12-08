"""Serviço do modo treino: sorteia uma janela histórica real, guarda a rodada e só revela o
futuro depois da resposta.

O cliente recebe apenas candles com abertura ``< corte`` (todos fechados no instante do corte).
Os candles depois do corte, o preço no vencimento e a análise da plataforma naquele instante só
saem em ``responder``, que vale uma vez por rodada (a segunda resposta é recusada). A análise usa
o mesmo código e a mesma janela do painel ao vivo (``montar_snapshot`` + ``montar_analise``) só
com dados até o corte: é exatamente o que o painel teria mostrado.
"""

from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Protocol

from sinais.api.esquemas import Analise
from sinais.core.dominio import TempoGrafico
from sinais.core.tempo import InstanteMs, Relogio
from sinais.dados.modelos import Candle, IntervaloColeta
from sinais.features.snapshot import JANELA_AO_VIVO_1M
from sinais.persistencia.consultas_mercado import ConsultasMercado
from sinais.persistencia.memoria import RepositorioCandlesMemoria
from sinais.treino.rodadas import (
    EXPIRACOES_TREINO,
    PAYOUT_PADRAO,
    DecisaoTreino,
    Estatisticas,
    ExpiracaoTreino,
    ResultadoTreino,
    TempoTreino,
    estatisticas,
    liquidar,
    vencimento,
    vencimentos,
)

_M = 60_000
CONTEXTO_CANDLES = 120
CONTEXTO_MINIMO = 60
CANDLES_DEPOIS = 3
TENTATIVAS_SORTEIO = 25


@dataclass(frozen=True, slots=True)
class Rodada:
    id: int
    usuario_id: int
    simbolo: str
    tg: TempoTreino
    corte_t: InstanteMs
    preco_entrada: Decimal
    criada_em: InstanteMs
    respondida_em: InstanteMs | None = None
    decisao: DecisaoTreino | None = None
    expiracao: ExpiracaoTreino | None = None
    vencimento_t: InstanteMs | None = None
    preco_vencimento: Decimal | None = None
    resultado: ResultadoTreino | None = None


@dataclass(frozen=True, slots=True)
class NovaRodada:
    usuario_id: int
    simbolo: str
    tg: TempoTreino
    corte_t: InstanteMs
    preco_entrada: Decimal
    criada_em: InstanteMs


@dataclass(frozen=True, slots=True)
class Resposta:
    respondida_em: InstanteMs
    decisao: DecisaoTreino
    expiracao: ExpiracaoTreino
    vencimento_t: InstanteMs
    preco_vencimento: Decimal | None
    resultado: ResultadoTreino


class RepositorioTreino(Protocol):
    async def criar(self, nova: NovaRodada) -> Rodada: ...

    async def obter(self, usuario_id: int, rodada_id: int) -> Rodada | None:
        """A rodada só existe para o próprio dono (de outro usuário: ``None``)."""
        ...

    async def responder(self, usuario_id: int, rodada_id: int, r: Resposta) -> Rodada | None:
        """Grava a resposta só se a rodada é do usuário e ainda não foi respondida (atômico)."""
        ...

    async def resultados(self, usuario_id: int) -> list[ResultadoTreino]:
        """Resultados das rodadas respondidas, em ordem de resposta."""
        ...


class RepositorioTreinoMemoria:
    def __init__(self) -> None:
        self._rodadas: dict[int, Rodada] = {}

    async def criar(self, nova: NovaRodada) -> Rodada:
        r = Rodada(
            len(self._rodadas) + 1,
            nova.usuario_id,
            nova.simbolo,
            nova.tg,
            nova.corte_t,
            nova.preco_entrada,
            nova.criada_em,
        )
        self._rodadas[r.id] = r
        return r

    async def obter(self, usuario_id: int, rodada_id: int) -> Rodada | None:
        r = self._rodadas.get(rodada_id)
        return r if r is not None and r.usuario_id == usuario_id else None

    async def responder(self, usuario_id: int, rodada_id: int, r: Resposta) -> Rodada | None:
        atual = await self.obter(usuario_id, rodada_id)
        if atual is None or atual.respondida_em is not None:
            return None
        nova = replace(
            atual,
            respondida_em=r.respondida_em,
            decisao=r.decisao,
            expiracao=r.expiracao,
            vencimento_t=r.vencimento_t,
            preco_vencimento=r.preco_vencimento,
            resultado=r.resultado,
        )
        self._rodadas[rodada_id] = nova
        return nova

    async def resultados(self, usuario_id: int) -> list[ResultadoTreino]:
        feitas = [
            r
            for r in self._rodadas.values()
            if r.usuario_id == usuario_id and r.resultado is not None
        ]
        feitas.sort(key=lambda r: (r.respondida_em or 0, r.id))
        return [r.resultado for r in feitas if r.resultado is not None]


class LimitesHistorico(Protocol):
    async def limites(self, simbolo: str) -> tuple[InstanteMs, InstanteMs] | None:
        """(abertura do primeiro, abertura do último) candle de 1m gravado do símbolo."""
        ...


class LimitesMemoria:
    def __init__(self, repo: RepositorioCandlesMemoria) -> None:
        self._repo = repo

    async def limites(self, simbolo: str) -> tuple[InstanteMs, InstanteMs] | None:
        lista = await self._repo.listar(simbolo, IntervaloColeta.M1, 0, 2**62)
        return (lista[0].abertura, lista[-1].abertura) if lista else None


class HistoricoInsuficiente(Exception):
    pass


class RodadaInexistente(Exception):
    pass


class RodadaRespondida(Exception):
    pass


type BuscaPayout = Callable[[str, ExpiracaoTreino], Awaitable[float | None]]


async def _sem_payout(simbolo: str, expiracao: ExpiracaoTreino) -> float | None:
    return None


@dataclass(frozen=True, slots=True)
class RodadaAberta:
    rodada: Rodada
    candles: list[Candle]
    vencimentos: dict[ExpiracaoTreino, InstanteMs]


@dataclass(frozen=True, slots=True)
class Revelacao:
    rodada: Rodada
    contexto: list[Candle]
    futuro: list[Candle]
    # Preço no vencimento de cada expiração (para mostrar o que teria acontecido).
    finais: dict[ExpiracaoTreino, Decimal | None]
    analise: Analise | None
    estatisticas: Estatisticas


def _analise(simbolo: str, velas: list[Candle]) -> Analise | None:
    """O mesmo cálculo do motor de análise ao vivo (``MotorAnalise.calcular``)."""
    from sinais.analise.quadro import para_quadro
    from sinais.api.esquemas import decimal_texto
    from sinais.features.snapshot import montar_snapshot
    from sinais.processos.motor_analise import montar_analise

    if not velas:
        return None
    snapshot = montar_snapshot(para_quadro(velas))
    return montar_analise(simbolo, snapshot, decimal_texto(velas[-1].fechamento))


class ServicoTreino:
    def __init__(
        self,
        repo: RepositorioTreino,
        mercado: ConsultasMercado,
        limites: LimitesHistorico,
        relogio: Relogio,
        aleatorio: random.Random | None = None,
        payout: BuscaPayout = _sem_payout,
        janela_analise: int = JANELA_AO_VIVO_1M,
    ) -> None:
        self._repo = repo
        self._mercado = mercado
        self._limites = limites
        self._relogio = relogio
        self._aleatorio = aleatorio or random.SystemRandom()
        self._payout = payout
        self._janela = janela_analise

    async def _candles(
        self, simbolo: str, tg: TempoGrafico, ate: InstanteMs, n: int, agora: InstanteMs
    ) -> list[Candle]:
        velas = await self._mercado.candles(simbolo, tg, ate, n, agora)
        return [v.candle for v in velas]

    async def _minutos(self, simbolo: str, de: InstanteMs, ate: InstanteMs) -> dict[int, Candle]:
        """Candles de 1m com abertura em ``[de, ate)``, por abertura."""
        n = max(1, (ate - de) // _M)
        lista = await self._candles(simbolo, TempoGrafico.M1, ate, n, ate)
        return {c.abertura: c for c in lista if c.abertura >= de}

    async def nova_rodada(self, usuario_id: int, simbolo: str, tg: TempoTreino) -> RodadaAberta:
        tempo = TempoGrafico(tg)
        lim = await self._limites.limites(simbolo)
        if lim is None:
            raise HistoricoInsuficiente(simbolo)
        primeiro, ultimo = lim
        maior_venc = 45 * _M  # 30 min alinhado ao relógio com prazo de compra: no máximo ~40 min
        minimo = primeiro + CONTEXTO_CANDLES * tempo.duracao_ms
        maximo = ultimo + _M - maior_venc - CANDLES_DEPOIS * tempo.duracao_ms
        if maximo <= minimo:
            raise HistoricoInsuficiente(simbolo)
        for _ in range(TENTATIVAS_SORTEIO):
            bruto = self._aleatorio.randrange(minimo, maximo)
            corte = bruto - bruto % tempo.duracao_ms
            contexto = await self._candles(simbolo, tempo, corte, CONTEXTO_CANDLES, corte)
            if len(contexto) < CONTEXTO_MINIMO or contexto[-1].abertura != corte - tempo.duracao_ms:
                continue
            vencs = vencimentos(corte)
            minutos = await self._minutos(simbolo, corte - _M, max(vencs.values()))
            if corte - _M not in minutos or any(v - _M not in minutos for v in vencs.values()):
                continue
            rodada = await self._repo.criar(
                NovaRodada(
                    usuario_id,
                    simbolo,
                    tg,
                    corte,
                    minutos[corte - _M].fechamento,
                    self._relogio.agora_ms(),
                )
            )
            return RodadaAberta(rodada, contexto, vencs)
        raise HistoricoInsuficiente(simbolo)

    async def responder(
        self,
        usuario_id: int,
        rodada_id: int,
        decisao: DecisaoTreino,
        expiracao: ExpiracaoTreino,
    ) -> Revelacao:
        rodada = await self._repo.obter(usuario_id, rodada_id)
        if rodada is None:
            raise RodadaInexistente(rodada_id)
        if rodada.respondida_em is not None:
            raise RodadaRespondida(rodada_id)
        corte = rodada.corte_t
        vencs = vencimentos(corte)
        minutos = await self._minutos(rodada.simbolo, corte, max(vencs.values()))
        finais: dict[ExpiracaoTreino, Decimal | None] = {
            e: (minutos[v - _M].fechamento if v - _M in minutos else None) for e, v in vencs.items()
        }
        venc = vencimento(expiracao, corte)
        resposta = Resposta(
            self._relogio.agora_ms(),
            decisao,
            expiracao,
            venc,
            finais[expiracao],
            liquidar(decisao, rodada.preco_entrada, finais[expiracao]),
        )
        gravada = await self._repo.responder(usuario_id, rodada_id, resposta)
        if gravada is None:  # outra requisição respondeu primeiro
            raise RodadaRespondida(rodada_id)
        tempo = TempoGrafico(rodada.tg)
        fim = max(vencs.values()) + CANDLES_DEPOIS * tempo.duracao_ms
        fim -= fim % tempo.duracao_ms
        n = (fim - corte) // tempo.duracao_ms + 1
        futuro = [
            c
            for c in await self._candles(rodada.simbolo, tempo, fim, n, fim)
            if c.abertura >= corte
        ]
        contexto = await self._candles(rodada.simbolo, tempo, corte, CONTEXTO_CANDLES, corte)
        janela = await self._candles(rodada.simbolo, TempoGrafico.M1, corte, self._janela, corte)
        analise = await asyncio.to_thread(_analise, rodada.simbolo, janela)
        return Revelacao(
            gravada, contexto, futuro, finais, analise, await self.estatisticas(usuario_id)
        )

    async def simbolo_da_rodada(self, usuario_id: int, rodada_id: int) -> str:
        rodada = await self._repo.obter(usuario_id, rodada_id)
        if rodada is None:
            raise RodadaInexistente(rodada_id)
        return rodada.simbolo

    async def payout_referencia(self) -> float:
        p = await self._payout("BTCUSDT", "15m")
        return p if p is not None and 0 < p <= 1 else PAYOUT_PADRAO

    async def estatisticas(self, usuario_id: int) -> Estatisticas:
        return estatisticas(await self._repo.resultados(usuario_id), await self.payout_referencia())


__all__ = ["EXPIRACOES_TREINO"]
