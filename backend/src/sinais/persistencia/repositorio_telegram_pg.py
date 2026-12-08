"""Repositório do Telegram no PostgreSQL (mesmo contrato de ``RepositorioTelegramMemoria``)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncEngine

from sinais.core.tempo import InstanteMs, de_datetime, para_datetime
from sinais.persistencia.tabelas_telegram import (
    contatos_usuario,
    telegram_envios,
    telegram_estado,
    telegram_posts,
    telegram_tokens,
    telegram_vinculos,
)
from sinais.telegram.modelos import Contato, Post, TokenLigacao, Vinculo, tipos_padrao


def _dt(ms: InstanteMs | None) -> Any:
    return None if ms is None else para_datetime(ms)


def _ms(dt: Any) -> InstanteMs | None:
    return None if dt is None else de_datetime(dt)


def _vinculo(r: Any) -> Vinculo:
    sil = None if r.silencio_inicio is None else (int(r.silencio_inicio), int(r.silencio_fim))
    return Vinculo(
        int(r.usuario_id),
        int(r.chat_id),
        de_datetime(r.vinculado_em),
        bool(r.pausado),
        {**tipos_padrao(), **dict(r.tipos)},
        sil,
    )


def _post(r: Any) -> Post:
    return Post(
        int(r.id),
        r.texto,
        de_datetime(r.agendado_para),
        r.status,
        None if r.criado_por is None else int(r.criado_por),
        de_datetime(r.criado_em),
        _ms(r.enviado_em),
    )


class RepositorioTelegramPg:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def criar_token(self, t: TokenLigacao) -> None:
        async with self._engine.begin() as c:
            await c.execute(
                delete(telegram_tokens).where(
                    telegram_tokens.c.usuario_id == t.usuario_id,
                    telegram_tokens.c.usado_em.is_(None),
                )
            )
            await c.execute(
                telegram_tokens.insert().values(
                    token_hash=t.token_hash,
                    usuario_id=t.usuario_id,
                    criado_em=_dt(t.criado_em),
                    expira_em=_dt(t.expira_em),
                )
            )

    async def consumir_token(self, token_hash: str, agora: int) -> int | None:
        async with self._engine.begin() as c:
            r = (
                await c.execute(
                    update(telegram_tokens)
                    .where(
                        telegram_tokens.c.token_hash == token_hash,
                        telegram_tokens.c.usado_em.is_(None),
                        telegram_tokens.c.expira_em > _dt(agora),
                    )
                    .values(usado_em=_dt(agora))
                    .returning(telegram_tokens.c.usuario_id)
                )
            ).first()
        return None if r is None else int(r.usuario_id)

    async def vincular(self, usuario_id: int, chat_id: int, agora: int) -> None:
        async with self._engine.begin() as c:
            await c.execute(
                delete(telegram_vinculos).where(
                    telegram_vinculos.c.chat_id == chat_id,
                    telegram_vinculos.c.usuario_id != usuario_id,
                )
            )
            valores = {
                "chat_id": chat_id,
                "vinculado_em": _dt(agora),
                "pausado": False,
                "tipos": tipos_padrao(),
                "silencio_inicio": None,
                "silencio_fim": None,
            }
            await c.execute(
                pg_insert(telegram_vinculos)
                .values(usuario_id=usuario_id, **valores)
                .on_conflict_do_update(index_elements=["usuario_id"], set_=valores)
            )

    async def _um(self, condicao: Any) -> Vinculo | None:
        async with self._engine.connect() as c:
            r = (await c.execute(select(telegram_vinculos).where(condicao))).first()
        return None if r is None else _vinculo(r)

    async def vinculo_por_chat(self, chat_id: int) -> Vinculo | None:
        return await self._um(telegram_vinculos.c.chat_id == chat_id)

    async def vinculo_por_usuario(self, usuario_id: int) -> Vinculo | None:
        return await self._um(telegram_vinculos.c.usuario_id == usuario_id)

    async def listar_vinculos(self) -> list[Vinculo]:
        async with self._engine.connect() as c:
            linhas = (
                await c.execute(select(telegram_vinculos).order_by(telegram_vinculos.c.usuario_id))
            ).all()
        return [_vinculo(r) for r in linhas]

    async def desvincular(self, usuario_id: int) -> Vinculo | None:
        async with self._engine.begin() as c:
            r = (
                await c.execute(
                    delete(telegram_vinculos)
                    .where(telegram_vinculos.c.usuario_id == usuario_id)
                    .returning(*telegram_vinculos.c)
                )
            ).first()
        return None if r is None else _vinculo(r)

    async def salvar_preferencias(self, v: Vinculo) -> None:
        async with self._engine.begin() as c:
            await c.execute(
                update(telegram_vinculos)
                .where(telegram_vinculos.c.usuario_id == v.usuario_id)
                .values(
                    pausado=v.pausado,
                    tipos=v.tipos,
                    silencio_inicio=None if v.silencio is None else v.silencio[0],
                    silencio_fim=None if v.silencio is None else v.silencio[1],
                )
            )

    async def criar_post(self, texto: str, agendado_para: int, criado_por: int, agora: int) -> Post:
        async with self._engine.begin() as c:
            r = (
                await c.execute(
                    telegram_posts.insert()
                    .values(
                        texto=texto,
                        agendado_para=_dt(agendado_para),
                        status="agendado",
                        criado_por=criado_por,
                        criado_em=_dt(agora),
                    )
                    .returning(*telegram_posts.c)
                )
            ).one()
        return _post(r)

    async def listar_posts(self, limite: int) -> list[Post]:
        async with self._engine.connect() as c:
            linhas = (
                await c.execute(
                    select(telegram_posts).order_by(telegram_posts.c.id.desc()).limit(limite)
                )
            ).all()
        return [_post(r) for r in linhas]

    async def posts_devidos(self, agora: int) -> list[Post]:
        async with self._engine.connect() as c:
            linhas = (
                await c.execute(
                    select(telegram_posts)
                    .where(
                        telegram_posts.c.status == "agendado",
                        telegram_posts.c.agendado_para <= _dt(agora),
                    )
                    .order_by(telegram_posts.c.agendado_para)
                )
            ).all()
        return [_post(r) for r in linhas]

    async def marcar_post(self, id_: int, status: str, agora: int) -> bool:
        async with self._engine.begin() as c:
            r = await c.execute(
                update(telegram_posts)
                .where(telegram_posts.c.id == id_, telegram_posts.c.status == "agendado")
                .values(status=status, enviado_em=_dt(agora) if status == "enviado" else None)
            )
        return bool(r.rowcount)

    async def registrar_envio(self, chave: str, agora: int) -> bool:
        async with self._engine.begin() as c:
            r = await c.execute(
                pg_insert(telegram_envios)
                .values(chave=chave, t=_dt(agora))
                .on_conflict_do_nothing(index_elements=["chave"])
            )
        return bool(r.rowcount)

    async def ja_enviado(self, chave: str) -> bool:
        async with self._engine.connect() as c:
            r = (
                await c.execute(
                    select(telegram_envios.c.chave).where(telegram_envios.c.chave == chave)
                )
            ).first()
        return r is not None

    async def estado(self, chave: str) -> str | None:
        async with self._engine.connect() as c:
            r = (
                await c.execute(
                    select(telegram_estado.c.valor).where(telegram_estado.c.chave == chave)
                )
            ).first()
        return None if r is None else str(r.valor)

    async def definir_estado(self, chave: str, valor: str) -> None:
        async with self._engine.begin() as c:
            await c.execute(
                pg_insert(telegram_estado)
                .values(chave=chave, valor=valor)
                .on_conflict_do_update(index_elements=["chave"], set_={"valor": valor})
            )

    async def contato(self, usuario_id: int) -> Contato | None:
        async with self._engine.connect() as c:
            r = (
                await c.execute(
                    select(contatos_usuario).where(contatos_usuario.c.usuario_id == usuario_id)
                )
            ).first()
        if r is None:
            return None
        return Contato(
            int(r.usuario_id),
            r.telefone,
            bool(r.consentimento),
            _ms(r.consentimento_em),
            _ms(r.revogado_em),
            de_datetime(r.atualizado_em),
        )

    async def salvar_contato(self, c_: Contato) -> None:
        valores = {
            "telefone": c_.telefone,
            "consentimento": c_.consentimento,
            "consentimento_em": _dt(c_.consentimento_em),
            "revogado_em": _dt(c_.revogado_em),
            "atualizado_em": _dt(c_.atualizado_em),
        }
        async with self._engine.begin() as c:
            await c.execute(
                pg_insert(contatos_usuario)
                .values(usuario_id=c_.usuario_id, **valores)
                .on_conflict_do_update(index_elements=["usuario_id"], set_=valores)
            )

    async def apagar_usuario(self, usuario_id: int) -> None:
        async with self._engine.begin() as c:
            for tabela in (telegram_vinculos, telegram_tokens, contatos_usuario):
                await c.execute(delete(tabela).where(tabela.c.usuario_id == usuario_id))
