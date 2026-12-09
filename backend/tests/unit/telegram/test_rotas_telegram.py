import asyncio
from collections import Counter
from typing import Any

import pytest

pytest.importorskip("fastapi")

from sinais.telegram.repositorio import RepositorioTelegramMemoria  # noqa: E402
from sinais.telegram.servico_api import ServicoTelegramApi  # noqa: E402

from ..api.apoio import T0, App, csrf, entrar, entrar_admin, montar  # noqa: E402
from ..contas.dubles import admin, cliente  # noqa: E402


def preparar(
    status: dict[str, Any] | None, segredo: str | None = None
) -> tuple[App, RepositorioTelegramMemoria, list[str]]:
    app = montar()
    asyncio.run(cliente(app.amb, "ana@exemplo.com"))
    asyncio.run(admin(app.amb))
    repo, cont, recebidos = RepositorioTelegramMemoria(), Counter[str](), []

    async def ler() -> dict[str, Any] | None:
        return status

    async def limitar(k: str, j: int) -> int:
        cont[k] += 1
        return cont[k]

    async def empurrar(c: str) -> None:
        recebidos.append(c)

    app.servicos.telegram = ServicoTelegramApi(
        repo, ler, lambda: T0, limitar, None, webhook_segredo=segredo, empurrar_update=empurrar
    )
    return app, repo, recebidos


ATIVO = {"ativo": True, "modo": "polling", "bot": "ravora_bot", "canal": True, "admin": True}


def logada(app: App):  # type: ignore[no-untyped-def]
    c = app.cliente()
    assert entrar(c, "ana@exemplo.com", "senha-forte-123").status_code == 200
    return c


def test_ligar_e_desligar_pelo_perfil() -> None:
    app, repo, _ = preparar(ATIVO)
    c = logada(app)
    assert c.get("/api/telegram").json()["vinculado"] is False
    assert c.post("/api/telegram/ligacao").status_code == 403  # sem CSRF
    r = c.post("/api/telegram/ligacao", headers=csrf(c))
    assert r.status_code == 200 and r.json()["url"].startswith("https://t.me/ravora_bot?start=")
    uid = c.get("/api/eu").json()["id"]
    asyncio.run(repo.vincular(uid, 77, T0))
    assert c.get("/api/telegram").json()["vinculado"] is True
    r = c.patch(
        "/api/telegram/preferencias",
        json={
            "tipos": {"sinais": False},
            "altera_silencio": True,
            "silencio_inicio": 22,
            "silencio_fim": 7,
        },
        headers=csrf(c),
    )
    assert (
        r.status_code == 200
        and r.json()["silencio_inicio"] == 22
        and r.json()["tipos"]["sinais"] is False
    )
    assert c.delete("/api/telegram", headers=csrf(c)).status_code == 204
    assert c.get("/api/telegram").json()["vinculado"] is False


def test_desligado_mostra_aviso_e_nao_gera_link() -> None:
    app, _, _ = preparar({"ativo": False})
    c = logada(app)
    e = c.get("/api/telegram").json()
    assert e["disponivel"] is False and "SINAIS_TELEGRAM_TOKEN" in e["aviso"]
    assert c.post("/api/telegram/ligacao", headers=csrf(c)).status_code == 503


def test_contato_lgpd_exige_consentimento() -> None:
    app, _, _ = preparar(ATIVO)
    c = logada(app)
    assert c.get("/api/eu/contato").json()["consentimento"] is False
    assert (
        c.put(
            "/api/eu/contato",
            json={"telefone": "11 91234-5678", "consentimento": False},
            headers=csrf(c),
        ).json()["telefone"]
        is None
    )
    assert (
        c.put(
            "/api/eu/contato", json={"telefone": None, "consentimento": True}, headers=csrf(c)
        ).status_code
        == 422
    )
    r = c.put(
        "/api/eu/contato",
        json={"telefone": "(11) 91234-5678", "consentimento": True},
        headers=csrf(c),
    )
    assert r.json()["telefone"] == "+5511912345678" and r.json()["consentimento_em"] == T0
    assert (
        c.put(
            "/api/eu/contato", json={"telefone": "1", "consentimento": True}, headers=csrf(c)
        ).status_code
        == 422
    )


def test_admin_telegram_status_previa_e_posts_so_para_admin() -> None:
    app, _, _ = preparar({"ativo": False})
    c = logada(app)
    for m, u in (("get", "/api/admin/telegram"), ("get", "/api/admin/telegram/posts")):
        assert getattr(c, m)(u).status_code == 403
    adm = app.cliente()
    entrar_admin(app, adm)
    assert adm.get("/api/admin/telegram").json()["ativo"] is False
    assert (
        "risco"
        in adm.post("/api/admin/telegram/previa", json={"texto": "Oi"}, headers=csrf(adm))
        .json()["html"]
        .lower()
    )
    r = adm.post(
        "/api/admin/telegram/posts",
        json={"texto": "Oi", "agendado_para": T0 + 1000},
        headers=csrf(adm),
    )
    assert r.status_code == 201
    assert len(adm.get("/api/admin/telegram/posts").json()) == 1
    assert (
        adm.delete(f"/api/admin/telegram/posts/{r.json()['id']}", headers=csrf(adm)).status_code
        == 204
    )
    assert (
        adm.delete(f"/api/admin/telegram/posts/{r.json()['id']}", headers=csrf(adm)).status_code
        == 409
    )


def test_webhook_com_cabecalho_secreto() -> None:
    app, _, recebidos = preparar(ATIVO, segredo="seg-123")
    c = app.cliente()
    url = "/api/telegram/webhook"
    assert c.post(url, content="{}").status_code == 403
    assert (
        c.post(url, content="{}", headers={"X-Telegram-Bot-Api-Secret-Token": "x"}).status_code
        == 403
    )
    assert (
        c.post(
            url, content='{"update_id": 1}', headers={"X-Telegram-Bot-Api-Secret-Token": "seg-123"}
        ).status_code
        == 204
    )
    assert recebidos == ['{"update_id": 1}']
    sem, _, _ = preparar(ATIVO)
    assert sem.cliente().post(url, content="{}").status_code == 404
