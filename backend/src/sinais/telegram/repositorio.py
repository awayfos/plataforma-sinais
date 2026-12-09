"""Porta de persistência do Telegram + dublê em memória (mesmo contrato do PostgreSQL)."""

from __future__ import annotations

from dataclasses import replace
from typing import Protocol

from sinais.telegram.modelos import Contato, Post, TokenLigacao, Vinculo


class RepositorioTelegram(Protocol):
    async def criar_token(self, t: TokenLigacao) -> None:
        """Grava e invalida os tokens não usados anteriores do mesmo usuário."""
        ...

    async def consumir_token(self, token_hash: str, agora: int) -> int | None:
        """Uso único: devolve o usuário se o token existe, não expirou e não foi usado."""
        ...

    async def vincular(self, usuario_id: int, chat_id: int, agora: int) -> None:
        """Um chat por usuário e um usuário por chat (o vínculo antigo é substituído)."""
        ...

    async def vinculo_por_chat(self, chat_id: int) -> Vinculo | None: ...

    async def vinculo_por_usuario(self, usuario_id: int) -> Vinculo | None: ...

    async def listar_vinculos(self) -> list[Vinculo]: ...

    async def desvincular(self, usuario_id: int) -> Vinculo | None: ...

    async def salvar_preferencias(self, v: Vinculo) -> None: ...

    async def criar_post(
        self, texto: str, agendado_para: int, criado_por: int, agora: int
    ) -> Post: ...

    async def listar_posts(self, limite: int) -> list[Post]: ...

    async def posts_devidos(self, agora: int) -> list[Post]: ...

    async def marcar_post(self, id_: int, status: str, agora: int) -> bool:
        """Só sai de ``agendado`` (impede envio duplo e cancela só o que não foi enviado)."""
        ...

    async def registrar_envio(self, chave: str, agora: int) -> bool:
        """Marca a chave de deduplicação; ``False`` se já existia."""
        ...

    async def ja_enviado(self, chave: str) -> bool: ...

    async def estado(self, chave: str) -> str | None: ...

    async def definir_estado(self, chave: str, valor: str) -> None: ...

    async def contato(self, usuario_id: int) -> Contato | None: ...

    async def salvar_contato(self, c: Contato) -> None: ...

    async def apagar_usuario(self, usuario_id: int) -> None:
        """Anonimização: remove vínculo, tokens e contato."""
        ...


class RepositorioTelegramMemoria:
    def __init__(self) -> None:
        self._tokens: dict[str, TokenLigacao] = {}
        self._vinculos: dict[int, Vinculo] = {}
        self._posts: dict[int, Post] = {}
        self._envios: set[str] = set()
        self._estado: dict[str, str] = {}
        self._contatos: dict[int, Contato] = {}
        self._proximo = 1

    async def criar_token(self, t: TokenLigacao) -> None:
        for h, x in list(self._tokens.items()):
            if x.usuario_id == t.usuario_id and x.usado_em is None:
                del self._tokens[h]
        self._tokens[t.token_hash] = t

    async def consumir_token(self, token_hash: str, agora: int) -> int | None:
        t = self._tokens.get(token_hash)
        if t is None or t.usado_em is not None or t.expira_em <= agora:
            return None
        self._tokens[token_hash] = replace(t, usado_em=agora)
        return t.usuario_id

    async def vincular(self, usuario_id: int, chat_id: int, agora: int) -> None:
        for uid, v in list(self._vinculos.items()):
            if v.chat_id == chat_id and uid != usuario_id:
                del self._vinculos[uid]
        self._vinculos[usuario_id] = Vinculo(usuario_id, chat_id, agora)

    async def vinculo_por_chat(self, chat_id: int) -> Vinculo | None:
        return next((v for v in self._vinculos.values() if v.chat_id == chat_id), None)

    async def vinculo_por_usuario(self, usuario_id: int) -> Vinculo | None:
        return self._vinculos.get(usuario_id)

    async def listar_vinculos(self) -> list[Vinculo]:
        return sorted(self._vinculos.values(), key=lambda v: v.usuario_id)

    async def desvincular(self, usuario_id: int) -> Vinculo | None:
        return self._vinculos.pop(usuario_id, None)

    async def salvar_preferencias(self, v: Vinculo) -> None:
        if v.usuario_id in self._vinculos:
            self._vinculos[v.usuario_id] = v

    async def criar_post(self, texto: str, agendado_para: int, criado_por: int, agora: int) -> Post:
        p = Post(self._proximo, texto, agendado_para, "agendado", criado_por, agora)
        self._posts[p.id] = p
        self._proximo += 1
        return p

    async def listar_posts(self, limite: int) -> list[Post]:
        return sorted(self._posts.values(), key=lambda p: -p.id)[:limite]

    async def posts_devidos(self, agora: int) -> list[Post]:
        return sorted(
            (
                p
                for p in self._posts.values()
                if p.status == "agendado" and p.agendado_para <= agora
            ),
            key=lambda p: p.agendado_para,
        )

    async def marcar_post(self, id_: int, status: str, agora: int) -> bool:
        p = self._posts.get(id_)
        if p is None or p.status != "agendado":
            return False
        self._posts[id_] = replace(
            p, status=status, enviado_em=agora if status == "enviado" else None
        )
        return True

    async def registrar_envio(self, chave: str, agora: int) -> bool:
        if chave in self._envios:
            return False
        self._envios.add(chave)
        return True

    async def ja_enviado(self, chave: str) -> bool:
        return chave in self._envios

    async def estado(self, chave: str) -> str | None:
        return self._estado.get(chave)

    async def definir_estado(self, chave: str, valor: str) -> None:
        self._estado[chave] = valor

    async def contato(self, usuario_id: int) -> Contato | None:
        return self._contatos.get(usuario_id)

    async def salvar_contato(self, c: Contato) -> None:
        self._contatos[c.usuario_id] = c

    async def apagar_usuario(self, usuario_id: int) -> None:
        self._vinculos.pop(usuario_id, None)
        self._contatos.pop(usuario_id, None)
        for h, t in list(self._tokens.items()):
            if t.usuario_id == usuario_id:
                del self._tokens[h]
