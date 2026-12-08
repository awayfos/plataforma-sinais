"""Sondas puras: idade dos dados e status do backup."""

import json
from pathlib import Path

from sinais.negocio.sondas import idade, ler_backup

H = 3_600_000


def test_idade() -> None:
    assert idade("x", None, 10_000, 1000) == {"alerta": "x: sem dado"}
    assert idade("x", 9_000, 10_000, 5000) == {"idade_s": 1}
    r = idade("candles", 0, 10 * 60_000, 60_000)
    assert r["idade_s"] == 600 and r["alerta"] == "candles: último dado há 10 min"


def test_backup(tmp_path: Path) -> None:
    caminho = tmp_path / "ultimo.json"
    assert ler_backup(str(caminho), 0) == {"alerta": "nenhum backup registrado ainda"}
    caminho.write_text("{lixo")
    assert ler_backup(str(caminho), 0)["alerta"] == "status do backup ilegível"
    caminho.write_text(
        json.dumps({"t": 100 * H, "arquivo": "sinais-x.dump", "bytes": 123, "offsite": True})
    )
    r = ler_backup(str(caminho), 101 * H)
    assert r["arquivo"] == "sinais-x.dump" and r["bytes"] == 123 and r["copia_externa"] is True
    assert "disco_livre_gb" in r
    assert "backup: último dado" in ler_backup(str(caminho), 130 * H)["alerta"]
