"""Rotas do diário com dublês em memória (FastAPI só no CI). Isolamento A × B, CSRF, prints."""

import asyncio
from decimal import Decimal

import pytest

pytest.importorskip("fastapi")

from ..contas.dubles import SO_BTC, admin, cliente  # noqa: E402
from .apoio import App, csrf, entrar, entrar_admin, montar  # noqa: E402

SENHA = "senha-forte-123"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def preparar() -> App:
    app = montar()
    asyncio.run(cliente(app.amb, "ana@exemplo.com"))
    asyncio.run(cliente(app.amb, "bia@exemplo.com"))
    asyncio.run(cliente(app.amb, "so@exemplo.com", recursos=SO_BTC))
    asyncio.run(admin(app.amb))
    app.precos["BTCUSDT"] = Decimal("43120.5")
    return app


def logado(app: App, email: str):  # type: ignore[no-untyped-def]
    c = app.cliente()
    assert entrar(c, email, SENHA).status_code == 200
    return c


def test_entrei_registra_e_o_usuario_b_nunca_ve_nem_mexe() -> None:
    app = preparar()
    a, b = logado(app, "ana@exemplo.com"), logado(app, "bia@exemplo.com")
    r = a.post("/api/diario/entrei", json={"simbolo": "BTCUSDT", "direcao": "VENDA",
                                           "expiracao": "1m"}, headers=csrf(a))  # fmt: skip
    assert r.status_code == 201, r.text
    o = r.json()
    assert o["entrada_t"] == app.amb.relogio.agora_ms() and o["preco_entrada"] == "43120.5"
    assert o["origem"] == "toque" and o["payout"] == 0.87 and o["direcao"] == "VENDA"
    assert o["editavel_ate"] == o["criado_em"] + 300_000 and o["resultado"] is None
    assert [x["id"] for x in a.get("/api/diario/operacoes").json()] == [o["id"]]
    assert b.get("/api/diario/operacoes").json() == []
    assert b.patch(f"/api/diario/operacoes/{o['id']}", json={"nota": "x"},
                   headers=csrf(b)).status_code == 404  # fmt: skip
    assert b.delete(f"/api/diario/operacoes/{o['id']}", headers=csrf(b)).status_code == 404
    assert b.get("/api/diario/estatisticas").json()["n"] == 0
    assert "43120" not in b.get("/api/diario/exportar.csv").text


def test_mutacoes_exigem_csrf_e_entrei_sem_preco_409() -> None:
    app = preparar()
    a = logado(app, "ana@exemplo.com")
    corpo = {"simbolo": "BTCUSDT", "direcao": "COMPRA", "expiracao": "5m"}
    assert a.post("/api/diario/entrei", json=corpo).status_code == 403
    r = a.post("/api/diario/entrei", json={**corpo, "simbolo": "ETHUSDT"}, headers=csrf(a))
    assert r.status_code == 409 and r.json()["erro"]["codigo"] == "preco_indisponivel"
    so = logado(app, "so@exemplo.com")
    r = so.post("/api/diario/entrei", json={**corpo, "simbolo": "ETHUSDT"}, headers=csrf(so))
    assert r.status_code == 403


def test_manual_edicao_resultado_estatisticas_e_csv() -> None:
    app = preparar()
    a = logado(app, "ana@exemplo.com")
    agora = app.amb.relogio.agora_ms()
    r = a.post("/api/diario/operacoes", headers=csrf(a), json={
        "simbolo": "BTCUSDT", "direcao": "COMPRA", "expiracao": "5m", "corretora": "polarium",
        "entrada_t": agora - 3_600_000, "valor_centavos": 1000, "payout": 0.9,
        "resultado": "WIN", "nota": "=cmd", "setup": "rompimento"})  # fmt: skip
    assert r.status_code == 201, r.text
    o = r.json()
    assert o["resultado_fonte"] == "manual" and o["lucro_centavos"] == 900
    assert o["editavel_ate"] is None
    r = a.patch(f"/api/diario/operacoes/{o['id']}", json={"resultado": None}, headers=csrf(a))
    assert r.status_code == 200 and r.json()["resultado"] is None
    r = a.patch(f"/api/diario/operacoes/{o['id']}", json={"resultado": "LOSS"}, headers=csrf(a))
    assert r.json()["lucro_centavos"] == -1000
    est = a.get("/api/diario/estatisticas").json()
    assert est["loss"] == 1 and est["por_setup"][0]["chave"] == "rompimento"
    csv = a.get("/api/diario/exportar.csv")
    assert csv.headers["content-type"].startswith("text/csv") and "'=cmd" in csv.text
    assert a.get("/api/diario/relatorio-semanal").status_code == 200
    assert a.get("/api/diario/risco").json()["mensagens"] == []
    r = a.post("/api/diario/operacoes", headers=csrf(a), json={
        "simbolo": "BTCUSDT", "direcao": "COMPRA", "expiracao": "5m", "corretora": "exnova",
        "entrada_t": agora, "valor_centavos": 1000, "payout": 1.5})  # fmt: skip
    assert r.status_code == 422


def test_print_valida_tipo_tamanho_e_dono() -> None:
    app = preparar()
    a, b = logado(app, "ana@exemplo.com"), logado(app, "bia@exemplo.com")
    h = {**csrf(a), "Content-Type": "image/png"}
    r = a.post("/api/diario/prints", content=PNG, headers=h)
    assert r.status_code == 201 and r.json()["tipo"] == "image/png"
    pid = r.json()["id"]
    g = a.get(f"/api/diario/prints/{pid}")
    assert g.status_code == 200 and g.content == PNG
    assert g.headers["content-type"] == "image/png"
    assert g.headers["content-disposition"].startswith("attachment")
    assert g.headers["x-content-type-options"] == "nosniff"
    assert b.get(f"/api/diario/prints/{pid}").status_code == 404
    r = a.post("/api/diario/prints", content=b"<svg/>", headers=h)
    assert r.status_code == 422 and r.json()["erro"]["codigo"] == "print_invalido"
    r = a.post("/api/diario/prints", content=PNG + b"\x00" * (2 * 1024 * 1024), headers=h)
    assert r.status_code == 422 and r.json()["erro"]["codigo"] == "print_grande"
    # print de outro usuário não pode ser anexado
    r = b.post("/api/diario/operacoes", headers=csrf(b), json={
        "simbolo": "BTCUSDT", "direcao": "COMPRA", "expiracao": "5m", "corretora": "exnova",
        "entrada_t": app.amb.relogio.agora_ms(), "valor_centavos": 1, "payout": 0.8,
        "print_id": pid})  # fmt: skip
    assert r.status_code == 404


def test_importar_previa_e_confirmar_e_preferencias() -> None:
    app = preparar()
    a = logado(app, "ana@exemplo.com")
    corpo = {"corretora": "exnova",
             "texto": "Data\tAtivo\tDir\tValor\n24/11/2026 23:50\tBTC/USD\tcall\tR$ 10,00\n"
                      "24/11/2026 23:50\tXAU\tcall\t10\n",
             "mapeamento": {"colunas": {"horario": 0, "ativo": 1, "direcao": 2, "valor": 3},
                            "cabecalho": True, "expiracao_padrao": "5m"}}  # fmt: skip
    p = a.post("/api/diario/importar/previa", json=corpo, headers=csrf(a)).json()
    assert (p["validas"], p["invalidas"], p["duplicadas"]) == (1, 1, 0)
    assert a.get("/api/diario/operacoes").json() == []
    r = a.post("/api/diario/importar", json=corpo, headers=csrf(a)).json()
    assert r == {"importadas": 1, "ignoradas": 1}
    prefs = a.get("/api/diario/preferencias").json()
    assert prefs["mapeamentos"]["exnova"]["colunas"]["horario"] == 0
    ruim = {**corpo, "mapeamento": {"colunas": {"ativo": 1}}}
    r = a.post("/api/diario/importar/previa", json=ruim, headers=csrf(a))
    assert r.status_code == 422 and r.json()["erro"]["codigo"] == "mapeamento_invalido"
    r = a.put("/api/diario/preferencias", headers=csrf(a), json={
        "corretora": "polarium", "banca_centavos": 100000, "risco_pct": 2,
        "consentimento_dados": True})  # fmt: skip
    assert r.status_code == 200 and r.json()["consentimento_em"] is not None
    assert r.json()["mapeamentos"]["exnova"]["cabecalho"] is True
    assert a.delete("/api/diario", headers=csrf(a)).json() == {"apagadas": 1}


def test_admin_ve_so_o_agregado_e_cliente_nao() -> None:
    app = preparar()
    a = logado(app, "ana@exemplo.com")
    adm = app.cliente()
    entrar_admin(app, adm)
    r = adm.get("/api/admin/diario/agregado").json()
    assert r == {"usuarios_consentidos": None, "minimo_usuarios": 5, "grupos": [], "ocultos": 0}
    assert a.get("/api/admin/diario/agregado").status_code == 403
