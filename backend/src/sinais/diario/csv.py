"""Exportação do diário em CSV (``;`` e vírgula decimal, como o Excel em português).

Células de texto que começam com ``= + - @`` (ou tab/CR) ganham um apóstrofo na frente: sem
isso uma nota como ``=HYPERLINK(...)`` vira fórmula ao abrir a planilha (injeção de CSV).
"""

from __future__ import annotations

import csv
import io
from collections.abc import Sequence

from sinais.core.dominio import ROTULOS_EXPIRACAO, Direcao
from sinais.core.tempo import para_iso
from sinais.diario.modelos import Operacao

CABECALHO = ["id", "ativo", "direcao", "expiracao", "corretora", "entrada_utc", "vencimento_utc",
             "preco_entrada", "valor", "payout", "resultado", "fonte_resultado", "preco_final",
             "lucro", "origem", "setup", "nota"]  # fmt: skip


def _texto(x: str) -> str:
    return "'" + x if x[:1] in ("=", "+", "-", "@", "\t", "\r") else x


def _dinheiro(centavos: int) -> str:
    return f"{centavos / 100:.2f}".replace(".", ",")


def gerar_csv(ops: Sequence[Operacao]) -> str:
    saida = io.StringIO()
    w = csv.writer(saida, delimiter=";", lineterminator="\n")
    w.writerow(CABECALHO)
    for o in sorted(ops, key=lambda o: (o.entrada_t, o.id)):
        w.writerow([
            o.id, o.simbolo, "COMPRA" if o.direcao is Direcao.COMPRA else "VENDA",
            ROTULOS_EXPIRACAO[o.expiracao], o.corretora, para_iso(o.entrada_t),
            para_iso(o.vencimento_t), "" if o.preco_entrada is None else str(o.preco_entrada),
            _dinheiro(o.valor_centavos), f"{o.payout:.4f}".replace(".", ","),
            o.resultado.value if o.resultado else "", o.resultado_fonte or "",
            "" if o.preco_final is None else str(o.preco_final), _dinheiro(o.lucro_centavos),
            o.origem, _texto(o.setup), _texto(o.nota),
        ])  # fmt: skip
    return saida.getvalue()
