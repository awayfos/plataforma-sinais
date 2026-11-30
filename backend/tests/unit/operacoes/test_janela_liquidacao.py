from decimal import Decimal

import pytest

from sinais.core.dominio import Direcao, Expiracao
from sinais.corretoras.regras import EXNOVA, PERFIS, POLARIUM, perfil_corretora
from sinais.operacoes.janela import Janela, janela_do_sinal
from sinais.operacoes.liquidacao import ResultadoOperacao, liquidar_operacao, preco_no_instante

from .apoio import T0, M, S, vela

R = ResultadoOperacao


def test_janela_de_1_min_vai_ate_o_corte_menos_a_margem() -> None:
    j = janela_do_sinal(T0 + 30 * M, Expiracao.M1, EXNOVA.regras[Expiracao.M1])
    assert j == Janela(vencimento_t=T0 + 31 * M, janela_ate=T0 + 30 * M + 27_999)


def test_janela_de_15_min_mira_o_proximo_vencimento_com_corte_de_5_min() -> None:
    j = janela_do_sinal(T0 + 41 * M, Expiracao.M15, EXNOVA.regras[Expiracao.M15])
    assert j is not None
    assert j.vencimento_t == T0 + 60 * M
    assert j.janela_ate == T0 + 55 * M - 1 - 2000


def test_janela_sem_tempo_para_comprar_devolve_none() -> None:
    regra = EXNOVA.regras[Expiracao.M1]
    # decisão 1 s antes do corte: com a margem de 2 s não sobra janela
    assert janela_do_sinal(T0 + 27 * S, Expiracao.M1, regra, margem_ms=2000) is not None
    assert janela_do_sinal(T0 + 28_500, Expiracao.M1, regra, margem_ms=2000) is None


def test_preco_no_instante_usa_o_1s_que_termina_no_vencimento() -> None:
    v1s = [vela(T0 - 2 * S, "10"), vela(T0 - S, "11", c="12")]
    assert preco_no_instante(v1s, [], T0) == Decimal("12")


def test_preco_no_instante_aceita_1s_ate_2s_antes_e_depois_cai_para_o_1m() -> None:
    assert preco_no_instante([vela(T0 - 2 * S, "10")], [], T0) == Decimal("10")
    assert preco_no_instante([vela(T0 - 3 * S, "10")], [], T0) is None
    assert preco_no_instante([], [vela(T0, "20", M, c="21")], T0) == Decimal("20")
    assert preco_no_instante([], [vela(T0 - M, "20", M, c="21")], T0) == Decimal("21")
    # fora da fronteira do minuto o 1m não serve
    assert preco_no_instante([], [vela(T0, "20", M)], T0 + 5 * S) is None


def test_lacuna_no_vencimento_vira_sem_dado() -> None:
    final = preco_no_instante([vela(T0 - 10 * S, "10")], [], T0)
    assert liquidar_operacao(Direcao.COMPRA, Decimal("9"), final) is R.SEM_DADO
    assert liquidar_operacao(Direcao.COMPRA, None, Decimal("9")) is R.SEM_DADO


@pytest.mark.parametrize(
    ("direcao", "entrada", "final", "esperado"),
    [
        (Direcao.COMPRA, "10", "11", R.WIN),
        (Direcao.COMPRA, "10", "9", R.LOSS),
        (Direcao.VENDA, "10", "9", R.WIN),
        (Direcao.VENDA, "10", "11", R.LOSS),
        (Direcao.VENDA, "10", "10.000", R.EMPATE),
    ],
)
def test_liquidacao_pela_regra_da_exnova(
    direcao: Direcao, entrada: str, final: str, esperado: R
) -> None:
    assert liquidar_operacao(direcao, Decimal(entrada), Decimal(final)) is esperado


def test_polarium_usa_as_regras_da_exnova_como_hipotese_em_todas_as_expiracoes() -> None:
    assert set(PERFIS) == {"exnova", "polarium"}
    assert perfil_corretora("polarium") is POLARIUM
    assert POLARIUM.hipoteses == frozenset(Expiracao)
    for e in Expiracao:
        assert POLARIUM.regras[e] == EXNOVA.regras[e]
    with pytest.raises(KeyError):
        perfil_corretora("iq")
