"""Rotas: correções da revisão do PR #21 (FastAPI só no CI)."""

import asyncio
from decimal import Decimal

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from sinais.core.dominio import Direcao, Expiracao  # noqa: E402
from sinais.operacoes.liquidacao import ResultadoOperacao  # noqa: E402
from sinais.operacoes.modelos import PUBLICO, EstadoEstrategia, NovoSinal  # noqa: E402

from ..contas.dubles import T0, admin, cliente  # noqa: E402
from .apoio import App, csrf, entrar, entrar_admin, montar  # noqa: E402

M = 60_000
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
MAIOR_QUE_INT64 = 2**63


def preparar() -> tuple[App, TestClient, TestClient]:
    app = montar()
    asyncio.run(cliente(app.amb))
    asyncio.run(admin(app.amb))
    app.precos["BTCUSDT"] = Decimal("43120.5")
    c = app.cliente()
    assert entrar(c, "ana@exemplo.com", "senha-forte-123").status_code == 200
    adm = app.cliente()
    entrar_admin(app, adm)
    return app, c, adm


def test_ids_alem_do_int64_dao_422() -> None:
    _, c, _ = preparar()
    for metodo, rota in [
        ("PATCH", f"/api/diario/operacoes/{MAIOR_QUE_INT64}"),
        ("DELETE", f"/api/diario/operacoes/{MAIOR_QUE_INT64}"),
        ("GET", f"/api/diario/prints/{MAIOR_QUE_INT64}"),
        ("DELETE", f"/api/diario/prints/{MAIOR_QUE_INT64}"),
    ]:
        r = c.request(metodo, rota, headers=csrf(c), json={} if metodo == "PATCH" else None)
        assert r.status_code == 422, (metodo, rota, r.status_code)


def test_print_tipo_declarado_precisa_bater_e_delete_print() -> None:
    _, c, _ = preparar()
    r = c.post("/api/diario/prints", content=PNG, headers={**csrf(c), "Content-Type": "image/jpeg"})
    assert r.status_code == 422 and r.json()["erro"]["codigo"] == "print_invalido"
    r = c.post("/api/diario/prints", content=PNG, headers={**csrf(c), "Content-Type": "image/png"})
    pid = r.json()["id"]
    assert c.delete(f"/api/diario/prints/{pid}", headers=csrf(c)).status_code == 204
    assert c.get(f"/api/diario/prints/{pid}").status_code == 404


def test_sinal_id_so_fica_se_for_publico_visivel_e_na_janela() -> None:
    app, c, _ = preparar()
    d = T0 - 2 * M
    s = asyncio.run(
        app.sinais.inserir(
            NovoSinal(
                "modelo_v2:v1",
                "BTCUSDT",
                Direcao.VENDA,
                Expiracao.M15,
                d,
                T0 + 3 * M,
                Decimal(1),
                None,
                T0 + 15 * M,
                PUBLICO,
                d + 5000,
            )  # fmt: skip
        )
    )
    assert s is not None
    corpo = {"simbolo": "BTCUSDT", "direcao": "VENDA", "expiracao": "15m", "sinal_id": s.id}
    assert c.post("/api/diario/entrei", json=corpo, headers=csrf(c)).json()["sinal_id"] == s.id
    for errado in ({"sinal_id": "inventado"}, {"direcao": "COMPRA"}, {"expiracao": "5m"}):
        r = c.post("/api/diario/entrei", json={**corpo, **errado}, headers=csrf(c))
        assert r.status_code == 201 and r.json()["sinal_id"] is None, errado


def test_resultado_corrigivel_depois_de_5_min_pela_api() -> None:
    app, c, _ = preparar()
    corpo = {"simbolo": "BTCUSDT", "direcao": "VENDA", "expiracao": "1m"}
    o = c.post("/api/diario/entrei", json=corpo, headers=csrf(c)).json()
    app.amb.relogio.avancar(6 * M)
    r = c.patch(f"/api/diario/operacoes/{o['id']}", json={"resultado": "WIN"}, headers=csrf(c))
    assert r.status_code == 200 and r.json()["resultado"] == "WIN"
    r = c.patch(f"/api/diario/operacoes/{o['id']}", json={"direcao": "COMPRA"}, headers=csrf(c))
    assert r.status_code == 409 and r.json()["erro"]["codigo"] == "edicao_encerrada"


def test_possivel_duplicada_na_previa_e_confirmacao() -> None:
    app, c, _ = preparar()
    corpo = {"simbolo": "BTCUSDT", "direcao": "COMPRA", "expiracao": "5m"}
    c.post("/api/diario/entrei", json=corpo, headers=csrf(c))  # T0 = 25/11/2026 00:00 em Brasília
    imp = {
        "corretora": "exnova",
        "texto": "25/11/2026 00:00:03\tBTC\tcompra\t50\t5m",
        "mapeamento": {"colunas": {"horario": 0, "ativo": 1, "direcao": 2, "valor": 3,
                                   "expiracao": 4}},
    }  # fmt: skip
    p = c.post("/api/diario/importar/previa", json=imp, headers=csrf(c)).json()
    assert p["possiveis_duplicadas"] == 1 and p["validas"] == 0 and p["excedentes"] == 0
    assert p["linhas"][0]["possivel_duplicada"] is True
    assert c.post("/api/diario/importar", json=imp, headers=csrf(c)).json()["importadas"] == 0
    r = c.post("/api/diario/importar", json={**imp, "confirmar": [1]}, headers=csrf(c)).json()
    assert r["importadas"] == 1


def test_rearmar_estrategia_e_auditado() -> None:
    app, c, adm = preparar()
    corpo = {"estrategia": "modelo_v2:v1", "simbolo": "BTCUSDT", "expiracao": "15m"}
    assert adm.post("/api/admin/sombra/rearmar", json=corpo, headers=csrf(adm)).status_code == 404
    asyncio.run(
        app.sinais.definir_estado(
            EstadoEstrategia("modelo_v2:v1", "BTCUSDT", Expiracao.M15, False, "desligada", True, T0)
        )
    )
    assert c.post("/api/admin/sombra/rearmar", json=corpo, headers=csrf(c)).status_code == 403
    assert adm.post("/api/admin/sombra/rearmar", json=corpo, headers=csrf(adm)).status_code == 204
    e = asyncio.run(app.sinais.estado("modelo_v2:v1", "BTCUSDT", Expiracao.M15))
    assert e is not None and e.ligada and e.rearmado_em == app.amb.relogio.agora_ms()
    acoes = [a["acao"] for a in adm.get("/api/admin/auditoria").json()]
    assert "estrategia.rearmar" in acoes


def test_estatisticas_publicas_agregadas_com_cache_e_limite() -> None:
    app, c, _ = preparar()
    anon = app.cliente()
    for i, r in enumerate([ResultadoOperacao.WIN, ResultadoOperacao.LOSS]):
        d = T0 - 600 * M + i * 20 * M
        s = asyncio.run(
            app.sinais.inserir(
                NovoSinal(
                    "modelo_v2:v1",
                    "BTCUSDT",
                    Direcao.VENDA,
                    Expiracao.M15,
                    d,
                    d + M,
                    Decimal(1),
                    None,
                    d + 15 * M,
                    PUBLICO,
                    d + 5000,
                )  # fmt: skip
            )
        )
        assert s
        asyncio.run(app.sinais.liquidar(s.id, Decimal(1), Decimal(1), r, d + 16 * M))
    [e] = anon.get("/api/publico/estatisticas").json()
    assert (e["n"], e["taxa"]) == (2, 0.5)
    status = [anon.get("/api/publico/estatisticas").status_code for _ in range(70)]
    assert 429 in status


def test_agregado_admin_sem_total_com_poucos_usuarios() -> None:
    _, _, adm = preparar()
    assert adm.get("/api/admin/diario/agregado").json()["usuarios_consentidos"] is None
