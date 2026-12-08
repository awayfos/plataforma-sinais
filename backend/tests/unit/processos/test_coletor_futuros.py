# mypy: ignore-errors
import asyncio
import json

from sinais.core.tempo import RelogioFixo
from sinais.dados.futuros import Funding, Metrica, OiInstantaneo, VelaFuturos
from sinais.persistencia.repositorio_futuros import RepositorioFuturosMemoria
from sinais.processos.coletor_futuros import (
    LOTE_MARK,
    ColetorFuturos,
    nomes_streams_futuros,
)

M = 60_000
T0 = 1_795_575_600_000  # alinhado a 5 min
S = "ETHUSDT"


def vela(t: int, simbolo: str = S) -> VelaFuturos:
    return VelaFuturos(simbolo, t, 1, 2, 0.5, 1.5, 10, 4, 7)


class FonteFalsa:
    """Devolve também a vela em formação, como o REST real."""

    def __init__(self, agora: int) -> None:
        self.agora = agora
        self.pedidos: list[tuple[str, int, int]] = []
        self.falhar = False

    async def _v(self, nome: str, simbolo: str, inicio: int, fim: int) -> list[VelaFuturos]:
        self.pedidos.append((nome, inicio, fim))
        if self.falhar:
            raise RuntimeError("rede")
        fim_real = self.agora - self.agora % M + M  # inclui a em formação
        return [vela(t, simbolo) for t in range(inicio - inicio % M, fim_real, M) if t >= inicio][
            :1500
        ]

    async def klines(self, simbolo: str, inicio: int, fim: int) -> list[VelaFuturos]:
        return await self._v("klines", simbolo, inicio, fim)

    async def premio(self, simbolo: str, inicio: int, fim: int) -> list[VelaFuturos]:
        return await self._v("premio", simbolo, inicio, fim)

    async def funding(self, simbolo: str, inicio: int) -> list[Funding]:
        # um liquidado e um "futuro" (não pode entrar)
        return [
            Funding(simbolo, self.agora - 1000, 1e-4),
            Funding(simbolo, self.agora + 1000, 2e-4),
        ]

    async def oi_instantaneo(self, simbolo: str) -> OiInstantaneo:
        return OiInstantaneo(simbolo, self.agora, 5.0)

    async def metricas(self, simbolo: str, observado_em: int, limite: int = 12) -> list[Metrica]:
        return [Metrica(simbolo, T0 - i * 5 * M, 1, 2, 3, 4, 5, observado_em) for i in range(3)]


def montar(agora: int = T0 + 7 * M + 5000):
    rel = RelogioFixo(agora)
    fonte, repo = FonteFalsa(agora), RepositorioFuturosMemoria()
    return ColetorFuturos([S], fonte, repo, rel), fonte, repo, rel


def test_velas_so_fechadas_e_sem_a_em_formacao() -> None:
    c, _, repo, _ = montar()
    asyncio.run(c.sincronizar_velas())
    ultimo = asyncio.run(repo.ultimo_instante("klines", S))
    assert ultimo == T0 + 6 * M  # a vela de T0+7M ainda está em formação
    assert asyncio.run(repo.ultimo_instante("premio", S)) == ultimo


def test_lacuna_preenchida_a_partir_do_ultimo_gravado_sem_repetir() -> None:
    c, fonte, repo, rel = montar()
    asyncio.run(repo.inserir("klines", [vela(T0 + 2 * M)]))
    asyncio.run(c.ao_reconectar())
    klines = asyncio.run(repo.listar("klines", S, T0, T0 + 99 * M))
    assert [v.abertura for v in klines] == [T0 + i * M for i in range(2, 7)]
    assert ("klines", T0 + 3 * M, T0 + 7 * M) in fonte.pedidos
    antes = len(fonte.pedidos)
    rel.avancar(M)  # um minuto depois: só a vela nova
    asyncio.run(c.sincronizar_velas())
    assert asyncio.run(repo.ultimo_instante("klines", S)) == T0 + 7 * M
    assert fonte.pedidos[antes][1] == T0 + 7 * M


def test_funding_futuro_nao_entra_e_metricas_so_novas() -> None:
    c, _, repo, _ = montar()
    asyncio.run(c.sincronizar_funding())
    f = asyncio.run(repo.listar("funding", S, 0, 10**15))
    assert [x.taxa for x in f] == [1e-4]
    asyncio.run(c.sincronizar_metricas())
    assert len(asyncio.run(repo.listar("metricas", S, 0, 10**15))) == 3
    asyncio.run(c.sincronizar_metricas())  # repetir não duplica
    assert len(asyncio.run(repo.listar("metricas", S, 0, 10**15))) == 3


def test_ciclo_a_cada_minuto_e_5_min() -> None:
    c, fonte, repo, _ = montar()
    asyncio.run(c.ciclo(T0 + 6 * M))  # minuto não múltiplo de 5: sem métricas/funding
    assert asyncio.run(repo.ultimo_instante("metricas", S)) is None
    assert asyncio.run(repo.ultimo_instante("oi", S)) is not None
    asyncio.run(c.ciclo(T0 + 5 * M))
    assert asyncio.run(repo.ultimo_instante("metricas", S)) is not None
    assert asyncio.run(repo.ultimo_instante("funding", S)) is not None


def _mark(t: int, simbolo: str = S) -> str:
    return json.dumps(
        {"stream": "x", "data": {"e": "markPriceUpdate", "E": t, "s": simbolo, "p": "1", "i": "1",
                                 "P": "1", "r": "0.0001", "T": t + 1000}}
    )  # fmt: skip


def test_mark_em_lote_e_liquidacao_imediata() -> None:
    c, _, repo, rel = montar()
    asyncio.run(c.ao_mensagem(_mark(T0)))  # primeiro: grava (lote vencido)
    rel.avancar(500)
    asyncio.run(c.ao_mensagem(_mark(T0 + 1000)))
    assert len(asyncio.run(repo.listar("mark", S, 0, 10**15))) == 1  # o 2º espera o lote
    rel.avancar(int(LOTE_MARK * 1000))
    asyncio.run(c.ao_mensagem(_mark(T0 + 3000)))
    assert len(asyncio.run(repo.listar("mark", S, 0, 10**15))) == 3
    liq = {"e": "forceOrder", "E": T0, "o": {"s": S, "S": "SELL", "q": "1", "p": "2", "ap": "2",
                                             "z": "1", "T": T0}}  # fmt: skip
    asyncio.run(c.ao_mensagem(json.dumps(liq)))
    assert len(asyncio.run(repo.listar("liquidacoes", S, 0, 10**15))) == 1


def test_mensagens_ruins_e_de_outro_simbolo_sao_ignoradas() -> None:
    c, _, repo, _ = montar()
    for texto in ("{", json.dumps({"e": "markPriceUpdate"}), _mark(T0, "XRPUSDT"), '{"e":"x"}'):
        asyncio.run(c.ao_mensagem(texto))
    assert c.descartadas == 2
    assert asyncio.run(repo.ultimo_instante("mark", S)) is None


def test_falha_ao_gravar_mark_nao_perde_o_lote() -> None:
    c, _, repo, rel = montar()
    original = repo.inserir

    async def quebrado(tipo, itens):
        raise RuntimeError("banco")

    repo.inserir = quebrado  # type: ignore[method-assign]
    c._marks = []  # noqa: SLF001
    try:
        asyncio.run(c.ao_mensagem(_mark(T0)))
    except RuntimeError:
        pass
    repo.inserir = original  # type: ignore[method-assign]
    asyncio.run(c.gravar_marks())
    assert len(asyncio.run(repo.listar("mark", S, 0, 10**15))) == 1


def test_nomes_dos_streams() -> None:
    assert nomes_streams_futuros(["ETHUSDT"]) == ["ethusdt@markPrice@1s", "ethusdt@forceOrder"]
