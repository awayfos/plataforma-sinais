"""Telegram contra PostgreSQL e Redis reais: tokens de uso único, vínculo, deduplicação e fila."""

import asyncio

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("redis")

from redis.asyncio import Redis  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

from sinais.persistencia.repositorio_contas_pg import RepositorioContasPg  # noqa: E402
from sinais.persistencia.repositorio_telegram_pg import RepositorioTelegramPg  # noqa: E402
from sinais.telegram.fila import CHAVE_FILA, FilaRedis, Item  # noqa: E402
from sinais.telegram.ligacao import ServicoLigacao  # noqa: E402
from sinais.telegram.modelos import Contato  # noqa: E402

from ..unit.contas.dubles import T0, ambiente, cliente  # noqa: E402
from .banco import limpar_contas, migrar  # noqa: E402
from .conftest import exigir_db, exigir_redis  # noqa: E402

pytestmark = pytest.mark.integracao


def test_repositorio_telegram_no_postgres() -> None:
    url = migrar(exigir_db())

    async def caso() -> None:
        engine = create_async_engine(url)
        await limpar_contas(engine)
        amb = ambiente(repo=RepositorioContasPg(engine))
        ana = await cliente(amb, "ana@exemplo.com")
        bia = await cliente(amb, "bia@exemplo.com")
        repo = RepositorioTelegramPg(engine)
        lig = ServicoLigacao(repo)
        token, _ = await lig.gerar(ana.id, T0)
        assert await lig.concluir(token, 555, T0 + 1000) == ana.id
        assert await lig.concluir(token, 556, T0 + 2000) is None  # uso único
        v = await repo.vinculo_por_chat(555)
        assert v is not None and v.usuario_id == ana.id and v.tipos["sinais"] is True
        t2, _ = await lig.gerar(bia.id, T0)
        assert await lig.concluir(t2, 555, T0) == bia.id  # o chat muda de dono
        assert await repo.vinculo_por_usuario(ana.id) is None
        assert await repo.registrar_envio("k", T0) and not await repo.registrar_envio("k", T0)
        await repo.definir_estado("c", "1")
        await repo.definir_estado("c", "2")
        assert await repo.estado("c") == "2"
        p = await repo.criar_post("oi", T0, bia.id, T0)
        assert [x.id for x in await repo.posts_devidos(T0)] == [p.id]
        assert await repo.marcar_post(p.id, "enviado", T0) and not await repo.marcar_post(
            p.id, "cancelado", T0
        )
        await repo.salvar_contato(Contato(bia.id, "+5511912345678", True, T0, None, T0))
        c = await repo.contato(bia.id)
        assert c is not None and c.consentimento_em == T0
        await repo.apagar_usuario(bia.id)
        assert await repo.contato(bia.id) is None and await repo.vinculo_por_usuario(bia.id) is None
        await engine.dispose()

    asyncio.run(caso())


def test_fila_redis_respeita_limites() -> None:
    url = exigir_redis()

    async def caso() -> None:
        r = Redis.from_url(url, decode_responses=True)
        await r.delete(CHAVE_FILA)
        f = FilaRedis(r)
        await f.empurrar(Item(1, "a"), 100)
        await f.empurrar(Item(1, "b"), 5000)
        assert [i.texto for i in await f.retirar(200, 10)] == ["a"]
        assert await f.reservar_chat(987654, 1) is True
        assert await f.reservar_chat(987654, 1) is False  # 1 msg/s por chat
        assert await f.tamanho() == 1
        await f.pausar(10)
        assert await f.pausado_ate() == 10
        await r.delete(CHAVE_FILA, "telegram:pausa", "telegram:chat:987654")
        await r.aclose()

    asyncio.run(caso())
