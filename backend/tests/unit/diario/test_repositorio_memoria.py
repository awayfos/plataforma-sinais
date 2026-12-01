from collections.abc import Callable

import pytest

from sinais.diario.repositorio import RepositorioDiario, RepositorioDiarioMemoria

from ...contrato.repositorio_diario import CASOS, Fabrica


async def _fabrica() -> RepositorioDiario:
    return RepositorioDiarioMemoria()


@pytest.mark.parametrize("caso", CASOS, ids=lambda c: c.__name__)
def test_contrato_memoria(caso: Callable[[Fabrica], None]) -> None:
    caso(_fabrica)
