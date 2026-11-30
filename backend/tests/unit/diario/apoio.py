"""Operações sintéticas de teste (dados simulados, nunca reais)."""

from dataclasses import replace
from decimal import Decimal

from sinais.core.dominio import Direcao, Expiracao
from sinais.diario.modelos import Operacao
from sinais.operacoes.liquidacao import ResultadoOperacao

# 2026-11-30 (segunda) 12:00 em Brasília = 15:00 UTC
SEG_12H = 1796050800000
H = 3_600_000
D = 86_400_000
R = ResultadoOperacao


def op(
    i: int = 0,
    r: R | None = R.WIN,
    t: int = SEG_12H,
    valor: int = 1000,
    payout: float = 0.86,
    usuario_id: int = 1,
    expiracao: Expiracao = Expiracao.M5,
    setup: str = "",
) -> Operacao:
    base = Operacao(
        id=i + 1, usuario_id=usuario_id, simbolo="BTCUSDT", direcao=Direcao.COMPRA,
        expiracao=expiracao, corretora="exnova", entrada_t=t, vencimento_t=t + 300_000,
        preco_entrada=Decimal("100"), valor_centavos=valor, payout=payout, origem="manual",
        criado_em=t, setup=setup,
    )  # fmt: skip
    return replace(base, resultado=r, resultado_fonte="manual" if r else None)
