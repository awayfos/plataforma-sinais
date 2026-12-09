"""Acesso do usuário aos recursos do plano (mesmas regras do app: ativos, expirações, avançado)."""

from __future__ import annotations

from dataclasses import dataclass

from sinais.contas.modelos import Assinatura, Papel, Plano, StatusUsuario, Usuario
from sinais.contas.repositorio import RepositorioContas


@dataclass(frozen=True, slots=True)
class Acesso:
    usuario: Usuario
    assinatura: Assinatura | None
    plano: Plano | None

    @property
    def admin(self) -> bool:
        return self.usuario.papel is Papel.ADMIN

    @property
    def ativo(self) -> bool:
        if self.usuario.status is not StatusUsuario.ATIVO:
            return False
        return self.admin or (self.assinatura is not None and self.plano is not None)

    def pode_ativo(self, simbolo: str) -> bool:
        return self.ativo and (self.admin or simbolo in self.plano.recursos.ativos)  # type: ignore[union-attr]

    def expiracoes(self, todas: tuple[str, ...]) -> tuple[str, ...]:
        if not self.ativo:
            return ()
        if self.admin:
            return todas
        return tuple(x for x in todas if x in self.plano.recursos.expiracoes)  # type: ignore[union-attr]

    @property
    def modo_avancado(self) -> bool:
        return self.ativo and (self.admin or self.plano.recursos.modo_avancado)  # type: ignore[union-attr]


async def acesso_de(contas: RepositorioContas, usuario_id: int, agora: int) -> Acesso | None:
    u = await contas.usuario_por_id(usuario_id)
    if u is None:
        return None
    a = await contas.assinatura_atual(usuario_id, agora)
    if a is not None and a.fim <= agora:  # vencida: o repositório devolve a última, vigente ou não
        a = None
    p = await contas.plano(a.plano_id) if a is not None else None
    return Acesso(u, a, p)
