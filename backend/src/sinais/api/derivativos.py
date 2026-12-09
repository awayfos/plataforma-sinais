"""Leitura dos derivativos da Binance Futures para a API (``GET /api/derivativos``).

Só lê o que o ``coletor_futuros`` gravou. Dado ausente ou mais velho que o limite do bloco vira
``None`` (o cliente avisa "sem dados"); nada é estimado nem preenchido. Os dados são de mercado,
iguais para todos os usuários: nenhum dado de usuário passa por aqui.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from sinais.api import esquemas_derivativos as d
from sinais.core.tempo import InstanteMs
from sinais.dados.futuros import Liquidacao, MarkPrice, Metrica, OiInstantaneo

AVISO = "Dados públicos da Binance Futures, só leitura. Descritivo — não é sinal."
HORA_MS = 3_600_000
DIA_MS = 24 * HORA_MS
#: Idade máxima (ms) para mostrar cada bloco. Mark price chega a cada 1 s; o OI a cada 1 min;
#: as métricas a cada 5 min.
LIMITE_MARK_MS = 60_000
LIMITE_OI_MS = 3 * 60_000
LIMITE_METRICAS_MS = 15 * 60_000
#: Folga ao comparar o início da coleta com o início da janela (mark price a cada ~1-2 s).
FOLGA_COBERTURA_MS = 60_000
LIMITE_CARIMBO_MS = 30 * 60_000
#: Distância máxima entre o instante pedido (agora − 1 h / 24 h) e a amostra de OI usada.
TOLERANCIA_OI_1H_MS = 10 * 60_000
TOLERANCIA_OI_24H_MS = 30 * 60_000
MAX_LIQUIDACOES = 30


class LeitorDerivativos(Protocol):
    async def mark(self, simbolo: str) -> MarkPrice | None:
        """O mark price mais recente."""
        ...

    async def liquidacoes(self, simbolo: str, desde: InstanteMs, limite: int) -> list[Liquidacao]:
        """Liquidações com ``t >= desde``, da mais nova para a mais antiga, no máximo ``limite``."""
        ...

    async def totais_liquidacoes(
        self, simbolo: str, desde: InstanteMs, ate: InstanteMs
    ) -> d.TotalLiquidacoes:
        """Soma (preço × quantidade) por posição liquidada com ``desde <= t <= ate``."""
        ...

    async def inicio_coleta(self, simbolo: str, desde: InstanteMs) -> InstanteMs | None:
        """O primeiro instante com mark price gravado em ``t >= desde`` (a coleta estava viva)."""
        ...

    async def oi_ate(self, simbolo: str, ate: InstanteMs) -> OiInstantaneo | None:
        """A amostra de open interest mais recente com ``t <= ate``."""
        ...

    async def metrica(self, simbolo: str) -> Metrica | None:
        """A linha de métricas (5 min) mais recente."""
        ...


def _lado(ordem: str) -> str:
    return "long" if ordem == "SELL" else "short"


class LeitorDerivativosMemoria:
    """Dublê em memória (testes e app sem banco): começa vazio, ou seja, "sem dados"."""

    def __init__(self) -> None:
        self.marks: list[MarkPrice] = []
        self.liqs: list[Liquidacao] = []
        self.ois: list[OiInstantaneo] = []
        self.metricas: list[Metrica] = []

    async def mark(self, simbolo: str) -> MarkPrice | None:
        return max((m for m in self.marks if m.simbolo == simbolo), key=lambda m: m.t, default=None)

    async def liquidacoes(self, simbolo: str, desde: InstanteMs, limite: int) -> list[Liquidacao]:
        itens = [x for x in self.liqs if x.simbolo == simbolo and x.t >= desde]
        return sorted(itens, key=lambda x: x.t, reverse=True)[:limite]

    async def totais_liquidacoes(
        self, simbolo: str, desde: InstanteMs, ate: InstanteMs
    ) -> d.TotalLiquidacoes:
        soma = {"long": 0.0, "short": 0.0}
        n = {"long": 0, "short": 0}
        for x in self.liqs:
            if x.simbolo == simbolo and desde <= x.t <= ate:
                soma[_lado(x.lado)] += x.preco * x.qtd
                n[_lado(x.lado)] += 1
        return d.TotalLiquidacoes(
            long_usd=soma["long"], short_usd=soma["short"], n_long=n["long"], n_short=n["short"]
        )

    async def inicio_coleta(self, simbolo: str, desde: InstanteMs) -> InstanteMs | None:
        return min((m.t for m in self.marks if m.simbolo == simbolo and m.t >= desde), default=None)

    async def oi_ate(self, simbolo: str, ate: InstanteMs) -> OiInstantaneo | None:
        return max(
            (o for o in self.ois if o.simbolo == simbolo and o.t <= ate),
            key=lambda o: o.t,
            default=None,
        )

    async def metrica(self, simbolo: str) -> Metrica | None:
        return max(
            (m for m in self.metricas if m.simbolo == simbolo),
            key=lambda m: m.carimbo,
            default=None,
        )


def _ha_s(agora: InstanteMs, t: InstanteMs) -> int:
    return max(0, (agora - t) // 1000)


def _variacao(
    atual: float, base: OiInstantaneo | None, alvo: InstanteMs, tolerancia: int
) -> float | None:
    if base is None or base.oi <= 0 or alvo - base.t > tolerancia:
        return None
    return (atual / base.oi - 1.0) * 100.0


async def _totais(
    leitor: LeitorDerivativos, simbolo: str, agora: InstanteMs, janela_ms: int
) -> d.TotalLiquidacoes:
    """Totais da janela com a cobertura: completo só se a coleta já estava viva no início."""
    desde = agora - janela_ms
    total = await leitor.totais_liquidacoes(simbolo, desde, agora)
    inicio = await leitor.inicio_coleta(simbolo, desde)
    if inicio is None:
        cobertura_ms = 0
    elif inicio - desde <= FOLGA_COBERTURA_MS:
        cobertura_ms = janela_ms
    else:
        cobertura_ms = max(0, agora - inicio)
    return total.model_copy(
        update={"janela_s": janela_ms // 1000, "cobertura_s": cobertura_ms // 1000}
    )


async def montar_derivativos(
    leitor: LeitorDerivativos, simbolo: str, agora: InstanteMs
) -> d.DerivativosFuturos:
    mark = await leitor.mark(simbolo)
    mark_ok = mark is not None and 0 <= agora - mark.t <= LIMITE_MARK_MS

    funding = None
    liquidacoes = None
    if mark is not None and mark_ok:
        funding = d.FundingFuturos(
            taxa=mark.funding,
            proximo_ms=mark.proximo_funding,
            faltam_s=max(0, (mark.proximo_funding - agora) // 1000),
            atualizado_ms=mark.t,
            atualizado_ha_s=_ha_s(agora, mark.t),
        )
        # Liquidações só chegam por evento: o mark price recente prova que a conexão do coletor
        # está viva, então "nenhuma liquidação" é um fato e não uma lacuna.
        itens: Sequence[Liquidacao] = await leitor.liquidacoes(
            simbolo, agora - DIA_MS, MAX_LIQUIDACOES
        )
        liquidacoes = d.LiquidacoesFuturos(
            itens=[
                d.LiquidacaoFuturos(
                    t=x.t,
                    lado=_lado(x.lado),  # type: ignore[arg-type]
                    preco=x.preco,
                    qtd=x.qtd,
                    valor_usd=x.preco * x.qtd,
                )
                for x in itens
            ],
            h1=await _totais(leitor, simbolo, agora, HORA_MS),
            h24=await _totais(leitor, simbolo, agora, DIA_MS),
            atualizado_ms=mark.t,
            atualizado_ha_s=_ha_s(agora, mark.t),
        )

    oi_atual = await leitor.oi_ate(simbolo, agora)
    open_interest = None
    if oi_atual is not None and 0 <= agora - oi_atual.t <= LIMITE_OI_MS:
        base_1h = await leitor.oi_ate(simbolo, agora - HORA_MS)
        base_24h = await leitor.oi_ate(simbolo, agora - DIA_MS)
        open_interest = d.OpenInterestFuturos(
            valor=oi_atual.oi,
            variacao_1h_pct=_variacao(oi_atual.oi, base_1h, agora - HORA_MS, TOLERANCIA_OI_1H_MS),
            variacao_24h_pct=_variacao(oi_atual.oi, base_24h, agora - DIA_MS, TOLERANCIA_OI_24H_MS),
            atualizado_ms=oi_atual.t,
            atualizado_ha_s=_ha_s(agora, oi_atual.t),
        )

    m = await leitor.metrica(simbolo)
    long_short = None
    if (
        m is not None
        and 0 <= agora - m.observado_em <= LIMITE_METRICAS_MS
        and agora - m.carimbo <= LIMITE_CARIMBO_MS
    ):
        long_short = d.LongShortFuturos(
            top_posicoes=m.ls_top_pos,
            contas=m.ls_contas,
            taker_compra_venda=m.taker_ls,
            carimbo_ms=m.carimbo,
            atualizado_ms=m.observado_em,
            atualizado_ha_s=_ha_s(agora, m.observado_em),
        )

    return d.DerivativosFuturos(
        simbolo=simbolo,
        t=agora,
        funding=funding,
        liquidacoes=liquidacoes,
        open_interest=open_interest,
        long_short=long_short,
        aviso=AVISO,
    )
