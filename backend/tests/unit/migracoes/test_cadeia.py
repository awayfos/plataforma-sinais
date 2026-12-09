"""As migrações formam uma cadeia com uma única head (senão ``alembic upgrade head`` falha)."""

import ast
from pathlib import Path

VERSOES = Path(__file__).resolve().parents[3] / "migracoes" / "versions"


def _revisoes() -> dict[str, str | None]:
    grafo: dict[str, str | None] = {}
    for arquivo in VERSOES.glob("*.py"):
        valores: dict[str, object] = {}
        for no in ast.parse(arquivo.read_text()).body:
            if isinstance(no, ast.Assign) and isinstance(no.targets[0], ast.Name):
                if no.targets[0].id in ("revision", "down_revision"):
                    valores[no.targets[0].id] = ast.literal_eval(no.value)
        rev, abaixo = valores["revision"], valores["down_revision"]
        assert isinstance(rev, str) and (abaixo is None or isinstance(abaixo, str)), arquivo
        assert rev not in grafo, f"revisão repetida: {rev}"
        grafo[rev] = abaixo
    return grafo


def test_alembic_tem_uma_head() -> None:
    grafo = _revisoes()
    apontadas = {a for a in grafo.values() if a is not None}
    heads = sorted(set(grafo) - apontadas)
    assert len(heads) == 1, f"mais de uma head: {heads}"
    assert all(a is None or a in grafo for a in grafo.values()), "down_revision inexistente"
    assert sum(1 for a in grafo.values() if a is None) == 1, "mais de uma base"


def test_futuros_vem_depois_do_telegram() -> None:
    assert _revisoes()["0011"] == "0010"


def test_negocio_vem_depois_dos_alertas() -> None:
    assert _revisoes()["0008"] == "0007"
