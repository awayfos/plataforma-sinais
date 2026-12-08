"""Porta dos alertas do usuário + dublê em memória. Toda operação recebe o ``usuario_id``: um
usuário nunca enxerga nem altera o alerta de outro (a consulta já filtra por dono)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Protocol

TIPOS = ("preco", "situacao", "regiao", "rompimento")
# Alertas de preço valem uma vez; os demais continuam valendo depois de disparar.
DISPARO_UNICO = frozenset({"preco"})


@dataclass(frozen=True, slots=True)
class Alerta:
    id: str
    usuario_id: int
    simbolo: str
    tipo: str
    parametros: dict[str, Any]
    ativo: bool
    criado_em: int
    disparado_em: int | None = None


class RepositorioAlertas(Protocol):
    async def inserir(self, a: Alerta) -> None: ...

    async def listar(self, usuario_id: int) -> list[Alerta]: ...

    async def obter(self, usuario_id: int, id_: str) -> Alerta | None: ...

    async def atualizar(self, a: Alerta) -> None: ...

    async def remover(self, usuario_id: int, id_: str) -> bool: ...


class RepositorioAlertasMemoria:
    def __init__(self) -> None:
        self._dados: dict[str, Alerta] = {}

    async def inserir(self, a: Alerta) -> None:
        self._dados[a.id] = a

    async def listar(self, usuario_id: int) -> list[Alerta]:
        return sorted(
            (a for a in self._dados.values() if a.usuario_id == usuario_id),
            key=lambda a: (a.criado_em, a.id),
        )

    async def obter(self, usuario_id: int, id_: str) -> Alerta | None:
        a = self._dados.get(id_)
        return a if a is not None and a.usuario_id == usuario_id else None

    async def atualizar(self, a: Alerta) -> None:
        atual = self._dados.get(a.id)
        if atual is not None and atual.usuario_id == a.usuario_id:
            self._dados[a.id] = replace(a)

    async def remover(self, usuario_id: int, id_: str) -> bool:
        a = self._dados.get(id_)
        if a is None or a.usuario_id != usuario_id:
            return False
        del self._dados[id_]
        return True
