# mypy: ignore-errors
import json

import pytest

from sinais.livro.ao_vivo import ErroLivro, Estrangulador, canal_livro, de_depth, para_payload


def msg(bids, asks, stream="ethusdt@depth20@100ms") -> str:
    return json.dumps({"stream": stream, "data": {"lastUpdateId": 1, "bids": bids, "asks": asks}})


def test_depth_vira_simbolo_e_lados_ordenados() -> None:
    s, b, a = de_depth(msg([["100", "1"], ["99.5", "2"]], [["100.5", "3"], ["101", "1"]]))
    assert (s, b[0], a[0]) == ("ETHUSDT", ["100", "1"], ["100.5", "3"])
    assert json.loads(para_payload(s, 7, b, a)) == {
        "versao": "1", "simbolo": "ETHUSDT", "t": 7, "bids": b, "asks": a,
    }  # fmt: skip
    assert canal_livro("ETHUSDT") == "livro:ETHUSDT"


def test_so_20_niveis_e_outros_streams_sao_ignorados() -> None:
    bids = [[str(100 - i), "1"] for i in range(30)]
    _, b, _ = de_depth(msg(bids, [["200", "1"]]))
    assert len(b) == 20
    assert de_depth(msg([], [], stream="ethusdt@aggTrade")) is None


@pytest.mark.parametrize(
    "texto",
    [
        "{",
        "[]",
        json.dumps({"data": {}}),
        json.dumps({"stream": "x@depth20", "data": 1}),
        msg("x", []),
        msg([["a", "1"]], []),
        msg([["100"]], []),
        msg([["-1", "1"]], []),
        msg([["100", "1"], ["101", "1"]], []),  # bids fora de ordem
        msg([["100", "1"]], [["99", "1"]]),  # cruzado
    ],
)
def test_depth_invalido(texto: str) -> None:
    with pytest.raises(ErroLivro):
        de_depth(texto)


def test_estrangulador_250ms_por_simbolo() -> None:
    e = Estrangulador()
    assert e.permite("A", 1000) and not e.permite("A", 1100) and not e.permite("A", 1249)
    assert e.permite("B", 1100)  # outro símbolo
    assert e.permite("A", 1250)
    assert e.permite("A", 0)  # relógio voltou: não trava


def test_publicador_estrangula_filtra_simbolo_e_conta_descartes() -> None:
    import asyncio

    from sinais.core.tempo import RelogioFixo
    from sinais.livro.ao_vivo import PublicadorLivro, nomes_streams_livro

    saida: list[tuple[str, str]] = []

    async def publicar(canal: str, payload: str) -> None:
        saida.append((canal, payload))

    rel = RelogioFixo(10_000)
    p = PublicadorLivro(["ETHUSDT"], publicar, rel)
    bom = msg([["100", "1"]], [["101", "1"]])

    async def roda() -> None:
        await p.ao_mensagem(bom)
        rel.avancar(100)
        await p.ao_mensagem(bom)  # dentro dos 250 ms
        rel.avancar(150)
        await p.ao_mensagem(bom)
        await p.ao_mensagem(msg([["1", "1"]], [["2", "1"]], stream="btcusdt@depth20@100ms"))
        await p.ao_mensagem(msg([], [], stream="ethusdt@aggTrade"))
        await p.ao_mensagem("{")

    asyncio.run(roda())
    assert [c for c, _ in saida] == ["livro:ETHUSDT", "livro:ETHUSDT"]
    assert json.loads(saida[1][1])["t"] == 10_250
    assert (p.publicadas, p.descartadas) == (2, 1)
    assert nomes_streams_livro(["ETHUSDT"]) == ["ethusdt@depth20@100ms"]
