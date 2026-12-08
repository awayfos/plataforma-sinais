"""Estorno de um pagamento empilhado remove só o intervalo dele."""

import asyncio

from sinais.negocio.modelos import NovoPagamento, StatusPagamento

from ..contas.dubles import D
from .apoio import montar


def test_estornar_a_nao_mexe_no_intervalo_de_b() -> None:
    async def caso() -> None:
        n = montar()
        t0 = 1_000 * D

        async def pagar(ref: str) -> int:
            p = await n.repo.criar_pagamento(NovoPagamento(ref, 7, 1, 4990, "mp", t0))
            a = await n.repo.aprovar_e_ativar(p.id, t0, 30 * D, "pix")
            assert a is not None
            return p.id

        pa, pb = await pagar("a"), await pagar("b")
        a0, b0 = (await n.repo.pagamento(pa)), (await n.repo.pagamento(pb))
        assert a0 and b0 and a0.assinatura_id and b0.assinatura_id
        sa = await n.amb.repo.assinatura(a0.assinatura_id)
        sb = await n.amb.repo.assinatura(b0.assinatura_id)
        assert sa and sb
        assert (sa.inicio, sa.fim) == (t0, t0 + 30 * D)
        assert (sb.inicio, sb.fim) == (t0 + 30 * D, t0 + 60 * D)  # empilhada: começa no fim de A

        agora = t0 + 5 * D
        await n.repo.reverter(pa, StatusPagamento.ESTORNADO, agora)
        sa2 = await n.amb.repo.assinatura(sa.id)
        sb2 = await n.amb.repo.assinatura(sb.id)
        assert sb2 == sb  # B intacta
        assert sa2 and sa2.fim == agora  # os dias de A acabaram
        # Entre o fim de A e o início de B não há acesso; em B volta a haver.
        meio = await n.amb.repo.assinatura_atual(7, t0 + 10 * D)
        assert meio is not None and meio.fim <= t0 + 10 * D
        em_b = await n.amb.repo.assinatura_atual(7, t0 + 40 * D)
        assert em_b is not None and em_b.id == sb.id and em_b.inicio <= t0 + 40 * D < em_b.fim

    asyncio.run(caso())
