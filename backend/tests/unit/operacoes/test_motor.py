"""Motor de sinais ao vivo e liquidador com dublês (estratégias falsas: só para teste)."""

import asyncio
from collections.abc import Sequence
from decimal import Decimal

import pandas as pd

from sinais.core.dominio import Direcao, Expiracao
from sinais.core.tempo import RelogioFixo
from sinais.dados.modelos import Candle
from sinais.operacoes.estrategias import (
    Candidato,
    EstrategiaCampeaoV2,
    EstrategiaSituacoes,
    estrategias_padrao,
)
from sinais.operacoes.liquidacao import ResultadoOperacao
from sinais.operacoes.liquidador import Liquidador
from sinais.operacoes.modelos import PUBLICO, SOMBRA
from sinais.operacoes.motor import MotorSinais
from sinais.operacoes.repositorio import RepositorioSinaisMemoria
from sinais.persistencia.memoria import RepositorioCandlesMemoria

from .apoio import T0, M, S, vela

R = ResultadoOperacao


class EstrategiaFalsa:
    """SIMULAÇÃO DE TESTE: dispara sempre a mesma direção."""

    def __init__(self, nome: str = "teste", so_sombra: bool = False, falhar: bool = False):
        self.nome = nome
        self.so_sombra = so_sombra
        self.falhar = falhar

    def avaliar(self, simbolo: str, velas: Sequence[Candle]) -> list[Candidato]:
        if self.falhar:
            raise RuntimeError("quebrou")
        return [Candidato(self.nome, simbolo, Expiracao.M1, Direcao.VENDA)]


def janela_1m(n: int = 30, fim: int = T0 + 30 * M) -> list[Candle]:
    return [vela(fim - (n - i) * M, str(100 + i % 3), M, c=str(101 + i % 3)) for i in range(n)]


def test_motor_sem_estrategias_nao_grava_nada() -> None:
    repo = RepositorioSinaisMemoria()
    motor = MotorSinais([], repo, aprovada=lambda *_: True)
    assert asyncio.run(motor.processar("BTCUSDT", janela_1m())) == []
    assert asyncio.run(repo.listar(None, None, None, None, 10)) == []


def test_estrategia_nao_aprovada_grava_em_sombra_com_janela_e_tolerancia() -> None:
    repo = RepositorioSinaisMemoria()
    motor = MotorSinais([EstrategiaFalsa()], repo, aprovada=lambda *_: False)
    velas = janela_1m()
    [s] = asyncio.run(motor.processar("BTCUSDT", velas))
    assert s.modo == SOMBRA and s.direcao is Direcao.VENDA
    assert s.decisao_t == T0 + 30 * M
    assert s.vencimento_t == T0 + 31 * M and s.janela_ate == T0 + 30 * M + 27_999
    assert s.preco_referencia == velas[-1].fechamento
    assert s.tolerancia is not None and s.tolerancia > 0
    # um ativo por combinação: a próxima decisão não grava outro enquanto este não liquida
    assert asyncio.run(motor.processar("BTCUSDT", velas)) == []


def test_publico_so_para_aprovada_ligada_e_nunca_para_so_sombra() -> None:
    repo = RepositorioSinaisMemoria()
    motor = MotorSinais(
        [EstrategiaFalsa("a"), EstrategiaFalsa("b", so_sombra=True)],
        repo,
        aprovada=lambda *_: True,
    )
    lista = asyncio.run(motor.processar("BTCUSDT", janela_1m()))
    assert {(s.estrategia, s.modo) for s in lista} == {("a", PUBLICO), ("b", SOMBRA)}


def test_segundo_publico_no_mesmo_ativo_e_expiracao_vai_para_sombra() -> None:
    repo = RepositorioSinaisMemoria()
    motor = MotorSinais(
        [EstrategiaFalsa("a"), EstrategiaFalsa("c")], repo, aprovada=lambda *_: True
    )
    lista = asyncio.run(motor.processar("BTCUSDT", janela_1m()))
    assert sorted(s.modo for s in lista) == [PUBLICO, SOMBRA]


def test_estrategia_que_falha_nao_derruba_as_outras() -> None:
    repo = RepositorioSinaisMemoria()
    motor = MotorSinais(
        [EstrategiaFalsa("x", falhar=True), EstrategiaFalsa("ok")], repo, aprovada=lambda *_: False
    )
    assert [s.estrategia for s in asyncio.run(motor.processar("BTCUSDT", janela_1m()))] == ["ok"]


def test_campeao_v2_sem_campeao_ou_sem_preditor_nao_emite() -> None:
    velas = janela_1m()
    assert EstrategiaCampeaoV2(lambda s, e: None).avaliar("BTCUSDT", velas) == []
    assert EstrategiaCampeaoV2(lambda s, e: "v9").avaliar("BTCUSDT", velas) == []
    com = EstrategiaCampeaoV2(
        lambda s, e: "v9" if e == "15m" else None,
        preditor=lambda s, e, v, velas: Direcao.COMPRA,
    )
    [c] = com.avaliar("BTCUSDT", velas)
    assert (c.estrategia, c.expiracao, c.direcao) == ("modelo_v2:v9", Expiracao.M15, Direcao.COMPRA)
    assert not com.so_sombra


def test_situacoes_so_eventos_da_ultima_decisao_sem_conflito_e_so_sombra() -> None:
    velas = janela_1m(300)
    decisao = velas[-1].abertura + M
    eventos = pd.DataFrame(
        {
            "decisao": [decisao - M, decisao, decisao, decisao],
            "variacao": ["S1", "S2", "S6a", "S4"],
            "espelho": ["topo", "topo", "fundo", "topo"],
            "direcao": [-1, -1, 1, 1],
            "conflito": [False, False, False, True],
        }
    )
    est = EstrategiaSituacoes(detectar=lambda df: eventos)
    assert est.so_sombra
    cands = est.avaliar("BTCUSDT", velas)
    assert [(c.estrategia, c.direcao, c.expiracao) for c in cands] == [
        ("situacao:S2:topo", Direcao.VENDA, Expiracao.M15),
        ("situacao:S6a:fundo", Direcao.COMPRA, Expiracao.M15),
    ]
    assert EstrategiaSituacoes(detectar=lambda df: eventos).avaliar("BTCUSDT", velas[:10]) == []


def test_situacoes_com_os_detectores_reais_rodam_numa_janela_sintetica() -> None:
    velas = [
        vela(T0 + i * M, f"{100 + (i * 7919 % 13) - 6}", M, c=f"{100 + (i * 104729 % 11) - 5}")
        for i in range(600)
    ]
    cands = EstrategiaSituacoes().avaliar("BTCUSDT", velas)
    assert all(c.estrategia.startswith("situacao:") for c in cands)


def test_estrategias_padrao() -> None:
    nomes = [type(e).__name__ for e in estrategias_padrao(lambda s, e: None)]
    assert nomes == ["EstrategiaCampeaoV2", "EstrategiaSituacoes"]


# ------------------------------------------------------------------- liquidador
def _preparar(
    aprovada: bool = True,
) -> tuple[RepositorioSinaisMemoria, RepositorioCandlesMemoria, RelogioFixo, MotorSinais]:
    repo = RepositorioSinaisMemoria()
    candles = RepositorioCandlesMemoria()
    relogio = RelogioFixo(T0 + 30 * M)
    motor = MotorSinais([EstrategiaFalsa()], repo, aprovada=lambda *_: aprovada)
    return repo, candles, relogio, motor


async def _payout(simbolo: str, expiracao: Expiracao) -> float:
    return 0.86


def test_motor_grava_a_entrada_simulada_pre_registrada() -> None:
    from sinais.corretoras.regras import EXNOVA
    from sinais.operacoes.janela import plano_entrada

    repo, _, _, motor = _preparar()
    [s] = asyncio.run(motor.processar("BTCUSDT", janela_1m()))
    assert s.entrada_t == plano_entrada(s.decisao_t, EXNOVA.regras[Expiracao.M1]).entrada_t
    assert s.decisao_t + 2000 <= s.entrada_t <= s.decisao_t + 10_000


class Quinze(EstrategiaFalsa):
    """SIMULAÇÃO DE TESTE: sempre 15 min."""

    def avaliar(self, simbolo: str, velas: Sequence[Candle]) -> list[Candidato]:
        return [Candidato(self.nome, simbolo, Expiracao.M15, Direcao.VENDA)]


def test_15_min_decidido_aos_41_vira_fora_da_janela_e_nao_ocupa() -> None:
    """Revisão #1: a decisão de :41 mira 01:00 (19 min) e a simulação marca FORA_DA_JANELA."""
    repo = RepositorioSinaisMemoria()
    motor = MotorSinais([Quinze()], repo, aprovada=lambda *_: True)
    [s] = asyncio.run(motor.processar("BTCUSDT", janela_1m(fim=T0 + 41 * M)))
    assert s.resultado is R.FORA_DA_JANELA and s.modo == SOMBRA
    assert asyncio.run(repo.pendentes(T0 + 999 * M)) == []
    [v] = asyncio.run(motor.processar("BTCUSDT", janela_1m(fim=T0 + 45 * M)))
    assert v.resultado is None and v.modo == PUBLICO and v.vencimento_t == T0 + 60 * M


def _liquidar_ate_o_fim(liq: Liquidador, relogio: RelogioFixo, venc: int) -> None:
    relogio.definir(venc + 3000)
    asyncio.run(liq.rodar_uma_vez())


def test_liquidador_win_com_entrada_e_vencimento_de_1s() -> None:
    repo, candles, relogio, motor = _preparar()
    [s] = asyncio.run(motor.processar("BTCUSDT", janela_1m()))
    asyncio.run(
        candles.inserir(
            [
                vela(s.decisao_t - S, "100.4"),
                vela(s.entrada_t - S, "100.5"),
                vela(s.vencimento_t - S, "99"),
            ]  # fmt: skip
        )
    )
    liq = Liquidador(repo, candles, _payout, relogio)
    assert asyncio.run(liq.rodar_uma_vez()) == 0  # ainda não venceu e a entrada passou no teste
    relogio.definir(s.vencimento_t + 3000)
    assert asyncio.run(liq.rodar_uma_vez()) == 1
    [r] = asyncio.run(repo.listar(None, None, None, None, 5))
    assert (r.resultado, r.preco_entrada, r.preco_final) == (R.WIN, Decimal("100.5"), Decimal("99"))


def test_recusa_por_tolerancia_sai_logo_depois_da_entrada_e_libera_a_combinacao() -> None:
    repo, candles, relogio, motor = _preparar()
    [s] = asyncio.run(motor.processar("BTCUSDT", janela_1m()))
    assert s.tolerancia is not None
    longe = str(Decimal("100.4") + 2 * s.tolerancia)
    asyncio.run(candles.inserir([vela(s.decisao_t - S, "100.4"), vela(s.entrada_t - S, longe)]))
    liq = Liquidador(repo, candles, _payout, relogio)
    relogio.definir(s.entrada_t + 3000)
    assert asyncio.run(liq.rodar_uma_vez()) == 1
    [r] = asyncio.run(repo.listar(None, None, None, None, 5))
    assert r.resultado is R.FORA_DA_TOLERANCIA and r.preco_final is None


def test_liquidador_espera_o_1s_exato_mesmo_com_um_1s_defasado() -> None:
    """Revisão #8: um 1 s de 2 s antes não serve enquanto o exato pode chegar (60 s)."""
    repo, candles, relogio, motor = _preparar()
    [s] = asyncio.run(motor.processar("BTCUSDT", janela_1m()))
    asyncio.run(candles.inserir([vela(s.entrada_t - S, "100"), vela(s.vencimento_t - 2 * S, "90")]))
    liq = Liquidador(repo, candles, _payout, relogio)
    relogio.definir(s.vencimento_t + 5000)
    assert asyncio.run(liq.rodar_uma_vez()) == 0
    asyncio.run(candles.inserir([vela(s.vencimento_t - S, "101")]))
    assert asyncio.run(liq.rodar_uma_vez()) == 1
    [r] = asyncio.run(repo.listar(None, None, None, None, 5))
    assert r.preco_final == Decimal("101") and r.resultado is R.LOSS


def test_liquidador_sem_dado_depois_de_60s() -> None:
    repo, candles, relogio, motor = _preparar()
    [s] = asyncio.run(motor.processar("BTCUSDT", janela_1m()))
    liq = Liquidador(repo, candles, _payout, relogio)
    relogio.definir(s.vencimento_t + 5000)
    assert asyncio.run(liq.rodar_uma_vez()) == 0
    relogio.definir(s.vencimento_t + 61_000)
    assert asyncio.run(liq.rodar_uma_vez()) == 1
    [r] = asyncio.run(repo.listar(None, None, None, None, 5))
    assert r.resultado is R.SEM_DADO and r.preco_final is None


def _ruins(
    repo: RepositorioSinaisMemoria,
    candles: RepositorioCandlesMemoria,
    relogio: RelogioFixo,
    motor: MotorSinais,
    liq: Liquidador,
    inicio: int,
    n: int,
) -> None:
    for k in range(n):
        fim = T0 + (inicio + 2 * k) * M
        [s] = asyncio.run(motor.processar("BTCUSDT", janela_1m(fim=fim)))
        preco_final = "99" if k % 5 == 0 else "101"  # VENDA: 20% de acerto
        asyncio.run(
            candles.inserir([vela(s.entrada_t - S, "100"), vela(s.vencimento_t - S, preco_final)])
        )
        relogio.definir(s.vencimento_t + 3000)
        asyncio.run(liq.rodar_uma_vez())


def test_liquidador_desliga_publica_ruim_alerta_uma_vez_e_o_rearme_zera_a_janela() -> None:
    repo, candles, relogio, motor = _preparar()
    liq = Liquidador(repo, candles, _payout, relogio)
    _ruins(repo, candles, relogio, motor, liq, 30, 101)
    estado = asyncio.run(repo.estado("teste", "BTCUSDT", Expiracao.M1))
    assert estado is not None and not estado.ligada
    assert [a.nivel for a in asyncio.run(repo.alertas(10))] == ["desligamento"]
    [s] = asyncio.run(motor.processar("BTCUSDT", janela_1m(fim=T0 + 400 * M)))
    assert s.modo == SOMBRA
    relogio.definir(s.vencimento_t + 61_000)
    asyncio.run(liq.rodar_uma_vez())  # SEM_DADO: libera a combinação
    # Rearme (admin): a janela recomeça; os 100 antigos não desligam de novo
    from dataclasses import replace

    asyncio.run(
        repo.definir_estado(
            replace(estado, ligada=True, alerta_ativo=False, rearmado_em=T0 + 500 * M)
        )
    )
    _ruins(repo, candles, relogio, motor, liq, 500, 10)
    estado2 = asyncio.run(repo.estado("teste", "BTCUSDT", Expiracao.M1))
    assert estado2 is not None and estado2.ligada
