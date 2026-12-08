"""Porta de persistência do trader mental (operações de papel e versões dos pesos) + memória.

As operações de papel também são gravadas como sinais em **sombra** (``sinais_ao_vivo``), para o
liquidador existente as liquidar com as regras pré-registradas; aqui ficam o raciocínio, a
pontuação e a previsão de antes da operação (prequencial)."""

from __future__ import annotations

from dataclasses import replace
from typing import Protocol

from sinais.ia_trader.estatisticas import OperacaoIA
from sinais.ia_trader.pesos import Pesos


class RepositorioIA(Protocol):
    async def registrar(self, op: OperacaoIA) -> None: ...

    async def operacoes(self, limite: int) -> list[OperacaoIA]:
        """Da mais nova para a mais antiga."""
        ...

    async def abertas(self) -> list[OperacaoIA]:
        """Sem resultado ainda."""
        ...

    async def fixar_entrada_tick(self, id_: str, preco: str) -> None: ...

    async def sincronizar(
        self, id_: str, resultado: str, preco_entrada: str | None, preco_final: str | None
    ) -> None: ...

    async def pendentes_aprendizado(self) -> list[OperacaoIA]:
        """Liquidadas WIN/LOSS que ainda não geraram versão de pesos (em ordem cronológica)."""
        ...

    async def marcar_aprendida(self, id_: str) -> None: ...
    async def registrar_aprendizado(self, p: Pesos, id_: str) -> None:
        """Nova versão de pesos e marca de aprendida, na mesma transação."""
        ...

    async def pesos_atuais(self) -> Pesos | None: ...

    async def salvar_pesos(self, p: Pesos) -> None: ...

    async def historico_pesos(self, limite: int) -> list[Pesos]:
        """Da mais nova para a mais antiga."""
        ...


class RepositorioIAMemoria:
    def __init__(self) -> None:
        self._ops: dict[str, OperacaoIA] = {}
        self._pesos: list[Pesos] = []

    async def registrar(self, op: OperacaoIA) -> None:
        self._ops[op.id] = op

    async def operacoes(self, limite: int) -> list[OperacaoIA]:
        return sorted(self._ops.values(), key=lambda o: (-o.decisao_t, o.id))[:limite]

    async def abertas(self) -> list[OperacaoIA]:
        return [o for o in self._ops.values() if o.resultado is None]

    async def fixar_entrada_tick(self, id_: str, preco: str) -> None:
        if id_ in self._ops:
            self._ops[id_] = replace(self._ops[id_], preco_entrada_tick=preco)

    async def sincronizar(
        self, id_: str, resultado: str, preco_entrada: str | None, preco_final: str | None
    ) -> None:
        if id_ in self._ops:
            self._ops[id_] = replace(
                self._ops[id_],
                resultado=resultado,
                preco_entrada=preco_entrada,
                preco_final=preco_final,
            )

    async def pendentes_aprendizado(self) -> list[OperacaoIA]:
        return sorted(
            (o for o in self._ops.values() if o.resultado in ("WIN", "LOSS") and not o.aprendida),
            key=lambda o: (o.vencimento_t, o.id),
        )

    async def registrar_aprendizado(self, p: Pesos, id_: str) -> None:
        self._pesos.append(p)
        if id_ in self._ops:
            self._ops[id_] = replace(self._ops[id_], aprendida=True)

    async def marcar_aprendida(self, id_: str) -> None:
        if id_ in self._ops:
            self._ops[id_] = replace(self._ops[id_], aprendida=True)

    async def pesos_atuais(self) -> Pesos | None:
        return self._pesos[-1] if self._pesos else None

    async def salvar_pesos(self, p: Pesos) -> None:
        self._pesos.append(p)

    async def historico_pesos(self, limite: int) -> list[Pesos]:
        return list(reversed(self._pesos))[:limite]
