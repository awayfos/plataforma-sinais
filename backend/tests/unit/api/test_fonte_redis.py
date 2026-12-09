"""Fan-out do Redis Streams: o ponto de leitura é um ID concreto, nunca ``$`` a cada XREAD.

Com ``$`` repetido, uma entrada que chega entre o fim de um XREAD (resposta vazia ao estourar o
``block``) e o início do seguinte nunca era lida: o cliente já inscrito não recebia a mensagem.
"""

import asyncio
from types import SimpleNamespace
from typing import Any

from sinais.api.eventos_redis import fonte_redis
from sinais.api.ws_canais import Distribuidor
from sinais.eventos.contratos import STREAM_ANALISE_ATUALIZADA, STREAM_CANDLE_FECHADO


def _n(id_: str) -> int:
    return int(id_.split("-")[0])


class RedisFalso:
    """XREAD com a semântica real: ``$`` vale "o último ID no momento da chamada"."""

    def __init__(self) -> None:
        self.entradas: dict[str, list[tuple[str, dict[str, str]]]] = {}
        self.pedidos: list[dict[str, str]] = []
        self.na_janela: list[tuple[str, str, dict[str, str]]] = []

    def adicionar(self, stream: str, id_: str, campos: dict[str, str]) -> None:
        self.entradas.setdefault(stream, []).append((id_, campos))

    async def xrevrange(self, stream: str, count: int) -> list[tuple[str, dict[str, str]]]:
        return list(reversed(self.entradas.get(stream, [])))[:count]

    async def xread(self, streams: dict[str, str], count: int, block: int) -> Any:
        self.pedidos.append(dict(streams))
        resolvidos = {
            s: (self.entradas.get(s, [("0-0", {})])[-1][0] if i == "$" else i)
            for s, i in streams.items()
        }
        saida = [
            (s, [e for e in self.entradas.get(s, []) if _n(e[0]) > _n(i)])
            for s, i in resolvidos.items()
        ]
        saida = [(s, es) for s, es in saida if es]
        if saida:
            return saida
        await asyncio.sleep(0)  # o block estoura; a entrada chega ANTES do XREAD seguinte
        for stream, id_, campos in self.na_janela:
            self.adicionar(stream, id_, campos)
        self.na_janela.clear()
        return None


async def _roda() -> tuple[RedisFalso, list[Any]]:
    redis = RedisFalso()
    redis.adicionar(STREAM_ANALISE_ATUALIZADA, "1-0", {"simbolo": "BTCUSDT", "analise": "{}"})
    d = Distribuidor()
    a = d.novo_assinante()
    d.assinar(a, "analise:BTCUSDT")
    servicos = SimpleNamespace(distribuidor=d, campeao=None, velas=None)
    fonte = fonte_redis(redis, bloqueio_ms=1)
    tarefa = asyncio.create_task(fonte(servicos))  # type: ignore[arg-type]
    await asyncio.wait_for(fonte.pronta.wait(), 5)
    redis.na_janela.append(
        (STREAM_ANALISE_ATUALIZADA, "2-0", {"simbolo": "BTCUSDT", "analise": '{"n": 2}'})
    )
    recebida = await asyncio.wait_for(a.fila.get(), 5)
    tarefa.cancel()
    await asyncio.wait([tarefa])
    return redis, [recebida]


def test_entrada_na_janela_entre_dois_xread_nao_se_perde() -> None:
    redis, recebidas = asyncio.run(_roda())
    assert '"n":2' in recebidas[0]
    # nenhum pedido usa "$": o ponto de leitura começou no último ID existente
    assert all("$" not in p.values() for p in redis.pedidos)
    assert redis.pedidos[0][STREAM_ANALISE_ATUALIZADA] == "1-0"
    assert redis.pedidos[0][STREAM_CANDLE_FECHADO] == "0-0"
