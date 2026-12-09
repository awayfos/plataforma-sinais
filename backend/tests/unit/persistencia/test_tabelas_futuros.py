import pytest

pytest.importorskip("sqlalchemy")

from sinais.persistencia.repositorio_futuros import TIPOS, campos_do_tipo  # noqa: E402
from sinais.persistencia.repositorio_futuros_pg import _TABELAS  # noqa: E402


@pytest.mark.parametrize("tipo", sorted(TIPOS))
def test_colunas_da_tabela_sao_os_campos_do_dataclass(tipo: str) -> None:
    tabela = _TABELAS[tipo]
    extra = {"id"} if tipo == "liquidacoes" else set()  # identidade da liquidação
    assert {c.name for c in tabela.columns} == set(campos_do_tipo(tipo)) | extra  # type: ignore[arg-type]
    assert TIPOS[tipo][1] in tabela.primary_key.columns
