"""Rotas de educação: portão do plano (``recursos.cursos``), quiz no servidor, treino causal e
isolamento entre usuários (FastAPI só no CI)."""

import asyncio
import random
import re
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from sinais.aprender.conteudo import carregar_catalogo  # noqa: E402
from sinais.aprender.progresso import RepositorioProgressoMemoria, ServicoAprender  # noqa: E402
from sinais.contas.modelos import Recursos  # noqa: E402
from sinais.treino.servico import (  # noqa: E402
    LimitesMemoria,
    RepositorioTreinoMemoria,
    ServicoTreino,
)

from ..aprender.apoio import ERRADAS, GABARITO, catalogo_teste  # noqa: E402
from ..contas.dubles import SO_BTC, TODOS, D, cliente  # noqa: E402
from ..contas.dubles import T0 as T0_CONTAS  # noqa: E402
from ..treino.test_treino import serie  # noqa: E402
from .apoio import App, csrf, entrar, montar  # noqa: E402

SENHA = "senha-forte-123"
SO_BTC_COM_CURSOS = Recursos(("BTCUSDT",), ("1m", "5m"), False, True)


def preparar(tmp_path: Path, treino: bool = True) -> App:
    app = montar()
    app.servicos.aprender = ServicoAprender(
        RepositorioProgressoMemoria(), app.amb.relogio, catalogo_teste(tmp_path)
    )
    if treino:
        asyncio.run(app.candles.inserir(serie(2400)))
        app.servicos.treino = ServicoTreino(
            RepositorioTreinoMemoria(),
            app.servicos.mercado,
            LimitesMemoria(app.candles),
            app.amb.relogio,
            random.Random(11),  # noqa: S311 - sorteio reproduzível no teste
            janela_analise=300,
        )
    asyncio.run(cliente(app.amb, "ana@exemplo.com", recursos=TODOS))
    asyncio.run(cliente(app.amb, "bia@exemplo.com", recursos=TODOS))
    asyncio.run(cliente(app.amb, "caio@exemplo.com", recursos=SO_BTC))
    asyncio.run(cliente(app.amb, "duda@exemplo.com", recursos=TODOS, fim=T0_CONTAS - D))
    return app


def logado(app: App, email: str) -> TestClient:
    c = app.cliente()
    r = entrar(c, email, SENHA)
    assert r.status_code == 200, r.text
    return c


def codigo(r: Any) -> str:
    return r.json()["erro"]["codigo"]  # type: ignore[no-any-return]


ROTAS = [
    ("get", "/api/aprender/trilhas", None),
    ("get", "/api/aprender/progresso", None),
    ("get", "/api/aprender/aulas/a1", None),
    ("post", "/api/aprender/aulas/a1/quiz", {"respostas": GABARITO}),
    ("get", "/api/treino/estatisticas", None),
    ("post", "/api/treino/rodadas", {"simbolo": "BTCUSDT", "tg": "1m"}),
    ("post", "/api/treino/rodadas/1/resposta", {"decisao": "COMPRA", "expiracao": "5m"}),
]


def _chamar(c: TestClient, metodo: str, rota: str, corpo: Any) -> Any:
    if metodo == "get":
        return c.get(rota)
    return c.post(rota, json=corpo, headers=csrf(c))


@pytest.mark.parametrize(("metodo", "rota", "corpo"), ROTAS)
def test_portao_sessao_assinatura_e_plano(
    tmp_path: Path, metodo: str, rota: str, corpo: Any
) -> None:
    app = preparar(tmp_path)
    anonimo = app.cliente()
    assert _chamar(anonimo, metodo, rota, corpo).status_code == 401
    r = _chamar(logado(app, "caio@exemplo.com"), metodo, rota, corpo)
    assert r.status_code == 403 and codigo(r) == "recurso_nao_incluido"
    r = _chamar(logado(app, "duda@exemplo.com"), metodo, rota, corpo)
    assert r.status_code == 402 and codigo(r) == "assinatura_vencida"


def test_mutacoes_exigem_csrf(tmp_path: Path) -> None:
    app = preparar(tmp_path)
    c = logado(app, "ana@exemplo.com")
    r = c.post("/api/aprender/aulas/a1/quiz", json={"respostas": GABARITO})
    assert r.status_code == 403 and codigo(r) == "csrf_invalido"
    r = c.post("/api/treino/rodadas", json={"simbolo": "BTCUSDT"})
    assert r.status_code == 403 and codigo(r) == "csrf_invalido"


def test_aula_publica_sem_gabarito_e_quiz_corrigido_no_servidor(tmp_path: Path) -> None:
    app = preparar(tmp_path)
    c = logado(app, "ana@exemplo.com")
    aula = c.get("/api/aprender/aulas/a1").json()
    assert aula["anterior"] is None and aula["proxima"] == "a2" and aula["progresso"] is None
    for p in aula["quiz"]:
        assert set(p) == {"pergunta", "alternativas"}
    assert len(aula["fontes"]) == 2 and "## Erros comuns" in aula["corpo"]
    r = c.post("/api/aprender/aulas/a1/quiz", json={"respostas": ERRADAS}, headers=csrf(c))
    assert r.status_code == 200
    assert r.json()["aprovada"] is False and r.json()["acertos"] == 0
    assert [x["correta"] for x in r.json()["correcao"]] == GABARITO
    r = c.post("/api/aprender/aulas/a1/quiz", json={"respostas": GABARITO}, headers=csrf(c))
    assert r.json()["aprovada"] is True and r.json()["progresso"]["tentativas"] == 2
    r = c.post("/api/aprender/aulas/a2/quiz", json={"respostas": GABARITO}, headers=csrf(c))
    assert r.json()["certificado_novo"]["trilha"] == "iniciante"
    trilhas = c.get("/api/aprender/trilhas").json()
    assert trilhas["nota_minima"] == 0.7
    ini = trilhas["trilhas"][0]
    assert ini["concluidas"] == 2 and ini["certificado"]["trilha"] == "iniciante"
    r = c.post("/api/aprender/aulas/a1/quiz", json={"respostas": [0]}, headers=csrf(c))
    assert r.status_code == 422 and codigo(r) == "respostas_invalidas"
    assert c.get("/api/aprender/aulas/nao-existe").status_code == 404


def test_progresso_de_a_nunca_aparece_para_b(tmp_path: Path) -> None:
    app = preparar(tmp_path)
    a, b = logado(app, "ana@exemplo.com"), logado(app, "bia@exemplo.com")
    for aula in ("a1", "a2"):
        a.post(f"/api/aprender/aulas/{aula}/quiz", json={"respostas": GABARITO}, headers=csrf(a))
    assert len(a.get("/api/aprender/progresso").json()["certificados"]) == 1
    assert b.get("/api/aprender/progresso").json() == {"aulas": [], "certificados": []}
    assert b.get("/api/aprender/aulas/a1").json()["progresso"] is None
    assert b.get("/api/aprender/trilhas").json()["trilhas"][0]["concluidas"] == 0


def test_treino_revela_so_depois_da_resposta_e_uma_vez(tmp_path: Path) -> None:
    app = preparar(tmp_path)
    c = logado(app, "ana@exemplo.com")
    r = c.post("/api/treino/rodadas", json={"simbolo": "BTCUSDT", "tg": "1m"}, headers=csrf(c))
    assert r.status_code == 201, r.text
    rodada = r.json()
    assert set(rodada) == {"id", "simbolo", "tg", "preco_entrada", "candles", "vencimentos"}
    # Só tempos relativos ao corte (negativos para o contexto) e preços rebaseados (entrada = 100).
    assert rodada["preco_entrada"] == "100"
    assert rodada["candles"] and all(x["t"] < 0 for x in rodada["candles"])
    assert rodada["candles"][-1]["t"] == -60_000
    assert all(0 < v <= 3_600_000 * 24 for v in rodada["vencimentos"].values())
    url = f"/api/treino/rodadas/{rodada['id']}/resposta"
    r = c.post(url, json={"decisao": "VENDA", "expiracao": "15m"}, headers=csrf(c))
    assert r.status_code == 200, r.text
    rev = r.json()
    corte = rev["corte_t"]
    assert rev["resultado"] in {"WIN", "LOSS", "EMPATE"}
    assert rev["vencimento_t"] == corte + rodada["vencimentos"]["15m"]
    assert len(rev["candles"]) == len(rodada["candles"])
    assert all(x["t"] + 60_000 <= corte for x in rev["candles"])
    assert rev["futuro"] and all(x["t"] >= corte for x in rev["futuro"])
    assert rev["analise"]["t"] == corte - 60_000
    assert rev["estatisticas"]["rodadas"] == 1
    assert rev["estatisticas"]["equilibrio"] == pytest.approx(1 / 1.86)
    r = c.post(url, json={"decisao": "COMPRA", "expiracao": "5m"}, headers=csrf(c))
    assert r.status_code == 409 and codigo(r) == "rodada_respondida"
    r = c.post(url, json={"decisao": "TALVEZ", "expiracao": "5m"}, headers=csrf(c))
    assert r.status_code == 422


def test_criacao_da_rodada_nao_vaza_data_nem_preco_real(tmp_path: Path) -> None:
    app = preparar(tmp_path)
    c = logado(app, "ana@exemplo.com")
    r = c.post("/api/treino/rodadas", json={"simbolo": "BTCUSDT", "tg": "1m"}, headers=csrf(c))
    assert r.status_code == 201, r.text
    texto = r.text
    assert "corte_t" not in texto
    assert not re.search(r"\d{4}-\d{2}-\d{2}", texto)  # nenhum ISO 8601
    corte = int(
        c.post(
            f"/api/treino/rodadas/{r.json()['id']}/resposta",
            json={"decisao": "COMPRA", "expiracao": "5m"},
            headers=csrf(c),
        ).json()["corte_t"]
    )
    assert re.search(r"\d{10,}", texto) is None  # nenhum epoch (s ou ms)
    assert str(corte) not in texto
    antes = r.json()["candles"][-1]
    assert antes["c"] == "100"


def test_responder_exige_ativo_ainda_no_plano(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = preparar(tmp_path)
    c = logado(app, "ana@exemplo.com")
    r = c.post("/api/treino/rodadas", json={"simbolo": "BTCUSDT", "tg": "1m"}, headers=csrf(c))
    url = f"/api/treino/rodadas/{r.json()['id']}/resposta"
    monkeypatch.setattr("sinais.api.rotas.mercado.pode_ver_ativo", lambda ctx, simbolo: False)
    r = c.post(url, json={"decisao": "COMPRA", "expiracao": "5m"}, headers=csrf(c))
    assert r.status_code == 403 and codigo(r) == "ativo_nao_incluido"
    monkeypatch.undo()
    r = c.post(url, json={"decisao": "COMPRA", "expiracao": "5m"}, headers=csrf(c))
    assert r.status_code == 200  # a rodada continua aberta


def test_treino_isolado_e_ativo_do_plano(tmp_path: Path) -> None:
    app = preparar(tmp_path)
    a, b = logado(app, "ana@exemplo.com"), logado(app, "bia@exemplo.com")
    r = a.post("/api/treino/rodadas", json={"simbolo": "BTCUSDT"}, headers=csrf(a))
    url = f"/api/treino/rodadas/{r.json()['id']}/resposta"
    r = b.post(url, json={"decisao": "COMPRA", "expiracao": "5m"}, headers=csrf(b))
    assert r.status_code == 404 and codigo(r) == "rodada_inexistente"
    a.post(url, json={"decisao": "COMPRA", "expiracao": "5m"}, headers=csrf(a))
    assert a.get("/api/treino/estatisticas").json()["rodadas"] == 1
    assert b.get("/api/treino/estatisticas").json()["rodadas"] == 0
    r = a.post("/api/treino/rodadas", json={"simbolo": "XRPUSDT"}, headers=csrf(a))
    assert r.status_code == 404 and codigo(r) == "ativo_desconhecido"
    r = a.post("/api/treino/rodadas", json={"simbolo": "ETHUSDT"}, headers=csrf(a))
    assert r.status_code == 404 and codigo(r) == "historico_insuficiente"


def test_ativo_fora_do_plano_no_treino() -> None:
    app = montar()
    asyncio.run(cliente(app.amb, "eva@exemplo.com", recursos=SO_BTC_COM_CURSOS))
    c = logado(app, "eva@exemplo.com")
    r = c.post("/api/treino/rodadas", json={"simbolo": "ETHUSDT"}, headers=csrf(c))
    assert r.status_code == 403 and codigo(r) == "ativo_nao_incluido"


def test_treino_indisponivel_sem_servico(tmp_path: Path) -> None:
    app = preparar(tmp_path, treino=False)
    c = logado(app, "ana@exemplo.com")
    r = c.get("/api/treino/estatisticas")
    assert r.status_code == 503 and codigo(r) == "treino_indisponivel"


def test_conteudo_real_servido_sem_gabarito() -> None:
    app = montar()
    asyncio.run(cliente(app.amb, "ana@exemplo.com", recursos=TODOS))
    c = logado(app, "ana@exemplo.com")
    catalogo = carregar_catalogo()
    trilhas = c.get("/api/aprender/trilhas").json()["trilhas"]
    assert sum(len(t["aulas"]) for t in trilhas) == len(catalogo.aulas)
    for aula_id in catalogo.aulas:
        corpo = c.get(f"/api/aprender/aulas/{aula_id}").json()
        assert all(set(p) == {"pergunta", "alternativas"} for p in corpo["quiz"])
        assert set(corpo["figuras"]) == set(catalogo.aulas[aula_id].figuras)
