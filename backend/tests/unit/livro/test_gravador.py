"""Gravador: streams combinados de spot e futuros e fotografias REST periódicas."""

import asyncio
import json
from pathlib import Path

from sinais.core.tempo import RelogioFixo
from sinais.livro.escritor import EscritorHorario, ler_arquivo
from sinais.livro.gravador import ConfigLivro, GravadorLivro, carregar_config_livro, urls_streams

T0 = 1795575600000


def test_urls_dos_streams() -> None:
    cfg = carregar_config_livro({"SINAIS_LIVRO_SIMBOLOS": "BTCUSDT,ethusdt"})
    spot, fut = urls_streams(cfg)
    assert spot == (
        "wss://data-stream.binance.vision/stream?streams=btcusdt@depth20@100ms/ethusdt@depth20@100ms"
    )
    assert fut is not None and fut.startswith("wss://fstream.binance.com/stream?streams=btcusdt@")
    sem = carregar_config_livro({"SINAIS_LIVRO_FUTUROS": "0"})
    assert urls_streams(sem)[1] is None
    assert sem.limite_bytes == 20 * 10**9


def test_mensagens_e_fotografias_vao_para_o_arquivo(tmp_path: Path) -> None:
    rel = RelogioFixo(T0)
    escritor = EscritorHorario(tmp_path, "livro", 10**9, rel)
    pedidos: list[str] = []

    async def buscar(url: str) -> object:
        pedidos.append(url)
        return {"lastUpdateId": 1, "bids": [["1", "1"]], "asks": []}

    g = GravadorLivro(ConfigLivro(simbolos=("BTCUSDT",)), escritor, buscar)
    msg = {"stream": "btcusdt@depth20@100ms", "data": {"lastUpdateId": 9, "bids": [], "asks": []}}
    asyncio.run(g.ao_mensagem("spot", json.dumps(msg)))
    asyncio.run(g.ao_mensagem("futuros", "não é json"))  # ignorada, sem derrubar
    asyncio.run(g.fotografar())
    escritor.fechar()
    [arq] = list(tmp_path.glob("*.jsonl.gz"))
    linhas = ler_arquivo(arq)
    assert linhas[0] == {"r": T0, "o": "spot", "s": "btcusdt@depth20@100ms", "d": msg["data"]}
    assert {x["o"] for x in linhas[1:]} == {"rest:spot", "rest:futuros"}
    assert any("api/v3/depth?symbol=BTCUSDT&limit=1000" in u for u in pedidos)
    assert any("fapi/v1/depth?symbol=BTCUSDT&limit=1000" in u for u in pedidos)
    assert g.recebidas == 1 and g.descartadas == 1
