"""Calibração ao vivo da amplitude: previsões pendentes, resolução e cobertura de 30 dias."""

import asyncio
from decimal import Decimal

from sinais.api import esquemas as e
from sinais.dados.modelos import Candle
from sinais.persistencia.cobertura_amplitude import (
    ArmazemCoberturaMemoria,
    RastreadorAmplitude,
    dia_de,
    ultimos_dias,
)

T0 = 1795575600000  # alinhado à hora e a 15 min
M = 60_000


def vela(i: int, o: float, h: float, lo: float, c: float) -> Candle:
    d = Decimal
    return Candle(
        "BTCUSDT", M, T0 + i * M, d(str(o)), d(str(h)), d(str(lo)), d(str(c)), d("1"), d("1"), 1,
        d("1"), "binance",
    )  # fmt: skip


def amplitude(
    abs_: tuple[float, float] = (1.0, 10.0), rng: tuple[float, float] = (2.0, 20.0)
) -> e.AmplitudeProximoCandle:
    def q(lo: float, hi: float) -> e.QuantisAmplitude:
        return e.QuantisAmplitude(q10=lo, q25=lo, q50=(lo + hi) / 2, q75=hi, q90=hi)

    cob = e.CoberturaAmplitude(
        amostras=0, acerto=None, acerto_faixa=None, calibrado=False, janela_dias=30,
        minimo_amostras=300, texto="calibrando (n<300)",
    )  # fmt: skip
    itens = [
        e.AmplitudeTempo(
            tempo=t,
            amplitude=q(*abs_),
            faixa=q(*rng),
            regime="normal",
            percentil_volatilidade=50.0,
            cobertura=cob,
            texto="x",
        )  # fmt: skip
        for t in ("1m", "5m", "15m")
    ]
    return e.AmplitudeProximoCandle(itens=itens, limiar_empate=5.0, aviso="a")


def novo() -> tuple[RastreadorAmplitude, ArmazemCoberturaMemoria]:
    arm = ArmazemCoberturaMemoria()
    return RastreadorAmplitude(arm), arm


def test_dias_da_janela_de_30_dias() -> None:
    dias = ultimos_dias(T0)
    assert len(dias) == 30 and dias[0] == dia_de(T0) and len(set(dias)) == 30


def test_previsao_de_1m_e_resolvida_quando_o_candle_fecha() -> None:
    async def caso() -> None:
        r, arm = novo()
        velas = [
            vela(0, 100, 101, 99, 100),
            vela(1, 100, 106, 98, 105),  # |c−o| = 5 e máx−mín = 8: dentro de [1,10] e [2,20]
            vela(2, 105, 122, 104, 120),  # |c−o| = 15 (fora) e máx−mín = 18 (dentro)
        ]
        a = amplitude()
        await r.avancar("BTCUSDT", velas[:1], a)
        pend = await arm.pendente("BTCUSDT", "1m")
        assert pend == {"t_abre": T0 + M, "abs": [1.0, 10.0], "rng": [2.0, 20.0]}
        assert (await r.cobertura("BTCUSDT", T0))["1m:abs"] == (0, 0)  # ainda não fechou
        await r.avancar("BTCUSDT", velas[:2], a)
        await r.avancar("BTCUSDT", velas[:3], a)
        cob = await r.cobertura("BTCUSDT", T0 + 3 * M)
        assert cob["1m:abs"] == (2, 1)
        assert cob["1m:rng"] == (2, 2)
        assert cob["5m:abs"] == (0, 0) and cob["15m:rng"] == (0, 0)

    asyncio.run(caso())


def test_previsao_de_5m_so_e_emitida_na_abertura_alinhada_e_resolvida_ao_fechar() -> None:
    async def caso() -> None:
        r, arm = novo()
        velas = [vela(i, 100, 101, 99, 100) for i in range(10)]
        velas[5] = vela(5, 100, 101, 99, 100)
        velas[6] = vela(6, 100, 100.5, 95, 100)  # mínima 95
        velas[7] = vela(7, 100, 112, 99, 100)  # máxima 112
        velas[9] = vela(9, 100, 104, 99, 104)  # fecha em 104: |c−o| = 4
        a = amplitude()
        for i in range(10):
            await r.avancar("BTCUSDT", velas[: i + 1], a)
            pend5 = await arm.pendente("BTCUSDT", "5m")
            if i < 4:
                assert pend5 is None  # fora da abertura alinhada: nada emitido
        cob = await r.cobertura("BTCUSDT", T0 + 10 * M)
        assert cob["5m:abs"] == (1, 1)  # 4 ∈ [1, 10]
        assert cob["5m:rng"] == (1, 1)  # 112 − 95 = 17 ∈ [2, 20]

    asyncio.run(caso())


def test_fora_do_intervalo_nao_conta_como_acerto() -> None:
    async def caso() -> None:
        r, _ = novo()
        velas = [vela(0, 100, 101, 99, 100), vela(1, 100, 130, 99, 125)]  # |c−o| = 25, faixa = 31
        a = amplitude()
        await r.avancar("BTCUSDT", velas[:1], a)
        await r.avancar("BTCUSDT", velas[:2], a)
        cob = await r.cobertura("BTCUSDT", T0 + 2 * M)
        assert cob["1m:abs"] == (0 + 1, 0) and cob["1m:rng"] == (1, 0)

    asyncio.run(caso())


def test_candle_com_lacuna_nao_entra_na_contagem() -> None:
    async def caso() -> None:
        r, arm = novo()
        velas = [vela(i, 100, 101, 99, 100) for i in range(10) if i != 7]
        a = amplitude()
        for fim in (5, 9):  # emite em T0+5M e tenta resolver em T0+10M sem o minuto 7
            await r.avancar("BTCUSDT", [v for v in velas if v.abertura < T0 + fim * M], a)
        await r.avancar("BTCUSDT", velas, a)
        cob = await r.cobertura("BTCUSDT", T0 + 10 * M)
        assert cob["5m:abs"] == (0, 0)
        pend = await arm.pendente("BTCUSDT", "5m")
        assert pend is not None and pend["t_abre"] == T0 + 10 * M  # a antiga saiu; a nova entrou

    asyncio.run(caso())


def test_sem_amplitude_nada_e_registrado() -> None:
    async def caso() -> None:
        r, arm = novo()
        await r.avancar("BTCUSDT", [vela(0, 100, 101, 99, 100)], None)
        assert await arm.pendente("BTCUSDT", "1m") is None
        await r.avancar("BTCUSDT", [], amplitude())  # sem velas: ignora
        assert await arm.pendente("BTCUSDT", "1m") is None

    asyncio.run(caso())


def test_so_os_ultimos_30_dias_entram_na_cobertura() -> None:
    async def caso() -> None:
        r, arm = novo()
        antigo = dia_de(T0 - 40 * 86_400_000)
        await arm.somar("BTCUSDT", "5m", "abs", antigo, 500, 400)
        await arm.somar("BTCUSDT", "5m", "abs", dia_de(T0 - 5 * 86_400_000), 120, 96)
        cob = await r.cobertura("BTCUSDT", T0)
        assert cob["5m:abs"] == (120, 96)
        assert (await r.cobertura("ETHUSDT", T0))["5m:abs"] == (0, 0)  # por ativo

    asyncio.run(caso())
