"""Uma cabeça só no Alembic e a numeração sequencial das migrações (sem rodar banco)."""

from pathlib import Path

import pytest

pytest.importorskip("alembic")

from alembic.config import Config  # noqa: E402
from alembic.script import ScriptDirectory  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]


def _scripts() -> ScriptDirectory:
    cfg = Config(str(RAIZ / "alembic.ini"))
    cfg.set_main_option("script_location", str(RAIZ / "migracoes"))
    return ScriptDirectory.from_config(cfg)


def test_uma_unica_cabeca() -> None:
    assert len(_scripts().get_heads()) == 1


def test_cadeia_linear_sem_ramos_e_0008_sobre_a_0007() -> None:
    scripts = _scripts()
    assert scripts.get_revision("0008").down_revision == "0007"
    assert all(len(r.nextrev) <= 1 for r in scripts.walk_revisions())
