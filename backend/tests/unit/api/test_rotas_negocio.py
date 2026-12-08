"""Rotas do negócio: site público, cadastro, Pix (webhook assinado) e admin (FastAPI só no CI)."""

import asyncio
from typing import Any

import pytest

pytest.importorskip("fastapi")

from sinais.contas.memoria import RepositorioContasMemoria  # noqa: E402
from sinais.contas.modelos import NovoPlano  # noqa: E402
from sinais.negocio.cadastro import ServicoCadastro  # noqa: E402
from sinais.negocio.email import EnviadorMemoria  # noqa: E402
from sinais.negocio.lgpd import ServicoLgpd  # noqa: E402
from sinais.negocio.memoria import RepositorioNegocioMemoria  # noqa: E402
from sinais.negocio.pagamentos import ServicoPagamentos  # noqa: E402
from sinais.negocio.servicos import ServicosNegocio  # noqa: E402

from ..contas.dubles import TODOS, admin  # noqa: E402
from ..negocio.apoio import URL, token_do_email  # noqa: E402
from ..negocio.test_pagamentos import SEGREDO, MpFalso, assinar  # noqa: E402
from .apoio import App, csrf, entrar, entrar_admin, montar  # noqa: E402

SENHA = "senha-forte-123"


class Montado:
    def __init__(self, com_mp: bool = True) -> None:
        self.app: App = montar()
        repo_contas = self.app.amb.repo
        assert isinstance(repo_contas, RepositorioContasMemoria)
        self.repo = RepositorioNegocioMemoria(repo_contas)
        self.email = EnviadorMemoria()
        self.mp = MpFalso()
        servico = self.app.amb.servico
        cad = ServicoCadastro(self.repo, servico, self.email, self.app.amb.contador, URL)

        async def ok() -> dict[str, Any]:
            return {"latencia_ms": 1}

        self.app.servicos.negocio = ServicosNegocio(
            repo=self.repo,
            cadastro=cad,
            pagamentos=ServicoPagamentos(
                self.repo, servico, cad, self.mp if com_mp else None, URL, SEGREDO
            ),
            lgpd=ServicoLgpd(self.repo, repo_contas, self.app.amb.relogio),
            sondas_publicas={"banco": ok},
            sondas={"banco": ok},
            versao="teste",
        )
        self.plano = asyncio.run(
            repo_contas.criar_plano(NovoPlano("Mensal", 30, 4990, TODOS, True))
        )
        asyncio.run(repo_contas.criar_plano(NovoPlano("Demo", 30, 0, TODOS, True)))


def cadastrar_e_verificar(m: Montado, c: Any, email: str = "nova@exemplo.com") -> None:
    r = c.post(
        "/api/cadastro",
        json={"email": email, "nome": "Nova", "senha": SENHA, "aceite_termos": True},
    )
    assert r.status_code == 202, r.text
    token = token_do_email(m.email.enviadas[-1].texto, "/verificar-email")
    assert c.post("/api/cadastro/verificar", json={"token": token}).status_code == 204


def test_site_publico_planos_config_e_saude() -> None:
    m = Montado()
    c = m.app.cliente()
    planos = c.get("/api/publico/planos").json()
    assert [p["nome"] for p in planos] == ["Mensal"]
    assert c.get("/api/publico/config").json() == {
        "cadastro": True,
        "pagamentos": True,
        "pagamentos_teste": False,
    }
    r = c.get("/api/saude")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_sem_negocio_rotas_respondem_503_e_config_desligada() -> None:
    app = montar()
    c = app.cliente()
    assert c.get("/api/publico/config").json()["pagamentos"] is False
    r = c.post(
        "/api/cadastro",
        json={"email": "a@b.com", "nome": "A", "senha": SENHA, "aceite_termos": True},
    )
    assert r.status_code == 503


def test_cadastro_exige_aceite_e_email_valido() -> None:
    m = Montado()
    c = m.app.cliente()
    r = c.post(
        "/api/cadastro",
        json={"email": "a@b.com", "nome": "A", "senha": SENHA, "aceite_termos": False},
    )
    assert r.status_code == 422 and r.json()["erro"]["codigo"] == "consentimento_obrigatorio"


def test_fluxo_cadastro_checkout_webhook_e_acesso_liberado() -> None:
    m = Montado()
    c = m.app.cliente()
    cadastrar_e_verificar(m, c)
    assert entrar(c, "nova@exemplo.com", SENHA).status_code == 200
    assert c.get("/api/cadastro/situacao").json() == {"email_verificado": True}
    assert c.get("/api/ativos").status_code == 402  # ainda sem assinatura
    # Sem CSRF: recusado.
    assert c.post("/api/pagamentos/pix", json={"plano_id": m.plano.id}).status_code == 403
    r = c.post("/api/pagamentos/pix", json={"plano_id": m.plano.id}, headers=csrf(c))
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["status"] == "pendente" and p["qr_code"] and p["plano"] == "Mensal"
    m.mp.mudar("1000", "approved")
    sem_assinatura = c.post(
        "/api/pagamentos/webhook/mercadopago?data.id=1000&type=payment",
        json={"type": "payment", "data": {"id": "1000"}},
    )
    assert sem_assinatura.status_code == 401
    r = c.post(
        "/api/pagamentos/webhook/mercadopago?data.id=1000&type=payment",
        json={"type": "payment", "action": "payment.updated", "data": {"id": "1000"}},
        headers={"x-signature": assinar("1000", "req-1"), "x-request-id": "req-1"},
    )
    assert r.status_code == 200 and r.json() == {"resultado": "processado"}
    pago = c.get(f"/api/pagamentos/{p['id']}").json()
    assert pago["status"] == "aprovado" and pago["qr_code"] is None
    eu = c.get("/api/eu").json()
    assert eu["assinatura"]["status"] == "ativa" and eu["assinatura"]["plano"] == "Mensal"
    assert c.get("/api/ativos").status_code == 200
    assert len(c.get("/api/pagamentos").json()) == 1
    assert c.get("/api/eu/dados").json()["pagamentos"][0]["status"] == "aprovado"


def test_cliente_nao_le_pagamento_de_outro_nem_rotas_admin() -> None:
    m = Montado()
    a = m.app.cliente()
    cadastrar_e_verificar(m, a, "a@exemplo.com")
    entrar(a, "a@exemplo.com", SENHA)
    p = a.post("/api/pagamentos/pix", json={"plano_id": m.plano.id}, headers=csrf(a)).json()
    b = m.app.cliente()
    cadastrar_e_verificar(m, b, "b@exemplo.com")
    entrar(b, "b@exemplo.com", SENHA)
    assert b.get(f"/api/pagamentos/{p['id']}").status_code == 404
    assert b.get("/api/admin/negocio").status_code == 403
    assert b.get("/api/admin/saude").status_code == 403
    assert b.get("/api/admin/lgpd/usuarios/1/exportar").status_code == 403


def test_esqueci_e_redefinir_senha() -> None:
    m = Montado()
    c = m.app.cliente()
    cadastrar_e_verificar(m, c)
    r = c.post("/api/cadastro/senha/esqueci", json={"email": "nova@exemplo.com"})
    assert r.status_code == 202
    token = token_do_email(m.email.enviadas[-1].texto, "/redefinir-senha")
    r = c.post("/api/cadastro/senha/redefinir", json={"token": token, "senha": "senha-nova-4567"})
    assert r.status_code == 204
    assert entrar(c, "nova@exemplo.com", "senha-nova-4567").status_code == 200


def test_admin_metricas_saude_e_lgpd() -> None:
    m = Montado(com_mp=False)
    asyncio.run(admin(m.app.amb))
    c = m.app.cliente()
    cadastrar_e_verificar(m, c, "alvo@exemplo.com")
    adm = m.app.cliente()
    entrar_admin(m.app, adm)
    r = adm.get("/api/admin/negocio?dias=30")
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["novos_cadastros"] == 1
    assert any("Mercado Pago não configurado" in a for a in corpo["avisos"])
    s = adm.get("/api/admin/saude").json()
    assert s["status"] == "ok" and s["versao"] == "teste" and s["componentes"]["banco"]["ok"]
    u = asyncio.run(m.app.amb.repo.usuario_por_email("alvo@exemplo.com"))
    assert u is not None
    dados = adm.get(f"/api/admin/lgpd/usuarios/{u.id}/exportar").json()
    assert dados["usuario"]["email"] == "alvo@exemplo.com"
    rota = f"/api/admin/lgpd/usuarios/{u.id}/anonimizar"
    assert adm.post(rota, json={"confirmacao": "outro@x.com"}, headers=csrf(adm)).status_code == 422
    assert adm.post(rota, json={"confirmacao": "alvo@exemplo.com"}).status_code == 403
    r = adm.post(rota, json={"confirmacao": "alvo@exemplo.com"}, headers=csrf(adm))
    assert r.status_code == 204
    assert asyncio.run(m.app.amb.repo.usuario_por_email("alvo@exemplo.com")) is None
    acoes = [a["acao"] for a in adm.get("/api/admin/auditoria").json()]
    assert acoes[:2] == ["lgpd.anonimizar", "lgpd.exportar"]
