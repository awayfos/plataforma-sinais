"""Orquestração do trader mental: pensa a cada ``analise.atualizada``, abre operações de papel (em
sombra, liquidadas pelo liquidador existente) e aprende só depois da liquidação."""

from __future__ import annotations

import json
from collections import deque
from collections.abc import Awaitable, Callable, Sequence
from decimal import Decimal
from typing import Any, Protocol

from sinais.api.esquemas import Analise, SituacoesAgora
from sinais.core.dominio import Direcao
from sinais.dados.negocios import ErroNegocio, de_payload
from sinais.ia_trader.aprendizado import aprender
from sinais.ia_trader.armazem import RepositorioIA
from sinais.ia_trader.estatisticas import OperacaoIA
from sinais.ia_trader.pesos import Pesos, limiar_por_frequencia
from sinais.ia_trader.trader import ESTRATEGIA, Pensamento, TraderMental
from sinais.logs import obter_logger
from sinais.operacoes.modelos import SOMBRA, NovoSinal
from sinais.operacoes.repositorio import RepositorioSinais

ALVO_OPERACOES_POR_DIA = 36  # regra de frequência do limiar (nunca de acerto)
REAJUSTE_LIMIAR_MS = 3_600_000
JANELA_SCORES = 1440
_M = 60_000

_log = obter_logger(__name__)
ATRASO_MAXIMO_MS = 5_000  # evento mais velho que isto (backlog) é descartado e confirmado


class Feed(Protocol):
    async def publicar(self, pensamento: dict[str, Any]) -> None: ...


class LeitorFeed(Protocol):
    async def recentes(self, n: int, simbolo: str | None = None) -> list[dict[str, Any]]: ...


class FeedMemoria:
    def __init__(self, maximo: int = 2000) -> None:
        self.itens: deque[dict[str, Any]] = deque(maxlen=maximo)

    async def publicar(self, pensamento: dict[str, Any]) -> None:
        self.itens.append(pensamento)

    async def recentes(self, n: int, simbolo: str | None = None) -> list[dict[str, Any]]:
        todos = [p for p in reversed(self.itens) if simbolo in (None, p["simbolo"])]
        return todos[:n]


def pensamento_dict(p: Pensamento) -> dict[str, Any]:
    return {
        "t": p.t, "simbolo": p.simbolo, "decisao": p.decisao, "direcao": p.direcao,
        "pontuacao": p.pontuacao, "limiar": p.limiar, "pesos_versao": p.pesos_versao,
        "contexto": p.contexto, "razoes": list(p.razoes), "texto": p.texto,
    }  # fmt: skip


type Agora = Callable[[], int]
type Ticks = Callable[
    [str], Awaitable[Sequence[str]]
]  # payloads de ticks.recentes, antigos → novos


class ServicoIATrader:
    def __init__(
        self,
        repo: RepositorioIA,
        sinais: RepositorioSinais,
        feed: Feed,
        agora: Agora,
        ticks: Ticks | None = None,
    ) -> None:
        self._repo, self._sinais, self._feed, self._agora, self._ticks = (
            repo,
            sinais,
            feed,
            agora,
            ticks,
        )
        self._trader = TraderMental(Pesos.inicial())
        self._modulos: dict[str, deque[float]] = {}
        self._ultimo_reajuste = 0

    async def iniciar(self) -> None:
        atual = await self._repo.pesos_atuais()
        if atual is None:
            atual = Pesos.inicial()
            await self._repo.salvar_pesos(atual)
        self._trader.pesos = atual

    async def processar(self, campos: dict[str, str]) -> Pensamento | None:
        """Um ``analise.atualizada``. Devolve o pensamento (ou ``None`` se o evento é ruim)."""
        try:
            analise = Analise.model_validate_json(campos["analise"])
            situacoes = (
                SituacoesAgora.model_validate_json(campos["situacoes"])
                if "situacoes" in campos
                else None
            )
        except (KeyError, ValueError):
            return None
        decisao_t = analise.t + _M
        atraso = self._agora() - decisao_t
        if atraso > ATRASO_MAXIMO_MS:  # backlog após reinício: pensar agora seria olhar o futuro
            _log.warning(
                "ia_trader.evento_atrasado",
                extra={"campos": {"simbolo": analise.simbolo, "atraso_ms": atraso}},
            )
            return None
        sombra = await self._sombra_ativa(analise.simbolo, decisao_t)
        pens, ordens = self._trader.avaliar(
            analise.simbolo, decisao_t, Decimal(analise.preco), analise, situacoes, sombra
        )
        self._modulos.setdefault(analise.simbolo, deque(maxlen=JANELA_SCORES)).append(
            abs(pens.pontuacao)
        )
        await self._feed.publicar(pensamento_dict(pens))
        for o in ordens:
            novo = NovoSinal(
                estrategia=ESTRATEGIA, simbolo=analise.simbolo, direcao=o.direcao,
                expiracao=o.expiracao, decisao_t=o.decisao_t, janela_ate=o.janela_ate,
                preco_referencia=o.preco_referencia, tolerancia=None,
                vencimento_t=o.vencimento_t, modo=SOMBRA, entrada_t=o.entrada_t,
            )  # fmt: skip
            r = await self._sinais.inserir(novo)
            if r is None:  # já há uma operação de papel aberta neste ativo × expiração
                continue
            await self._repo.registrar(
                OperacaoIA(
                    id=r.id, simbolo=r.simbolo, direcao=1 if r.direcao is Direcao.COMPRA else -1,
                    expiracao=o.expiracao,
                    razoes=[
                        {k: d[k] for k in ("id", "texto", "sinal", "forca", "peso", "contribuicao")}
                        for d in pens.razoes
                    ],
                    pontuacao=pens.pontuacao, p_prevista=o.p_prevista,
                    pesos_versao=pens.pesos_versao, resultado=None, texto=pens.texto,
                    decisao_t=o.decisao_t, entrada_t=o.entrada_t, vencimento_t=o.vencimento_t,
                    preco_referencia=str(o.preco_referencia),
                )
            )  # fmt: skip
        return pens

    async def _sombra_ativa(self, simbolo: str, decisao_t: int) -> list[tuple[str, int]]:
        lista = await self._sinais.listar(
            SOMBRA, [simbolo], decisao_t - 15 * _M, decisao_t + 1, 200
        )
        return [
            (s.estrategia, 1 if s.direcao is Direcao.COMPRA else -1)
            for s in lista
            if s.resultado is None and s.estrategia != ESTRATEGIA and s.vencimento_t > decisao_t
        ]

    async def ciclo(self) -> None:
        """Rotina periódica: preço de entrada pelo tick, resultados do liquidador, aprendizado e
        reajuste horário do limiar."""
        agora = self._agora()
        abertas = await self._repo.abertas()
        if abertas:
            desde = min(o.decisao_t for o in abertas) - _M
            por_id = {s.id: s for s in await self._sinais.listar(SOMBRA, None, desde, None, 1000)}
            for o in abertas:
                s = por_id.get(o.id)
                if s is not None and s.resultado is not None:
                    await self._repo.sincronizar(
                        o.id, s.resultado.value,
                        None if s.preco_entrada is None else str(s.preco_entrada),
                        None if s.preco_final is None else str(s.preco_final),
                    )  # fmt: skip
                elif o.preco_entrada_tick is None and o.entrada_t <= agora and self._ticks:
                    preco = await self._preco_no_tick(o.simbolo, o.entrada_t)
                    if preco is not None:
                        await self._repo.fixar_entrada_tick(o.id, preco)
        self._trader.pesos = await aprender(self._repo, agora)
        if agora - self._ultimo_reajuste >= REAJUSTE_LIMIAR_MS:
            self._ultimo_reajuste = agora
            todos = [m for d in self._modulos.values() for m in d]
            if len(todos) >= 60:
                novo = limiar_por_frequencia(todos, ALVO_OPERACOES_POR_DIA * len(self._modulos))
                if abs(novo - self._trader.pesos.limiar) > 1e-9:
                    p = self._trader.pesos.com_limiar(
                        novo, agora, "limiar: regra de frequência (sem olhar resultados)"
                    )
                    await self._repo.salvar_pesos(p)
                    self._trader.pesos = p

    async def _preco_no_tick(self, simbolo: str, entrada_t: int) -> str | None:
        """Último negócio ao vivo com ``t ≤ entrada_t`` (nunca um preço posterior)."""
        escolhido: str | None = None
        for texto in await self._ticks(simbolo) if self._ticks else ():
            try:
                _, n = de_payload(texto)
            except ErroNegocio:
                continue
            if n.t <= entrada_t:
                escolhido = str(n.preco)
        return escolhido


def carregar_pensamento(texto: str) -> dict[str, Any]:
    return json.loads(texto)  # type: ignore[no-any-return]
