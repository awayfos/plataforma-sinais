"""Alertas do usuário (isolamento, limites) e "Mente da IA" (só admin)."""

import asyncio

import pytest

pytest.importorskip("fastapi")

from sinais.core.dominio import Expiracao  # noqa: E402
from sinais.ia_trader.estatisticas import OperacaoIA  # noqa: E402
from sinais.ia_trader.pesos import Pesos  # noqa: E402

from ..contas.dubles import SO_BTC, admin, cliente  # noqa: E402
from .apoio import App, csrf, entrar, entrar_admin, montar  # noqa: E402

SENHA = "senha-forte-123"
CORPO = {"simbolo": "BTCUSDT", "tipo": "preco", "parametros": {"nivel": 47000, "sentido": "acima"}}


def preparar() -> App:
    app = montar()
    asyncio.run(cliente(app.amb, "ana@exemplo.com"))
    asyncio.run(cliente(app.amb, "bia@exemplo.com"))
    asyncio.run(cliente(app.amb, "so@exemplo.com", recursos=SO_BTC))
    asyncio.run(admin(app.amb))
    return app


def logado(app: App, email: str):  # type: ignore[no-untyped-def]
    c = app.cliente()
    assert entrar(c, email, SENHA).status_code == 200
    return c


def test_alertas_sao_isolados_por_usuario() -> None:
    app = preparar()
    a, b = logado(app, "ana@exemplo.com"), logado(app, "bia@exemplo.com")
    r = a.post("/api/alertas", json=CORPO, headers=csrf(a))
    assert r.status_code == 201 and r.json()["ativo"] is True
    id_ = r.json()["id"]
    assert [x["id"] for x in a.get("/api/alertas").json()] == [id_]
    assert b.get("/api/alertas").json() == []
    assert b.delete(f"/api/alertas/{id_}", headers=csrf(b)).status_code == 404
    assert b.post(f"/api/alertas/{id_}/disparado", headers=csrf(b)).status_code == 404
    assert len(a.get("/api/alertas").json()) == 1
    assert a.delete(f"/api/alertas/{id_}", headers=csrf(a)).status_code == 204


def test_alerta_exige_csrf_ativo_do_plano_e_parametros_validos() -> None:
    app = preparar()
    a = logado(app, "ana@exemplo.com")
    assert a.post("/api/alertas", json=CORPO).status_code == 403  # sem CSRF
    ruim = {**CORPO, "parametros": {"nivel": -1, "sentido": "acima"}}
    assert a.post("/api/alertas", json=ruim, headers=csrf(a)).status_code == 422
    so = logado(app, "so@exemplo.com")
    eth = {**CORPO, "simbolo": "ETHUSDT"}
    assert so.post("/api/alertas", json=eth, headers=csrf(so)).status_code == 403
    assert logado(app, "ana@exemplo.com").get("/api/alertas").status_code == 200
    assert app.cliente().get("/api/alertas").status_code == 401


def test_alerta_de_situacao_exige_modo_avancado_no_plano() -> None:
    app = preparar()
    corpo = {**CORPO, "tipo": "situacao", "parametros": {"variacao": "S1"}}
    so = logado(app, "so@exemplo.com")  # plano sem modo avançado
    r = so.post("/api/alertas", json=corpo, headers=csrf(so))
    assert r.status_code == 403


def test_mente_da_ia_so_para_admin() -> None:
    app = preparar()
    razoes = [{"id": "pressao", "sinal": -1, "forca": 0.5, "texto": "t"}]
    op = OperacaoIA(
        "a1", "BTCUSDT", -1, Expiracao.M15, razoes, -3.0, 0.6, 0, "WIN",
        texto="03:53 — vou vender", decisao_t=1,
    )  # fmt: skip
    asyncio.run(app.servicos.ia.registrar(op))
    asyncio.run(app.servicos.ia.salvar_pesos(Pesos.inicial()))
    cli = logado(app, "ana@exemplo.com")
    adm = app.cliente()
    entrar_admin(app, adm)
    for rota in ("feed", "operacoes", "estatisticas", "pesos"):
        assert cli.get(f"/api/admin/ia/{rota}").status_code == 403
        assert app.cliente().get(f"/api/admin/ia/{rota}").status_code == 401
        assert adm.get(f"/api/admin/ia/{rota}").status_code == 200
    est = adm.get("/api/admin/ia/estatisticas").json()
    assert est["n"] == 1 and est["wins"] == 1 and "não validado" in est["aviso"]
    assert adm.get("/api/admin/ia/operacoes").json()[0]["texto"].startswith("03:53")
    # operações de papel nunca aparecem nas rotas do cliente
    assert cli.get("/api/sinais/area").json() == []
