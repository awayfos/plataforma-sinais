from collections.abc import Callable

import pytest

from sinais.operacoes.modelos import novo_id
from sinais.operacoes.repositorio import RepositorioSinais, RepositorioSinaisMemoria

from ...contrato.repositorio_sinais import CASOS, Fabrica


async def _fabrica() -> RepositorioSinais:
    return RepositorioSinaisMemoria()


@pytest.mark.parametrize("caso", CASOS, ids=lambda c: c.__name__)
def test_contrato_memoria(caso: Callable[[Fabrica], None]) -> None:
    caso(_fabrica)


def test_novo_id_e_uuid_v7_ordenado_pelo_tempo() -> None:
    import uuid

    a, b = novo_id(1_000), novo_id(2_000)
    assert uuid.UUID(a).version == 7 and uuid.UUID(a).variant == uuid.RFC_4122
    assert a < b
