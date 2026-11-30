"""Liquidador: no vencimento, busca o preço de referência e grava WIN/LOSS/EMPATE/SEM_DADO
(design §12.8); nos sinais públicos, roda o monitor de desligamento (§12.9).

Entrada simulada = preço 2 s depois da decisão (primeiro preço depois da decisão + latência,
design §13.1). Sem preço final: espera até 60 s depois do vencimento (o 1 s pode chegar
atrasado) e então grava SEM_DADO.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from decimal import Decimal

from sinais.core.dominio import Expiracao
from sinais.core.tempo import Relogio
from sinais.dados.modelos import Candle, IntervaloColeta
from sinais.logs import obter_logger
from sinais.operacoes.liquidacao import liquidar_operacao, preco_no_instante
from sinais.operacoes.modelos import PUBLICO, EstadoEstrategia, SinalRegistrado
from sinais.operacoes.monitor import avaliar_trava
from sinais.operacoes.repositorio import RepositorioSinais
from sinais.persistencia.repositorio import RepositorioCandles

_log = obter_logger(__name__)
_M = 60_000
ATRASO_ENTRADA_MS = 2000
FOLGA_MS = 3000
ESPERA_DADOS_MS = 60_000

type BuscaPayout = Callable[[str, Expiracao], Awaitable[float]]


async def preco_em(candles: RepositorioCandles, simbolo: str, t: int) -> Decimal | None:
    """Preço de referência em ``t`` a partir do banco (1 s e, na falta, 1m)."""
    v1s: list[Candle] = await candles.listar(simbolo, IntervaloColeta.S1, t - 5000, t)
    base = t - t % _M
    v1m = await candles.listar(simbolo, IntervaloColeta.M1, base - _M, base + _M)
    return preco_no_instante(v1s, v1m, t)


class Liquidador:
    def __init__(
        self,
        sinais: RepositorioSinais,
        candles: RepositorioCandles,
        payout: BuscaPayout,
        relogio: Relogio,
        atraso_entrada_ms: int = ATRASO_ENTRADA_MS,
    ) -> None:
        self._sinais = sinais
        self._candles = candles
        self._payout = payout
        self._relogio = relogio
        self._atraso = atraso_entrada_ms

    async def rodar_uma_vez(self) -> int:
        agora = self._relogio.agora_ms()
        feitos = 0
        for s in await self._sinais.pendentes(agora - FOLGA_MS):
            entrada = await preco_em(self._candles, s.simbolo, s.decisao_t + self._atraso)
            final = await preco_em(self._candles, s.simbolo, s.vencimento_t)
            if final is None and agora < s.vencimento_t + ESPERA_DADOS_MS:
                continue
            resultado = liquidar_operacao(s.direcao, entrada, final)
            await self._sinais.liquidar(s.id, entrada, final, resultado, agora)
            feitos += 1
            if s.modo == PUBLICO:
                await self._monitorar(s, agora)
        return feitos

    async def _monitorar(self, s: SinalRegistrado, agora: int) -> None:
        resultados = await self._sinais.resultados(
            s.estrategia, s.simbolo, s.expiracao, PUBLICO, 500
        )
        d = avaliar_trava(resultados, await self._payout(s.simbolo, s.expiracao))
        atual = await self._sinais.estado(s.estrategia, s.simbolo, s.expiracao)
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
                    alerta_ativo=d.alertar, atualizado_em=agora,
                )
            )  # fmt: skip


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{100 * x:.1f}%".replace(".", ",")
