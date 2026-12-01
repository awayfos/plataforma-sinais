"""Liquidador dos sinais ao vivo, com as regras pré-registradas da simulação (design §9b.1):

- entrada simulada em ``entrada_t`` (decisão + 2..10 s); preços de entrada e da decisão pela regra
  de 1 s da ``SeriePrecos`` (``preco_tolerante``);
- recusa FORA_DA_TOLERANCIA se |entrada − decisão| > 0,5 × ATR14 de 1m (``tolerancia`` gravada),
  decidida logo depois da entrada: a recusa não ocupa a combinação, como na simulação;
- vencimento: espera até 60 s pelo 1 s exato (``preco_vencimento``); sem preço, SEM_DADO.

Nos sinais públicos roda o monitor de desligamento (§12.9), contando só a janela desde o último
rearme feito pelo admin.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from decimal import Decimal

from sinais.core.dominio import Expiracao
from sinais.core.tempo import InstanteMs, Relogio
from sinais.dados.modelos import IntervaloColeta
from sinais.logs import obter_logger
from sinais.operacoes.liquidacao import (
    ResultadoOperacao,
    preco_tolerante,
    preco_vencimento,
    recusa_tolerancia,
    resultado_sinal,
)
from sinais.operacoes.modelos import PUBLICO, EstadoEstrategia, SinalRegistrado
from sinais.operacoes.monitor import avaliar_trava
from sinais.operacoes.repositorio import RepositorioSinais
from sinais.persistencia.repositorio import RepositorioCandles

_log = obter_logger(__name__)
_M = 60_000
FOLGA_MS = 3000

type BuscaPayout = Callable[[str, Expiracao], Awaitable[float]]


async def preco_1s(candles: RepositorioCandles, simbolo: str, t: InstanteMs) -> Decimal | None:
    """Preço em ``t`` pela regra de 1 s da simulação (``SeriePrecos``)."""
    return preco_tolerante(await candles.listar(simbolo, IntervaloColeta.S1, t - 3000, t), t)


async def preco_no_vencimento(
    candles: RepositorioCandles, simbolo: str, t: InstanteMs, agora: InstanteMs
) -> tuple[Decimal | None, bool]:
    v1s = await candles.listar(simbolo, IntervaloColeta.S1, t - 3000, t)
    base = t - t % _M
    v1m = await candles.listar(simbolo, IntervaloColeta.M1, base - _M, base + _M)
    return preco_vencimento(v1s, v1m, t, agora)


class Liquidador:
    def __init__(
        self,
        sinais: RepositorioSinais,
        candles: RepositorioCandles,
        payout: BuscaPayout,
        relogio: Relogio,
    ) -> None:
        self._sinais = sinais
        self._candles = candles
        self._payout = payout
        self._relogio = relogio
        self._conferidos: set[str] = set()  # entrada já conferida contra a tolerância

    async def rodar_uma_vez(self) -> int:
        agora = self._relogio.agora_ms()
        feitos = 0
        for s in await self._sinais.pendentes(agora - FOLGA_MS):
            if agora < s.vencimento_t:
                feitos += await self._recusa_antecipada(s, agora)
                continue
            p_venc, definitivo = await preco_no_vencimento(
                self._candles, s.simbolo, s.vencimento_t, agora
            )
            if not definitivo:
                continue
            p_dec = await preco_1s(self._candles, s.simbolo, s.decisao_t)
            p_ent = await preco_1s(self._candles, s.simbolo, s.entrada_t)
            resultado = resultado_sinal(s.direcao, p_dec, p_ent, p_venc, s.tolerancia)
            final = p_venc if resultado is not ResultadoOperacao.FORA_DA_TOLERANCIA else None
            await self._sinais.liquidar(s.id, p_ent, final, resultado, agora)
            self._conferidos.discard(s.id)
            feitos += 1
            if s.modo == PUBLICO:
                await self._monitorar(s, agora)
        return feitos

    async def _recusa_antecipada(self, s: SinalRegistrado, agora: int) -> int:
        if s.id in self._conferidos:
            return 0
        p_ent = await preco_1s(self._candles, s.simbolo, s.entrada_t)
        if p_ent is None:
            return 0  # o 1 s da entrada ainda não chegou: tenta de novo
        self._conferidos.add(s.id)
        p_dec = await preco_1s(self._candles, s.simbolo, s.decisao_t)
        if not recusa_tolerancia(p_dec, p_ent, s.tolerancia):
            return 0
        await self._sinais.liquidar(s.id, p_ent, None, ResultadoOperacao.FORA_DA_TOLERANCIA, agora)
        self._conferidos.discard(s.id)
        return 1

    async def _monitorar(self, s: SinalRegistrado, agora: int) -> None:
        atual = await self._sinais.estado(s.estrategia, s.simbolo, s.expiracao)
        desde = atual.rearmado_em if atual is not None else None
        resultados = await self._sinais.resultados(
            s.estrategia, s.simbolo, s.expiracao, PUBLICO, 500, desde=desde
        )
        d = avaliar_trava(resultados, await self._payout(s.simbolo, s.expiracao))
        ligada = atual.ligada if atual is not None else True
        ja_alertado = atual.alerta_ativo if atual is not None else False
        texto = (
            f"{s.estrategia} {s.simbolo} {s.expiracao.name}: Wilson dos últimos {d.n} "
            f"[{_pct(d.wilson_inf)}; {_pct(d.wilson_sup)}] contra equilíbrio {_pct(d.p_estrela)}"
        )
        if d.desligar and ligada:
            await self._sinais.alertar(
                agora, "desligamento", s.estrategia, s.simbolo, s.expiracao,
                f"Desligada automaticamente (Wilson superior abaixo do equilíbrio). {texto}",
            )  # fmt: skip
            _log.warning("motor_sinais.desligada", extra={"campos": {"estrategia": s.estrategia}})
        elif d.alertar and not ja_alertado and ligada:
            await self._sinais.alertar(
                agora, "aviso", s.estrategia, s.simbolo, s.expiracao,
                f"Atenção: Wilson inferior abaixo do equilíbrio. {texto}",
            )  # fmt: skip
        if d.desligar or d.alertar != ja_alertado:
            await self._sinais.definir_estado(
                EstadoEstrategia(
                    s.estrategia, s.simbolo, s.expiracao,
                    ligada=ligada and not d.desligar,
                    motivo="desligada pelo monitor" if (d.desligar or not ligada) else "",
                    alerta_ativo=d.alertar, atualizado_em=agora, rearmado_em=desde,
                )
            )  # fmt: skip


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{100 * x:.1f}%".replace(".", ",")
