"""Esquemas de ``GET /api/derivativos`` (futuros USD-M da Binance, só leitura, Fase 18b).

Cada bloco é ``null`` quando não há dado ou ele está defasado: o cliente mostra "Sem dados da
Binance Futures no momento" e nunca preenche com valor inventado.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict


class _Saida(BaseModel):
    model_config = ConfigDict(frozen=True)


class FundingFuturos(_Saida):
    #: Taxa de funding estimada em fração (0,0001 = 0,01%).
    taxa: float
    #: Instante (ms UTC) do próximo funding e segundos que faltam (nunca negativo).
    proximo_ms: int
    faltam_s: int
    atualizado_ms: int
    atualizado_ha_s: int


class LiquidacaoFuturos(_Saida):
    t: int
    #: Posição liquidada (ordem SELL liquida um long; BUY liquida um short).
    lado: Literal["long", "short"]
    preco: float
    qtd: float
    valor_usd: float


class TotalLiquidacoes(_Saida):
    long_usd: float
    short_usd: float
    n_long: int
    n_short: int
    #: Janela pedida (3600 ou 86400) e quanto dela o coletor cobre de fato (≤ janela_s). Com
    #: ``cobertura_s < janela_s`` o total é parcial: o coletor começou (ou voltou) depois do início.
    janela_s: int = 0
    cobertura_s: int = 0


class LiquidacoesFuturos(_Saida):
    itens: list[LiquidacaoFuturos]
    h1: TotalLiquidacoes
    h24: TotalLiquidacoes
    atualizado_ms: int
    atualizado_ha_s: int


class OpenInterestFuturos(_Saida):
    #: Contratos em quantidade do ativo-base (BTC ou ETH).
    valor: float
    #: Variação percentual contra ~1 h e ~24 h antes; ``null`` sem amostra comparável.
    variacao_1h_pct: float | None
    variacao_24h_pct: float | None
    atualizado_ms: int
    atualizado_ha_s: int


class LongShortFuturos(_Saida):
    #: Razão long/short das posições dos maiores traders e das contas (>1: mais longs).
    top_posicoes: float
    contas: float
    #: Razão entre volume de compra e de venda a mercado (taker) na janela de 5 min.
    taker_compra_venda: float
    #: Início da janela de 5 min a que a razão se refere (ms UTC).
    carimbo_ms: int
    atualizado_ms: int
    atualizado_ha_s: int


class DerivativosFuturos(_Saida):
    simbolo: str
    t: int
    funding: FundingFuturos | None
    liquidacoes: LiquidacoesFuturos | None
    open_interest: OpenInterestFuturos | None
    long_short: LongShortFuturos | None
    aviso: str
