from decimal import Decimal

import numpy as np
import pytest

from sinais.core.dominio import Direcao, Expiracao
from sinais.corretoras.regras import EXNOVA, PERFIS, POLARIUM, perfil_corretora
from sinais.operacoes.janela import plano_entrada
from sinais.operacoes.liquidacao import (
    ResultadoOperacao,
    liquidar_operacao,
    preco_tolerante,
    preco_vencimento,
    resultado_sinal,
)
from sinais.situacoes.parametros import EXECUCAO
from sinais.situacoes.simulacao import deslocamento_entrada, janela_valida

from .apoio import T0, M, S, vela

R = ResultadoOperacao
UM, QUINZE = EXNOVA.regras[Expiracao.M1], EXNOVA.regras[Expiracao.M15]


def test_plano_de_1_min_igual_a_simulacao_pre_registrada() -> None:
    d = T0 + 30 * M
    p = plano_entrada(d, UM)
    desloc = int(deslocamento_entrada(np.array([d]), EXECUCAO.semente)[0])
    assert 2 <= desloc <= 10
    assert p.valida and p.vencimento_t == T0 + 31 * M
    assert p.entrada_t == d + 1000 * desloc
    assert p.janela_ate == T0 + 30 * M + 27_999


def test_15_min_decidido_aos_41_mira_01h00_e_fica_fora_da_janela() -> None:
    """Revisão (§9b.1): 19 min até o vencimento > grade de 15 min → FORA_DA_JANELA."""
    d = T0 + 41 * M
    p = plano_entrada(d, QUINZE)
    alvo, valida = janela_valida(np.array([d]), QUINZE)
    assert p.vencimento_t == int(alvo[0]) == T0 + 60 * M
    assert not bool(valida[0]) and not p.valida


def test_15_min_entre_45_e_54_vale() -> None:
    assert plano_entrada(T0 + 45 * M, QUINZE).valida
    assert plano_entrada(T0 + 54 * M, QUINZE).valida
    assert not plano_entrada(T0 + 55 * M, QUINZE).valida


def test_preco_tolerante_igual_ao_serie_precos_de_1s() -> None:
    v = [vela(T0 - 3 * S, "9"), vela(T0 - 2 * S, "10")]
    assert preco_tolerante(v, T0) == Decimal("10")  # fim em T0 − 1 s
    assert preco_tolerante([vela(T0 - 3 * S, "9")], T0) == Decimal("9")  # fim em T0 − 2 s
    assert preco_tolerante([vela(T0 - 4 * S, "9")], T0) is None


def test_vencimento_espera_60s_pelo_1s_exato_e_depois_prefere_o_1m_que_termina_nele() -> None:
    exato = [vela(T0 - S, "11", c="12")]
    velho = [vela(T0 - 2 * S, "10")]  # 1 s defasado
    um_m = [vela(T0 - M, "20", M, c="21")]
    assert preco_vencimento(exato, [], T0, agora=T0 + 1000) == (Decimal("12"), True)
    # sem o 1 s exato: espera, mesmo havendo um 1 s defasado
    assert preco_vencimento(velho, um_m, T0, agora=T0 + 59_000) == (None, False)
    # depois de 60 s: o fechamento do 1m que termina no vencimento vence o 1 s defasado
    assert preco_vencimento(velho, um_m, T0, agora=T0 + 61_000) == (Decimal("21"), True)
    assert preco_vencimento(velho, [], T0, agora=T0 + 61_000) == (Decimal("10"), True)
    assert preco_vencimento([], [], T0, agora=T0 + 61_000) == (None, True)


@pytest.mark.parametrize(
    ("p_dec", "p_ent", "p_venc", "tol", "esperado"),
    [
        ("100", "100.4", "101", "0.5", R.WIN),
        ("100", "100.6", "101", "0.5", R.FORA_DA_TOLERANCIA),
        ("100", "100.6", None, "0.5", R.SEM_DADO),  # sem preço vence a recusa, como na simulação
        (None, "100.6", "101", "0.5", R.WIN),  # preço da decisão ausente não bloqueia
        ("100", "100.6", "101", None, R.WIN),  # ATR ausente não bloqueia
        ("100", "100", "100", "0.5", R.EMPATE),
        ("100", None, "100", "0.5", R.SEM_DADO),
    ],
)
def test_resultado_do_sinal_com_as_regras_pre_registradas(
    p_dec: str | None, p_ent: str | None, p_venc: str | None, tol: str | None, esperado: R
) -> None:
    def d(x: str | None) -> Decimal | None:
        return None if x is None else Decimal(x)

    assert resultado_sinal(Direcao.COMPRA, d(p_dec), d(p_ent), d(p_venc), d(tol)) is esperado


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
    assert liquidar_operacao(direcao, None, Decimal(final)) is R.SEM_DADO


def test_polarium_usa_as_regras_da_exnova_como_hipotese_em_todas_as_expiracoes() -> None:
    assert set(PERFIS) == {"exnova", "polarium"}
    assert perfil_corretora("polarium") is POLARIUM
    assert POLARIUM.hipoteses == frozenset(Expiracao)
    for e in Expiracao:
        assert POLARIUM.regras[e] == EXNOVA.regras[e]
    with pytest.raises(KeyError):
        perfil_corretora("iq")
