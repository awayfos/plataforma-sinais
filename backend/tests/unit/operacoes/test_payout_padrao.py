import asyncio

from sinais.contas.modelos import ItemPayout
from sinais.core.dominio import Expiracao
from sinais.core.tempo import RelogioFixo
from sinais.corretoras.regras import PAYOUT_PADRAO, PERFIS
from sinais.operacoes.payouts import payout_exnova, payout_vigente

from ..contas.dubles import T0, ambiente


def test_constante_e_perfis_usam_o_padrao_operacional() -> None:
    assert PAYOUT_PADRAO == 0.86
    for perfil in PERFIS.values():
        assert all(p == PAYOUT_PADRAO for p in perfil.payout.values())


def test_fallback_e_o_padrao_com_tabela_vazia() -> None:
    async def caso() -> None:
        amb = ambiente()
        rel = RelogioFixo(T0)
        assert await payout_vigente(amb.repo, rel)("exnova", "BTCUSDT", Expiracao.M5) is None
        assert await payout_exnova(amb.repo, rel)("BTCUSDT", Expiracao.M5) == 0.86

    asyncio.run(caso())


def test_entrada_da_tabela_sobrepoe_o_padrao() -> None:
    async def caso() -> None:
        amb = ambiente()
        rel = RelogioFixo(T0)
        await amb.repo.substituir_payouts("exnova", [ItemPayout("BTCUSDT", "5m", 0.9)], T0 - 1)
        payout = payout_exnova(amb.repo, rel)
        assert await payout("BTCUSDT", Expiracao.M5) == 0.9
        assert await payout("BTCUSDT", Expiracao.M1) == PAYOUT_PADRAO

    asyncio.run(caso())
