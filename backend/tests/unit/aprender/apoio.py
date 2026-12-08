"""Catálogo mínimo em pasta temporária para os testes de progresso e de rotas."""

import json
from pathlib import Path

from sinais.aprender.conteudo import Catalogo, carregar_catalogo

TEXTO = " ".join(["palavra"] * 320)


def cabecalho(aula_id: str, trilha: str, ordem: int) -> dict[str, object]:
    return {
        "id": aula_id,
        "trilha": trilha,
        "ordem": ordem,
        "titulo": f"Aula {aula_id}",
        "descricao": "Descrição de teste com mais de vinte caracteres.",
        "versao": 2,
        "atualizado_em": "2026-12-01",
        "minutos": 10,
        "objetivos": ["Objetivo um", "Objetivo dois"],
        "termos": [],
        "resumo": ["Ponto um", "Ponto dois", "Ponto três"],
        "fontes": [
            {"titulo": "Fonte A", "editora": "Editora", "url": "https://exemplo.org/a"},
            {"titulo": "Fonte B", "editora": "Editora", "url": "https://exemplo.org/b"},
        ],
        "quiz": [
            {
                "pergunta": f"Pergunta número {i}?",
                "alternativas": ["A", "B", "C", "D"],
                "correta": i % 4,
                "explicacao": "Explicação suficientemente longa para o teste.",
            }
            for i in range(5)
        ],
    }


def escrever_aula(pasta: Path, cab: dict[str, object], corpo: str | None = None) -> None:
    texto = corpo if corpo is not None else f"## Texto\n\n{TEXTO}\n\n## Erros comuns\n\n- Um.\n"
    (pasta / "aulas" / f"{cab['id']}.md").write_text(
        "---\n" + json.dumps(cab, ensure_ascii=False) + "\n---\n" + texto, "utf-8"
    )


def catalogo_teste(pasta: Path) -> Catalogo:
    (pasta / "aulas").mkdir(parents=True)
    (pasta / "figuras").mkdir()
    trilhas = {
        "trilhas": [
            {"id": "iniciante", "titulo": "Iniciante", "descricao": "d", "aulas": ["a1", "a2"]},
            {"id": "intermediario", "titulo": "Intermediário", "descricao": "d", "aulas": ["b1"]},
            {"id": "avancado", "titulo": "Avançado", "descricao": "d", "aulas": ["c1"]},
        ]
    }
    (pasta / "trilhas.json").write_text(json.dumps(trilhas), "utf-8")
    for aula_id, trilha, ordem in (
        ("a1", "iniciante", 1),
        ("a2", "iniciante", 2),
        ("b1", "intermediario", 1),
        ("c1", "avancado", 1),
    ):
        escrever_aula(pasta, cabecalho(aula_id, trilha, ordem))
    return carregar_catalogo(pasta)


# Gabarito das aulas de teste: pergunta i tem a alternativa i % 4 correta.
GABARITO = [i % 4 for i in range(5)]
ERRADAS = [(i + 1) % 4 for i in range(5)]
