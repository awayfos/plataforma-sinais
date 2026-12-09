# mypy: ignore-errors
import json
from decimal import Decimal

from sinais.api.livro_ws import MAX_RECENTES, EstadoLivro, negocio_json
from sinais.dados.vela_formacao import Negocio


def n(i: int, maker: bool = False) -> Negocio:
    return Negocio(i, Decimal("100.50"), Decimal("0.2"), 1000 + i, maker)


def test_lado_e_o_do_agressor() -> None:
    assert negocio_json(n(1, maker=True)) == {
        "id": 1, "t": 1001, "p": "100.5", "q": "0.2", "lado": "venda",
    }  # fmt: skip
    assert negocio_json(n(2))["lado"] == "compra"


def test_recentes_limitados_repetidos_descartados_e_descarga() -> None:
    e = EstadoLivro(("ETHUSDT",))
    for i in range(MAX_RECENTES + 10):
        e.adicionar_negocio("ETHUSDT", n(i))
    e.adicionar_negocio("ETHUSDT", n(5))  # repetido
    e.adicionar_negocio("XRPUSDT", n(1))  # símbolo desconhecido
    r = e.recentes("ETHUSDT")
    assert len(r) == MAX_RECENTES and r[-1]["id"] == MAX_RECENTES + 9
    novos = e.descarregar()
    assert list(novos) == ["ETHUSDT"] and len(novos["ETHUSDT"]) == MAX_RECENTES
    assert e.descarregar() == {}
    assert e.recentes("XRPUSDT") == []


def test_livro_guarda_o_ultimo() -> None:
    e = EstadoLivro()
    p = json.dumps({"simbolo": "ETHUSDT", "t": 1, "bids": [["1", "1"]], "asks": []})
    assert e.definir_livro(p) == ("ETHUSDT", {"t": 1, "bids": [["1", "1"]], "asks": []})
    assert e.livro("ETHUSDT")["t"] == 1 and e.livro("BTCUSDT") is None
    for ruim in ("{", "[]", json.dumps({"simbolo": 1, "t": 1, "bids": [], "asks": []})):
        assert e.definir_livro(ruim) is None
