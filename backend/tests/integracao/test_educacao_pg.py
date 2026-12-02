"""Educação no PostgreSQL real: progresso, certificados e treino isolados por usuário; a
migração 0004 desce e sobe; as restrições do esquema valem no banco."""

import asyncio
from decimal import Decimal

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("alembic")

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.exc import IntegrityError  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine  # noqa: E402

from sinais.persistencia.repositorio_educacao_pg import (  # noqa: E402
    LimitesHistoricoPg,
    RepositorioProgressoPg,
    RepositorioTreinoPg,
)
from sinais.persistencia.repositorio_pg import RepositorioCandlesPg  # noqa: E402
from sinais.treino.servico import NovaRodada, Resposta  # noqa: E402

from .banco import RAIZ, limpar_contas, migrar  # noqa: E402
from .conftest import exigir_db  # noqa: E402

pytestmark = pytest.mark.integracao
T = 1_795_575_600_000
M = 60_000


async def _usuarios(engine: AsyncEngine) -> tuple[int, int]:
    await limpar_contas(engine)
    ids = []
    async with engine.begin() as conn:
        for email in ("a@exemplo.com", "b@exemplo.com"):
            r = await conn.execute(
                text(
                    "INSERT INTO usuarios (email, nome, papel, senha_hash, criado_em) "
                    "VALUES (:e, 'X', 'cliente', 'h', now()) RETURNING id"
                ),
                {"e": email},
            )
            ids.append(int(r.scalar_one()))
    return ids[0], ids[1]


def test_progresso_e_certificados_isolados_com_banco_real() -> None:
    url = migrar(exigir_db())

    async def caso() -> None:
        engine = create_async_engine(url)
        a, b = await _usuarios(engine)
        repo = RepositorioProgressoPg(engine)
        r = await repo.registrar_tentativa(a, "aula-1", 1, 0.4, False, T)
        assert r.tentativas == 1 and r.concluida_em is None
        r = await repo.registrar_tentativa(a, "aula-1", 2, 0.8, True, T + 1000)
        assert r.tentativas == 2 and r.melhor_nota == pytest.approx(0.8)
        assert r.concluida_em == T + 1000 and r.versao == 2
        r = await repo.registrar_tentativa(a, "aula-1", 2, 0.2, False, T + 2000)
        assert r.melhor_nota == pytest.approx(0.8) and r.concluida_em == T + 1000
        c, novo = await repo.emitir_certificado(a, "iniciante", "AAAA-BBBB-CCCC", T)
        assert novo and c.codigo == "AAAA-BBBB-CCCC"
        c, novo = await repo.emitir_certificado(a, "iniciante", "DDDD-EEEE-FFFF", T + 5)
        assert not novo and c.codigo == "AAAA-BBBB-CCCC"
        assert await repo.progresso(b) == [] and await repo.certificados(b) == []
        assert [x.aula_id for x in await repo.progresso(a)] == ["aula-1"]
        with pytest.raises(IntegrityError):
            await repo.emitir_certificado(b, "doutorado", "XXXX-XXXX-XXXX", T)
        await engine.dispose()

    asyncio.run(caso())


def test_rodadas_de_treino_isoladas_e_resposta_unica_com_banco_real() -> None:
    url = migrar(exigir_db())

    async def caso() -> None:
        engine = create_async_engine(url)
        a, b = await _usuarios(engine)
        repo = RepositorioTreinoPg(engine)
        nova = NovaRodada(a, "BTCUSDT", "1m", T, Decimal("59194.01"), T + 10)
        r = await repo.criar(nova)
        assert r.preco_entrada == Decimal("59194.01") and r.respondida_em is None
        assert await repo.obter(b, r.id) is None
        resposta = Resposta(T + 20, "COMPRA", "15m", T + 15 * M, Decimal("59200"), "WIN")
        assert await repo.responder(b, r.id, resposta) is None
        feita = await repo.responder(a, r.id, resposta)
        assert feita is not None and feita.resultado == "WIN" and feita.vencimento_t == T + 15 * M
        assert await repo.responder(a, r.id, resposta) is None  # só uma vez
        assert await repo.resultados(a) == ["WIN"] and await repo.resultados(b) == []
        with pytest.raises(IntegrityError):
            async with engine.begin() as conn:
                await conn.execute(
                    text("UPDATE treino_rodadas SET resultado = NULL WHERE id = :i"), {"i": r.id}
                )
        await engine.dispose()

    asyncio.run(caso())


def test_limites_do_historico_com_banco_real() -> None:
    url = migrar(exigir_db())

    async def caso() -> None:
        from ..contrato.repositorio_candles import vela

        engine = create_async_engine(url)
        async with engine.begin() as conn:
            await conn.execute(text("TRUNCATE candles_1m"))
        limites = LimitesHistoricoPg(engine)
        assert await limites.limites("BTCUSDT") is None
        await RepositorioCandlesPg(engine).inserir([vela(0), vela(5), vela(9)])
        primeiro, ultimo = await limites.limites("BTCUSDT")  # type: ignore[misc]
        assert ultimo - primeiro == 9 * M
        async with engine.begin() as conn:
            await conn.execute(text("TRUNCATE candles_1m"))
        await engine.dispose()

    asyncio.run(caso())


def test_migracao_0004_desce_para_0003_e_sobe() -> None:
    url = migrar(exigir_db())
    cfg = Config(str(RAIZ / "alembic.ini"))
    cfg.set_main_option("script_location", str(RAIZ / "migracoes"))
    cfg.attributes["url"] = url

    async def tabelas() -> set[str]:
        engine = create_async_engine(url)
        async with engine.connect() as conn:
            r = await conn.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname='public'")
            )
            nomes = {x[0] for x in r}
        await engine.dispose()
        return nomes

    novas = {"aprender_progresso", "aprender_certificados", "treino_rodadas"}
    assert novas <= asyncio.run(tabelas())
    command.downgrade(cfg, "0003")
    restantes = asyncio.run(tabelas())
    assert not novas & restantes and "usuarios" in restantes
    command.upgrade(cfg, "head")
    assert novas <= asyncio.run(tabelas())
