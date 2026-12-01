"""Contratos do modo sombra e do diário contra o PostgreSQL real (os mesmos do dublê)."""

from collections.abc import Callable

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("alembic")

from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

from sinais.diario.repositorio import RepositorioDiario  # noqa: E402
from sinais.operacoes.repositorio import RepositorioSinais  # noqa: E402
from sinais.persistencia.repositorio_diario_pg import RepositorioDiarioPg  # noqa: E402
from sinais.persistencia.repositorio_sinais_pg import RepositorioSinaisPg  # noqa: E402

from ..contrato import repositorio_diario, repositorio_sinais  # noqa: E402
from .banco import limpar_contas, migrar  # noqa: E402
from .conftest import exigir_db  # noqa: E402

pytestmark = pytest.mark.integracao


@pytest.fixture(scope="module")
def url() -> str:
    return migrar(exigir_db())


@pytest.mark.parametrize("caso", repositorio_sinais.CASOS, ids=lambda c: c.__name__)
def test_contrato_sinais_pg(url: str, caso: Callable[[repositorio_sinais.Fabrica], None]) -> None:
    async def fabrica() -> RepositorioSinais:
        engine = create_async_engine(url)
        await limpar_contas(engine)
        return RepositorioSinaisPg(engine)

    caso(fabrica)


@pytest.mark.parametrize("caso", repositorio_diario.CASOS, ids=lambda c: c.__name__)
def test_contrato_diario_pg(url: str, caso: Callable[[repositorio_diario.Fabrica], None]) -> None:
    async def fabrica() -> RepositorioDiario:
        engine = create_async_engine(url)
        await limpar_contas(engine)
        async with engine.begin() as conn:
            for email in ("a@exemplo.com", "b@exemplo.com"):  # ids 1 (A) e 2 (B)
                await conn.execute(
                    text(
                        "INSERT INTO usuarios (email, nome, papel, senha_hash, criado_em) "
                        "VALUES (:e, 'X', 'cliente', 'h', now())"
                    ),
                    {"e": email},
                )
        return RepositorioDiarioPg(engine)

    caso(fabrica)
