# mypy: ignore-errors
import pytest

httpx = pytest.importorskip("httpx")

from sinais.vantagem.gravar_janela import CODIGO_BLOQUEADO, codigo_de_saida  # noqa: E402


def _erro(status: int) -> "httpx.HTTPStatusError":
    req = httpx.Request("GET", "https://fapi.binance.com/x")
    return httpx.HTTPStatusError("x", request=req, response=httpx.Response(status, request=req))


def test_451_vira_codigo_de_bloqueio_e_outros_erros_nao() -> None:
    assert codigo_de_saida(_erro(451)) == CODIGO_BLOQUEADO == 3
    assert codigo_de_saida(_erro(500)) is None
    assert codigo_de_saida(RuntimeError("x")) is None
