# mypy: ignore-errors
import asyncio
from collections.abc import Sequence

from sinais.core.dominio import Direcao, Expiracao
from sinais.core.tempo import RelogioFixo
from sinais.dados.modelos import Candle
from sinais.diario.repositorio import RepositorioDiarioMemoria
from sinais.diario.servico import LiquidadorDiario
from sinais.operacoes.estrategias import Candidato
from sinais.operacoes.liquidador import Liquidador
from sinais.operacoes.motor import MotorSinais
from sinais.operacoes.repositorio import RepositorioSinaisMemoria
from sinais.persistencia.memoria import RepositorioCandlesMemoria
from sinais.processos.liquidador import rodada
from sinais.processos.motor_sinais import ConsumidorSinais, aprovada_pelo_registro

from ..operacoes.apoio import T0, M, vela


class Falsa:
    """SIMULAÇÃO DE TESTE."""

    nome = "teste"
    so_sombra = False

    def avaliar(self, simbolo: str, velas: Sequence[Candle]) -> list[Candidato]:
        return [Candidato("teste", simbolo, Expiracao.M5, Direcao.COMPRA)]


def evento(i: int) -> dict[str, str]:
    return {"simbolo": "BTCUSDT", "intervalo_ms": str(M), "abertura": str(T0 + i * M)}


def test_consumidor_grava_so_minuto_recente_e_ignora_repetido() -> None:
    candles = RepositorioCandlesMemoria()
    asyncio.run(candles.inserir([vela(T0 + i * M, "100", M) for i in range(30)]))
    relogio = RelogioFixo(T0 + 30 * M + 1500)
    repo = RepositorioSinaisMemoria()
    c = ConsumidorSinais(
        ["BTCUSDT"], candles, MotorSinais([Falsa()], repo, lambda *_: False), relogio
    )
    asyncio.run(c.carregar())  # carrega até o minuto 29
    assert asyncio.run(c.processar([evento(29)])) == []  # já na janela
    asyncio.run(candles.inserir([vela(T0 + 30 * M, "101", M)]))
    relogio.definir(T0 + 31 * M + 1500)
    [s] = asyncio.run(c.processar([evento(30), {"lixo": "1"}, evento(30)]))
    assert s.decisao_t == T0 + 31 * M
    # minuto atrasado (fila acumulada) só atualiza a janela
    asyncio.run(candles.inserir([vela(T0 + 31 * M, "101", M)]))
    relogio.definir(T0 + 40 * M)
    assert asyncio.run(c.processar([evento(31)])) == []


def test_aprovada_so_o_campeao_registrado() -> None:
    aprovada = aprovada_pelo_registro(lambda s, e: "v3" if e == "15m" else None)
    assert aprovada("modelo_v2:v3", "BTCUSDT", "15m")
    assert not aprovada("modelo_v2:v2", "BTCUSDT", "15m")
    assert not aprovada("modelo_v2:v3", "BTCUSDT", "5m")
    assert not aprovada("situacao:S1:topo", "BTCUSDT", "15m")


def test_rodada_do_liquidador_isola_falhas() -> None:
    class Quebra:
        async def rodar_uma_vez(self) -> int:
            raise RuntimeError("x")

    async def payout(s: str, e: Expiracao) -> float:
        return 0.86

    rel = RelogioFixo(T0)
    diario = LiquidadorDiario(RepositorioDiarioMemoria(), RepositorioCandlesMemoria(), rel)
    sinais = Liquidador(RepositorioSinaisMemoria(), RepositorioCandlesMemoria(), payout, rel)
    assert asyncio.run(rodada(sinais, diario)) == (0, 0)
    assert asyncio.run(rodada(Quebra(), diario)) == (0, 0)  # type: ignore[arg-type]


def test_janela_so_avanca_depois_de_processar_com_sucesso() -> None:
    """Revisão: falha no motor não avança a janela (a nova tentativa recalcula o minuto)."""
    candles = RepositorioCandlesMemoria()
    asyncio.run(candles.inserir([vela(T0 + i * M, "100", M) for i in range(31)]))
    relogio = RelogioFixo(T0 + 31 * M + 1500)
    repo = RepositorioSinaisMemoria()
    motor = MotorSinais([Falsa()], repo, lambda *_: False)
    falhas = [1]
    original = motor.processar

    async def instavel(simbolo, velas):  # type: ignore[no-untyped-def]
        if falhas:
            falhas.pop()
            raise RuntimeError("banco caiu")
        return await original(simbolo, velas)

    motor.processar = instavel  # type: ignore[method-assign]
    c = ConsumidorSinais(["BTCUSDT"], candles, motor, RelogioFixo(T0 + 30 * M))
    asyncio.run(c.carregar())  # até o minuto 29
    c._relogio = relogio
    import pytest

    with pytest.raises(RuntimeError):
        asyncio.run(c.processar([evento(30)]))
    [s] = asyncio.run(c.processar([evento(30)]))  # a nova tentativa processa o mesmo minuto
    assert s.decisao_t == T0 + 31 * M


def test_gc_de_prints_orfaos_no_liquidador() -> None:
    from sinais.processos.liquidador import GC_PRINTS_MS, limpar_prints

    repo = RepositorioDiarioMemoria()
    asyncio.run(repo.salvar_print(1, "image/png", b"x", T0))
    assert asyncio.run(limpar_prints(repo, T0 + GC_PRINTS_MS)) == 0
    assert asyncio.run(limpar_prints(repo, T0 + GC_PRINTS_MS + 1)) == 1


def _consumidor_com_sombra(sombra):  # type: ignore[no-untyped-def]
    candles = RepositorioCandlesMemoria()
    asyncio.run(candles.inserir([vela(T0 + i * M, "100", M) for i in range(31)]))
    motor = MotorSinais([Falsa()], RepositorioSinaisMemoria(), lambda *_: False)
    c = ConsumidorSinais(["BTCUSDT"], candles, motor, RelogioFixo(T0 + 30 * M), sombra=sombra)
    asyncio.run(c.carregar())
    c._relogio = RelogioFixo(T0 + 31 * M + 1500)
    return c


def test_sombra_roda_depois_do_publico_e_falha_dela_nao_derruba() -> None:
    ordem: list[str] = []

    async def sombra(simbolo, velas):  # type: ignore[no-untyped-def]
        ordem.append("sombra")
        raise RuntimeError("fonte fora do ar")

    c = _consumidor_com_sombra(sombra)

    async def caso() -> list:  # type: ignore[type-arg]
        gravados = await c.processar([evento(30)])
        ordem.append("publico")
        await c.aguardar_sombras()
        return gravados

    assert len(asyncio.run(caso())) == 1
    assert ordem == ["publico", "sombra"]


def test_publico_nao_espera_a_sombra_com_futuros_fora_do_ar() -> None:
    async def sombra(simbolo, velas):  # type: ignore[no-untyped-def]
        await asyncio.Event().wait()  # espera as fontes que nunca vêm

    c = _consumidor_com_sombra(sombra)

    async def caso() -> None:
        gravados = await asyncio.wait_for(c.processar([evento(30)]), timeout=1.0)
        assert [s.decisao_t for s in gravados] == [T0 + 31 * M]
        assert len(c._sombras) == 1  # pendente, sem ter atrasado o público
        c.cancelar_sombras()
        await c.aguardar_sombras()
        assert not c._sombras

    asyncio.run(caso())
