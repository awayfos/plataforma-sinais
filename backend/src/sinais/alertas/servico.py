"""Alertas no navegador: o servidor guarda as definições (isoladas por usuário, com limites); a
avaliação roda na aba aberta (toast + som + Notification API). Web push fica para depois."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from sinais.alertas.repositorio import DISPARO_UNICO, Alerta, RepositorioAlertas
from sinais.contas.servico import ErroConta
from sinais.operacoes.modelos import novo_id

MAX_ATIVOS = 30
MAX_CRIACOES_POR_HORA = 60
MAX_DISPAROS_POR_HORA = 600  # um alerta repetível pode disparar várias vezes; só barra abuso
VARIACOES = ("S1", "S2", "S3", "S3b", "S4", "S5", "S6", "S6a", "S7", "S8")

type Limitador = Callable[[str, int], Awaitable[int]]


class NovoAlerta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    simbolo: Annotated[str, Field(min_length=1, max_length=32)]
    tipo: Literal["preco", "situacao", "regiao", "rompimento"]
    parametros: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _parametros(self) -> NovoAlerta:
        p, chaves = self.parametros, set(self.parametros)
        if self.tipo == "preco":
            nivel = p.get("nivel")
            ok = isinstance(nivel, int | float) and not isinstance(nivel, bool) and 0 < nivel < 1e9
            if chaves != {"nivel", "sentido"} or not ok or p["sentido"] not in ("acima", "abaixo"):
                raise ValueError("preço: informe nivel (> 0) e sentido (acima|abaixo)")
        elif self.tipo == "regiao":
            m = p.get("margem_atr", 0.5)
            if chaves - {"margem_atr"} or not isinstance(m, int | float) or not 0.1 <= m <= 3:
                raise ValueError("região: margem_atr entre 0,1 e 3")
            self.parametros.setdefault("margem_atr", 0.5)
        elif self.tipo == "situacao":
            v = p.get("variacao")
            if chaves - {"variacao"} or (v is not None and v not in VARIACOES):
                raise ValueError("situação: variacao opcional entre S1..S8")
            self.parametros.setdefault("variacao", None)
        elif chaves:
            raise ValueError("rompimento não tem parâmetros")
        return self

    @field_validator("simbolo")
    @classmethod
    def _maiusculo(cls, v: str) -> str:
        return v.strip().upper()


class ServicoAlertas:
    def __init__(
        self, repo: RepositorioAlertas, limitar: Limitador, agora_ms: Callable[[], int]
    ) -> None:
        self._repo, self._limitar, self._agora = repo, limitar, agora_ms

    async def listar(self, usuario_id: int) -> list[Alerta]:
        return await self._repo.listar(usuario_id)

    async def criar(self, usuario_id: int, n: NovoAlerta) -> Alerta:
        if await self._limitar(f"alertas:criar:{usuario_id}", 3600) > MAX_CRIACOES_POR_HORA:
            raise ErroConta(429, "limite_taxa", "Muitos alertas criados; tente mais tarde.")
        ativos = sum(1 for a in await self._repo.listar(usuario_id) if a.ativo)
        if ativos >= MAX_ATIVOS:
            raise ErroConta(409, "limite_alertas", f"Máximo de {MAX_ATIVOS} alertas ativos.")
        a = Alerta(
            novo_id(self._agora()), usuario_id, n.simbolo, n.tipo, dict(n.parametros), True,
            self._agora(),
        )  # fmt: skip
        await self._repo.inserir(a)
        return a

    async def _meu(self, usuario_id: int, id_: str) -> Alerta:
        a = await self._repo.obter(usuario_id, id_)
        if a is None:
            raise ErroConta(404, "alerta_desconhecido", "Alerta não encontrado.")
        return a

    async def marcar_disparado(self, usuario_id: int, id_: str) -> Alerta:
        if await self._limitar(f"alertas:disparo:{usuario_id}", 3600) > MAX_DISPAROS_POR_HORA:
            raise ErroConta(429, "limite_taxa", "Muitos disparos registrados; tente mais tarde.")
        a = await self._meu(usuario_id, id_)
        novo = replace(a, disparado_em=self._agora(), ativo=a.ativo and a.tipo not in DISPARO_UNICO)
        await self._repo.atualizar(novo)
        return novo

    async def remover(self, usuario_id: int, id_: str) -> None:
        await self._meu(usuario_id, id_)
        await self._repo.remover(usuario_id, id_)
