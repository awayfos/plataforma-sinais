"""Escrita em arquivos horários comprimidos (JSON Lines + gzip), com rotação e teto de tamanho.

- Cada linha: o registro recebido mais ``r`` (instante local de recebimento, ms UTC).
- O arquivo da hora corrente fica como ``*.jsonl.gz.parcial``; na virada da hora ele é fechado e
  renomeado para ``*.jsonl.gz`` (só arquivos completos têm o nome final).
- Na partida, ``.parcial`` deixados por uma queda são finalizados como estão; ``ler_arquivo``
  aproveita o conteúdo até onde o gzip estiver íntegro.
- Teto: depois de cada rotação, apaga os arquivos finalizados mais antigos até o total caber em
  ``limite_bytes`` (o mais novo finalizado nunca é apagado). Só arquivos com o ``prefixo``.
"""

from __future__ import annotations

import gzip
import json
import zlib
from datetime import UTC, datetime
from pathlib import Path
from typing import IO, Any

from sinais.core.tempo import Relogio
from sinais.logs import obter_logger

_log = obter_logger(__name__)
HORA_MS = 3_600_000
FINAL = ".jsonl.gz"
PARCIAL = FINAL + ".parcial"


def ler_arquivo(caminho: Path) -> list[Any]:
    """Lê um arquivo (mesmo truncado): devolve as linhas JSON completas."""
    d = zlib.decompressobj(zlib.MAX_WBITS | 16)
    dados = b""
    bruto = caminho.read_bytes()
    try:
        while bruto:
            dados += d.decompress(bruto)
            bruto = d.unused_data
            if bruto:
                d = zlib.decompressobj(zlib.MAX_WBITS | 16)
    except zlib.error:
        pass
    saida = []
    for linha in dados.decode(errors="replace").split("\n"):
        if not linha.strip():
            continue
        try:
            saida.append(json.loads(linha))
        except ValueError:
            break  # última linha cortada
    return saida


class EscritorHorario:
    def __init__(self, diretorio: Path, prefixo: str, limite_bytes: int, relogio: Relogio) -> None:
        self._dir = Path(diretorio)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._prefixo = prefixo
        self._limite = limite_bytes
        self._relogio = relogio
        self._arquivo: IO[str] | None = None
        self._caminho: Path | None = None
        self._hora: int | None = None
        for parcial in sorted(self._dir.glob(f"{prefixo}-*{PARCIAL}")):
            parcial.rename(parcial.with_name(parcial.name.removesuffix(".parcial")))
            _log.warning("livro.parcial_recuperado", extra={"campos": {"arquivo": parcial.name}})
        self._aplicar_teto()

    def _abrir(self, agora: int) -> None:
        self._hora = agora - agora % HORA_MS
        rotulo = datetime.fromtimestamp(self._hora / 1000, UTC).strftime("%Y%m%dT%H")
        self._caminho = self._dir / f"{self._prefixo}-{rotulo}-{agora}{PARCIAL}"
        self._arquivo = gzip.open(self._caminho, "wt", encoding="utf-8", compresslevel=6)  # noqa: SIM115

    def _finalizar(self) -> None:
        if self._arquivo is None or self._caminho is None:
            return
        self._arquivo.close()
        self._caminho.rename(self._caminho.with_name(self._caminho.name.removesuffix(".parcial")))
        self._arquivo = self._caminho = self._hora = None

    def _aplicar_teto(self) -> None:
        finais = sorted(self._dir.glob(f"{self._prefixo}-*{FINAL}"), key=lambda p: p.name)
        total = sum(p.stat().st_size for p in finais)
        while len(finais) > 1 and total > self._limite:
            velho = finais.pop(0)
            total -= velho.stat().st_size
            velho.unlink()
            _log.info("livro.apagado_por_teto", extra={"campos": {"arquivo": velho.name}})

    def escrever(self, registro: dict[str, Any]) -> None:
        agora = self._relogio.agora_ms()
        if self._hora is not None and agora - self._hora >= HORA_MS:
            self._finalizar()
            self._aplicar_teto()
        if self._arquivo is None:
            self._abrir(agora)
        assert self._arquivo is not None  # noqa: S101 - aberto logo acima
        self._arquivo.write(json.dumps({"r": agora, **registro}, separators=(",", ":")) + "\n")

    def fechar(self) -> None:
        self._finalizar()
        self._aplicar_teto()
