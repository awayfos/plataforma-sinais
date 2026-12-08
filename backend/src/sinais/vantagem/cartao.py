"""Cartão do sinal no formato pedido pelo cliente (Emenda 1, E1.3):

``VENDER · 15 min · faixa de preço de venda X–Y · Z% de chance (n = …, IC 95% a–b)``
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd

from sinais.situacoes.parametros import EXECUCAO


@dataclass(frozen=True)
class Cartao:
    direcao: str  # "COMPRAR" | "VENDER"
    expiracao: str  # "15 min"
    vencimento: str  # HH:MM UTC
    prazo_compra: str
    faixa_min: float
    faixa_max: float
    chance: float  # taxa fora da amostra do nível (0..1)
    n: int
    ic_inf: float
    ic_sup: float
    prob_sinal: float = math.nan  # isotônica da calibração para este sinal

    def texto(self) -> str:
        verbo = "venda" if self.direcao == "VENDER" else "compra"
        base = (
            f"{self.direcao} · {self.expiracao} · faixa de preço de {verbo} "
            f"{_preco(self.faixa_min)}–{_preco(self.faixa_max)} · "
            f"{self.chance * 100:.0f}% de chance "
            f"(n = {self.n}, IC 95% {self.ic_inf * 100:.1f}–{self.ic_sup * 100:.1f}%)"
        )
        extra = f" · vence {self.vencimento} UTC, compra até {self.prazo_compra} UTC"
        if not math.isnan(self.prob_sinal):
            extra += f" · prob. calibrada deste sinal {self.prob_sinal * 100:.1f}%"
        return base + extra


def _preco(x: float) -> str:
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _hora(t: int) -> str:
    return str(pd.Timestamp(t, unit="ms", tz="UTC").strftime("%Y-%m-%d %H:%M"))


def montar_cartao(
    direcao: int,
    expiracao_min: int,
    corte_min: int,
    preco_decisao: float,
    atr: float,
    vencimento: int,
    chance: float,
    n: int,
    ic: tuple[float, float],
    prob_sinal: float = math.nan,
    recuo_k: float = 0.0,
) -> Cartao:
    """Faixa = preços aceitos na entrada até o prazo de compra: ± ``tolerancia_atr`` × ATR em torno
    do preço da decisão; com recuo, começa no preço-alvo do recuo (mais favorável ao lado)."""
    tol = EXECUCAO.tolerancia_atr * atr
    if recuo_k > 0:
        alvo = preco_decisao - direcao * recuo_k * atr
        lo, hi = sorted((alvo, alvo - direcao * tol))
    else:
        lo, hi = preco_decisao - tol, preco_decisao + tol
    return Cartao(
        direcao="COMPRAR" if direcao > 0 else "VENDER",
        expiracao=f"{expiracao_min} min",
        vencimento=_hora(vencimento),
        prazo_compra=_hora(vencimento - corte_min * 60_000),
        faixa_min=lo,
        faixa_max=hi,
        chance=chance,
        n=n,
        ic_inf=ic[0],
        ic_sup=ic[1],
        prob_sinal=prob_sinal,
    )
