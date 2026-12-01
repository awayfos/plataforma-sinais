"""Gravador do livro de ofertas da Binance (pesquisa futura; não alimenta sinais).

- Streams ``<símbolo>@depth20@100ms`` (20 níveis a cada 100 ms) do spot e dos futuros
  perpétuos USDⓈ-M, cada um numa conexão de streams combinados (reconexão e renovação antes de
  24 h pelo mesmo consumidor do coletor).
- A cada ``snapshot_min`` minutos, uma fotografia REST mais funda (1000 níveis) de cada mercado.
- Tudo vai para arquivos horários ``livro-AAAAMMDDTHH-*.jsonl.gz`` (``EscritorHorario``), com
  teto de tamanho (padrão 20 GB). Linha: ``{"r": recebido_ms, "o": origem, "s": stream, "d": …}``.

Execução: ``python -m sinais.processos.gravador_livro`` (perfil ``pesquisa`` do compose de
produção).
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass

from sinais.livro.escritor import EscritorHorario
from sinais.logs import obter_logger

_log = obter_logger(__name__)
type Buscar = Callable[[str], Awaitable[object]]


@dataclass(frozen=True, slots=True)
class ConfigLivro:
    simbolos: tuple[str, ...] = ("BTCUSDT", "ETHUSDT")
    diretorio: str = "/dados/livro"
    limite_bytes: int = 20 * 10**9
    futuros: bool = True
    spot_ws: str = "wss://data-stream.binance.vision"
    futuros_ws: str = "wss://fstream.binance.com"
    spot_rest: str = "https://data-api.binance.vision"
    futuros_rest: str = "https://fapi.binance.com"
    snapshot_min: int = 15


def carregar_config_livro(env: Mapping[str, str]) -> ConfigLivro:
    p = ConfigLivro()
    simbolos = tuple(
        s.strip().upper() for s in env.get("SINAIS_LIVRO_SIMBOLOS", "").split(",") if s.strip()
    )
    return ConfigLivro(
        simbolos=simbolos or p.simbolos,
        diretorio=env.get("SINAIS_LIVRO_DIR", p.diretorio),
        limite_bytes=int(float(env.get("SINAIS_LIVRO_LIMITE_GB", "20")) * 10**9),
        futuros=env.get("SINAIS_LIVRO_FUTUROS", "1") not in ("0", "false", "nao"),
        spot_ws=env.get("SINAIS_LIVRO_SPOT_WS", p.spot_ws),
        futuros_ws=env.get("SINAIS_LIVRO_FUTUROS_WS", p.futuros_ws),
        spot_rest=env.get("SINAIS_LIVRO_SPOT_REST", p.spot_rest),
        futuros_rest=env.get("SINAIS_LIVRO_FUTUROS_REST", p.futuros_rest),
        snapshot_min=int(env.get("SINAIS_LIVRO_SNAPSHOT_MIN", "15")),
    )


def urls_streams(cfg: ConfigLivro) -> tuple[str, str | None]:
    nomes = "/".join(f"{s.lower()}@depth20@100ms" for s in cfg.simbolos)
    spot = f"{cfg.spot_ws.rstrip('/')}/stream?streams={nomes}"
    fut = f"{cfg.futuros_ws.rstrip('/')}/stream?streams={nomes}" if cfg.futuros else None
    return spot, fut


class GravadorLivro:
    def __init__(self, cfg: ConfigLivro, escritor: EscritorHorario, buscar: Buscar) -> None:
        self._cfg = cfg
        self._escritor = escritor
        self._buscar = buscar
        self.recebidas = 0
        self.descartadas = 0

    async def ao_mensagem(self, origem: str, texto: str) -> None:
        try:
            msg = json.loads(texto)
            stream, dados = msg["stream"], msg["data"]
        except (ValueError, KeyError, TypeError):
            self.descartadas += 1
            return
        self.recebidas += 1
        self._escritor.escrever({"o": origem, "s": stream, "d": dados})

    async def fotografar(self) -> None:
        mercados = [("spot", f"{self._cfg.spot_rest.rstrip('/')}/api/v3/depth")]
        if self._cfg.futuros:
            mercados.append(("futuros", f"{self._cfg.futuros_rest.rstrip('/')}/fapi/v1/depth"))
        for nome, base in mercados:
            for s in self._cfg.simbolos:
                try:
                    dados = await self._buscar(f"{base}?symbol={s}&limit=1000")
                except Exception as erro:  # noqa: BLE001 - uma fotografia perdida não para nada
                    _log.warning(
                        "livro.fotografia_falhou",
                        extra={"campos": {"mercado": nome, "erro": type(erro).__name__}},
                    )
                    continue
                self._escritor.escrever({"o": f"rest:{nome}", "s": s, "d": dados})

    async def fotografias(self, parar: asyncio.Event) -> None:  # pragma: no cover - laço de I/O
        while not parar.is_set():
            await self.fotografar()
            try:
                await asyncio.wait_for(parar.wait(), self._cfg.snapshot_min * 60)
            except TimeoutError:
                pass
