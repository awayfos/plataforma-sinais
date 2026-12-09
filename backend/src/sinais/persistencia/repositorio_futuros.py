"""Repositório dos derivativos ao vivo: um só contrato para todos os tipos (Fase 18).

Cada tipo é um dataclass de ``sinais.dados.futuros`` com um campo de tempo (ms UTC) que vira a
coluna ``timestamptz`` da tabela; os demais campos são colunas de mesmo nome. Inserção idempotente
(``ON CONFLICT DO NOTHING``): reprocessar uma janela do REST nunca altera o que já foi gravado.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, fields
from typing import Any, Literal, Protocol

from sinais.core.tempo import InstanteMs
from sinais.dados.futuros import (
    Funding,
    Liquidacao,
    MarkPrice,
    Metrica,
    OiInstantaneo,
    VelaFuturos,
)

type Tipo = Literal["klines", "premio", "funding", "metricas", "oi", "mark", "liquidacoes"]
TIPOS: dict[str, tuple[type, str]] = {
    "klines": (VelaFuturos, "abertura"),
    "premio": (VelaFuturos, "abertura"),
    "funding": (Funding, "calc_time"),
    "metricas": (Metrica, "carimbo"),
    "oi": (OiInstantaneo, "t"),
    "mark": (MarkPrice, "t"),
    "liquidacoes": (Liquidacao, "t"),
}


class RepositorioFuturos(Protocol):
    async def inserir(self, tipo: Tipo, itens: Sequence[Any]) -> int: ...

    async def ultimo_instante(self, tipo: Tipo, simbolo: str) -> InstanteMs | None: ...

    async def listar(
        self, tipo: Tipo, simbolo: str, inicio: InstanteMs, fim: InstanteMs
    ) -> list[Any]:
        """Itens com tempo em ``[inicio, fim)``, em ordem."""
        ...


class RepositorioFuturosMemoria:
    def __init__(self) -> None:
        self._dados: dict[str, dict[tuple[str, int], Any]] = {k: {} for k in TIPOS}

    async def inserir(self, tipo: Tipo, itens: Sequence[Any]) -> int:
        campo = TIPOS[tipo][1]
        tabela, novos = self._dados[tipo], 0
        for it in itens:
            chave = (it.simbolo, getattr(it, campo))
            if tipo == "liquidacoes":  # sem id próprio: cada evento é uma linha (como a identidade)
                chave = (*chave, len(tabela))  # type: ignore[assignment]
            if chave not in tabela:
                tabela[chave] = it
                novos += 1
        return novos

    async def ultimo_instante(self, tipo: Tipo, simbolo: str) -> InstanteMs | None:
        campo = TIPOS[tipo][1]
        ts = [getattr(v, campo) for v in self._dados[tipo].values() if v.simbolo == simbolo]
        return max(ts) if ts else None

    async def listar(
        self, tipo: Tipo, simbolo: str, inicio: InstanteMs, fim: InstanteMs
    ) -> list[Any]:
        campo = TIPOS[tipo][1]
        achados = [
            v
            for v in self._dados[tipo].values()
            if v.simbolo == simbolo and inicio <= getattr(v, campo) < fim
        ]
        return sorted(achados, key=lambda v: getattr(v, campo))


def campos_do_tipo(tipo: Tipo) -> list[str]:
    return [f.name for f in fields(TIPOS[tipo][0])]


def como_dicionario(item: Any) -> dict[str, Any]:
    return asdict(item)
