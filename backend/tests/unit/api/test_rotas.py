"""Rotas REST do contrato v1 com dublês em memória (FastAPI só no CI)."""

import asyncio
import json

import pytest

pytest.importorskip("fastapi")

from sinais.processos.motor_analise import montar_analise  # noqa: E402

from ..contas.dubles import SO_BTC, TODOS, D, admin, cliente  # noqa: E402
from ..contas.dubles import T0 as T0_CONTAS  # noqa: E402
from ..contrato_candles import velas  # noqa: E402
from ..processos.test_motor_analise import linha  # noqa: E402
from .apoio import App, csrf, entrar, entrar_admin, montar  # noqa: E402

SENHA = "senha-forte-123"


def preparar(recursos: object = None, fim: int = T0_CONTAS + 30 * D) -> App:
    app = montar()
    kwargs = {} if recursos is None else {"recursos": recursos}
    asyncio.run(cliente(app.amb, fim=fim, **kwargs))  # type: ignore[arg-type]
    asyncio.run(admin(app.amb))
    return app


def erro_de(r: object) -> dict[str, str]:
    corpo = r.json()  # type: ignore[attr-defined]
    assert set(corpo) == {"erro"} and set(corpo["erro"]) == {"codigo", "mensagem"}
    return corpo["erro"]  # type: ignore[no-any-return]


def test_login_define_cookies_seguros_e_devolve_usuario() -> None:
    app = preparar()
    c = app.cliente()
    r = entrar(c, "ana@exemplo.com", SENHA)
    assert r.status_code == 200
    assert r.json()["usuario"] == {
        "id": r.json()["usuario"]["id"],
        "email": "ana@exemplo.com",
        "nome": "Ana",
        "papel": "cliente",
        "modo": "essencial",
        "layout": {},
        "assinatura": {
            "plano": "Plano BTCUSDT,ETHUSDT",
            "status": "ativa",
            "vence_em": T0_CONTAS + 30 * D,
        },
    }
    cookies = r.headers.get_list("set-cookie")
    sessao = next(x for x in cookies if x.startswith("sinais_sessao="))
    token_csrf = next(x for x in cookies if x.startswith("sinais_csrf="))
    for k in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"):
        assert k.lower() in sessao.lower()
    assert "httponly" not in token_csrf.lower() and "secure" in token_csrf.lower()
    assert c.get("/api/eu").json()["email"] == "ana@exemplo.com"


def test_erros_de_login_no_formato_do_contrato() -> None:
    app = preparar()
    c = app.cliente()
    r = entrar(c, "ana@exemplo.com", "errada-errada")
    assert r.status_code == 401 and erro_de(r)["codigo"] == "credenciais_invalidas"
    r = entrar(c, "admin@exemplo.com", "senha-admin-123")
    assert r.status_code == 401 and erro_de(r)["codigo"] == "totp_necessario"
    r = c.post("/api/auth/login", json={"email": "x"})
    assert r.status_code == 422 and erro_de(r)["codigo"] == "validacao"


def test_rotas_sem_sessao_401_e_publico_aberto() -> None:
    c = preparar().cliente()
    for rota in ("/api/eu", "/api/ativos", "/api/candles?simbolo=BTCUSDT", "/api/admin/usuarios"):
        r = c.get(rota)
        assert r.status_code == 401 and erro_de(r)["codigo"] == "sessao_invalida", rota
    assert c.get("/api/publico/estatisticas").json() == []
    r = c.get("/api/nao-existe")
    assert r.status_code == 404 and erro_de(r)["codigo"] == "nao_encontrado"


def test_cabecalhos_de_seguranca() -> None:
    r = preparar().cliente().get("/api/publico/estatisticas")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert "default-src 'none'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"
    assert "max-age" in r.headers["strict-transport-security"]


def test_mutacao_exige_csrf() -> None:
    c = preparar().cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    r = c.patch("/api/eu/preferencias", json={"layout": {"a": 1}})
    assert r.status_code == 403 and erro_de(r)["codigo"] == "csrf_invalido"
    r = c.patch("/api/eu/preferencias", json={"layout": {"a": 1}}, headers={"X-CSRF-Token": "x"})
    assert r.status_code == 403
    r = c.patch(
        "/api/eu/preferencias", json={"layout": {"a": 1}, "modo": "avancado"}, headers=csrf(c)
    )
    assert r.status_code == 200 and r.json()["modo"] == "avancado"


def test_trocar_senha_e_logout() -> None:
    app = preparar()
    c = app.cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    r = c.post("/api/eu/senha", json={"senha_atual": SENHA, "senha_nova": "curta"}, headers=csrf(c))
    assert r.status_code == 422
    r = c.post(
        "/api/eu/senha",
        json={"senha_atual": SENHA, "senha_nova": "nova-senha-456"},
        headers=csrf(c),
    )
    assert r.status_code == 204
    r = c.post("/api/auth/logout", headers=csrf(c))
    assert r.status_code == 204
    assert c.get("/api/eu").status_code == 401
    assert c.post("/api/auth/logout").status_code == 204  # sem sessão: idempotente
    assert entrar(c, "ana@exemplo.com", "nova-senha-456").status_code == 200


def test_assinatura_vencida_402_nos_dados_mas_ve_a_conta() -> None:
    app = preparar(fim=T0_CONTAS + 3_600_000)
    c = app.cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    assert c.get("/api/ativos").status_code == 200
    app.amb.relogio.avancar(3_600_000)
    for rota in ("/api/ativos", "/api/sinais?simbolo=BTCUSDT", "/api/analise?simbolo=BTCUSDT"):
        r = c.get(rota)
        assert r.status_code == 402 and erro_de(r)["codigo"] == "assinatura_vencida", rota
    assert c.get("/api/eu").json()["assinatura"]["status"] == "vencida"


def test_mercado_ativos_candles_analise_sinais() -> None:
    app = preparar(recursos=SO_BTC)
    c = app.cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    ativos = c.get("/api/ativos").json()
    assert [a["simbolo"] for a in ativos] == ["BTCUSDT"]
    assert (ativos[0]["precisao_preco"], ativos[0]["tick"]) == (2, "0.01")
    asyncio.run(app.candles.inserir(velas(12)))
    ultimo = velas(12)[-1].abertura + 60_000
    r = c.get(f"/api/candles?simbolo=BTCUSDT&tg=1m&ate={ultimo}&limite=3")
    assert r.status_code == 200
    corpo = r.json()
    assert [x["t"] for x in corpo] == [v.abertura for v in velas(12)[-3:]]
    assert set(corpo[0]) == {"t", "o", "h", "l", "c", "v", "n", "parcial"}
    assert isinstance(corpo[0]["o"], str) and (corpo[0]["n"], corpo[0]["parcial"]) == (1, False)
    r = c.get(f"/api/candles?simbolo=BTCUSDT&tg=5m&ate={ultimo}")
    assert r.status_code == 200 and all(x["n"] <= 5 for x in r.json())
    # relógio em T0, velas de T0 em diante: ainda nada fechado nas últimas 24 h
    assert erro_de(c.get("/api/ticker24h?simbolo=BTCUSDT"))["codigo"] == "ticker_indisponivel"
    app.amb.relogio.avancar(13 * 60_000)
    tk = c.get("/api/ticker24h?simbolo=BTCUSDT").json()
    assert (tk["simbolo"], tk["abertura"], tk["variacao_pct"]) == ("BTCUSDT", "59194.01", "0.00")
    assert tk["volume"] == str(12 * velas(1)[0].volume)
    assert erro_de(c.get("/api/ticker24h?simbolo=ETHUSDT"))["codigo"] == "ativo_nao_incluido"
    assert c.get("/api/candles?simbolo=BTCUSDT&tg=2m").status_code == 422
    assert c.get("/api/candles?simbolo=BTCUSDT&limite=1501").status_code == 422
    assert erro_de(c.get("/api/candles?simbolo=XRPUSDT"))["codigo"] == "ativo_desconhecido"
    r = c.get("/api/candles?simbolo=ETHUSDT")
    assert r.status_code == 403 and erro_de(r)["codigo"] == "ativo_nao_incluido"
    r = c.get("/api/analise?simbolo=BTCUSDT")
    assert r.status_code == 404 and erro_de(r)["codigo"] == "analise_indisponivel"
    analise = montar_analise("BTCUSDT", linha(), "50000.10")
    asyncio.run(app.analises.salvar("BTCUSDT", analise.model_dump_json()))
    corpo_analise = c.get("/api/analise?simbolo=BTCUSDT").json()
    esperado = json.loads(analise.model_dump_json())
    esperado["sinal_validado"] = {"aprovada": False, "estrategias": []}
    assert corpo_analise == esperado
    assert corpo_analise["leitura"]["condicao"]["estado"] in {
        "condicao_de_alta",
        "condicao_de_baixa",
        "esperar",
        "sem_condicao",
    }


def test_analise_traz_o_estado_real_de_aprovacao_das_estrategias() -> None:
    app = preparar(recursos=SO_BTC)
    c = app.cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    analise = montar_analise("BTCUSDT", linha(), "50000.10")
    asyncio.run(app.analises.salvar("BTCUSDT", analise.model_dump_json()))
    sem = c.get("/api/analise?simbolo=BTCUSDT").json()["sinal_validado"]
    assert sem == {"aprovada": False, "estrategias": []}
    app.campeoes[("BTCUSDT", "5m")] = "v7"
    com = c.get("/api/analise?simbolo=BTCUSDT").json()["sinal_validado"]
    assert com == {"aprovada": True, "estrategias": ["v7"]}
    del app.campeoes[("BTCUSDT", "5m")]
    assert c.get("/api/analise?simbolo=BTCUSDT").json()["sinal_validado"]["aprovada"] is False


def test_mercado_sinais_aguardar_segue_sem_modelo() -> None:
    app = preparar(recursos=SO_BTC)
    c = app.cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    sinais = c.get("/api/sinais?simbolo=BTCUSDT").json()
    assert [s["expiracao"] for s in sinais] == ["1m", "5m"]  # o plano SO_BTC só tem 1m e 5m
    assert all(
        s["direcao"] == "AGUARDAR"
        and s["probabilidade"] is None
        and s["motivo"] == "Nenhum modelo validado para esta expiração"
        for s in sinais
    )
    assert c.get("/api/sinais/historico?simbolo=BTCUSDT").json() == []
    assert c.get("/api/sinais/historico?simbolo=BTCUSDT&inicio=10&fim=5").status_code == 422


def test_admin_fluxo_completo_e_cliente_sem_acesso() -> None:
    app = preparar()
    ana = app.cliente()
    entrar(ana, "ana@exemplo.com", SENHA)
    r = ana.get("/api/admin/usuarios")
    assert r.status_code == 403 and erro_de(r)["codigo"] == "sem_permissao"
    adm = app.cliente()
    entrar_admin(app, adm)
    h = csrf(adm)
    plano = {
        "nome": "Mensal BTC",
        "duracao_dias": 30,
        "preco_centavos": 9900,
        "recursos": {
            "ativos": ["BTCUSDT"],
            "expiracoes": ["1m", "5m"],
            "modo_avancado": False,
            "cursos": False,
        },
        "ativo": True,
    }
    assert adm.post("/api/admin/planos", json=plano).status_code == 403  # sem CSRF
    p = adm.post("/api/admin/planos", json=plano, headers=h)
    assert p.status_code == 201
    pid = p.json()["id"]
    assert (
        adm.patch(f"/api/admin/planos/{pid}", json={"preco_centavos": 12900}, headers=h).json()[
            "preco_centavos"
        ]
        == 12900
    )
    assert [x["nome"] for x in adm.get("/api/admin/planos").json()][-1] == "Mensal BTC"
    novo = {
        "email": "bia@exemplo.com",
        "nome": "Bia",
        "senha_temporaria": "temporaria-123",
        "plano": pid,
        "vence_em": None,
    }
    u = adm.post("/api/admin/usuarios", json=novo, headers=h)
    assert u.status_code == 201 and u.json()["status"] == "ativo"
    assert adm.post("/api/admin/usuarios", json=novo, headers=h).status_code == 409
    uid = u.json()["id"]
    a = adm.post(
        "/api/admin/assinaturas",
        json={"usuario_id": uid, "plano_id": pid, "inicio": T0_CONTAS, "fim": T0_CONTAS + 90 * D},
        headers=h,
    )
    assert a.status_code == 201 and a.json()["fim"] == T0_CONTAS + 90 * D
    lista = adm.get("/api/admin/usuarios?busca=bia").json()
    assert [x["email"] for x in lista] == ["bia@exemplo.com"]
    assert lista[0]["assinatura"]["vence_em"] == T0_CONTAS + 90 * D
    ana_id = ana.get("/api/eu").json()["id"]
    r = adm.patch(f"/api/admin/usuarios/{ana_id}", json={"status": "bloqueado"}, headers=h)
    assert r.status_code == 200 and r.json()["status"] == "bloqueado"
    assert ana.get("/api/eu").status_code == 401  # sessão derrubada na hora
    assert adm.get("/api/admin/usuarios?status=bloqueado").json()[0]["id"] == ana_id
    acessos = adm.get(f"/api/admin/acessos?usuario_id={ana_id}").json()
    assert acessos[0]["evento"] == "login" and set(acessos[0]) == {
        "id",
        "usuario_id",
        "email",
        "ts",
        "evento",
        "ip",
        "user_agent",
        "t",
    }
    acoes = [x["acao"] for x in adm.get("/api/admin/auditoria").json()]
    assert acoes[:4] == ["usuario.editar", "assinatura.criar", "usuario.criar", "plano.editar"]
    payout = [{"simbolo": "BTCUSDT", "expiracao": "1m", "payout": 0.88}]
    assert adm.put("/api/admin/corretoras/exnova/payout", json=payout, headers=h).json() == payout
    assert adm.get("/api/admin/corretoras/exnova/payout").json() == payout
    ruim = [{"simbolo": "BTCUSDT", "expiracao": "1m", "payout": 1.5}]
    assert adm.put("/api/admin/corretoras/exnova/payout", json=ruim, headers=h).status_code == 422
    assert adm.get("/api/admin/qualidade").json() == []
    assert adm.patch("/api/admin/usuarios/9999", json={"nome": "x"}, headers=h).status_code == 404


def test_eu_devolve_o_layout_salvo() -> None:
    c = preparar().cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    layout = {"BTCUSDT": {"desenhos": [{"tipo": "linha", "preco": 50000}]}}
    assert (
        c.patch("/api/eu/preferencias", json={"layout": layout}, headers=csrf(c)).json()["layout"]
        == layout
    )
    assert c.get("/api/eu").json()["layout"] == layout


def test_assinatura_vencida_nunca_da_402_na_conta_nem_no_logout() -> None:
    app = preparar(fim=T0_CONTAS + 3_600_000)
    c = app.cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    app.amb.relogio.avancar(3_600_000)
    eu = c.get("/api/eu")
    assert eu.status_code == 200 and eu.json()["assinatura"]["plano"] == "Plano BTCUSDT,ETHUSDT"
    r = c.post(
        "/api/eu/senha",
        json={"senha_atual": SENHA, "senha_nova": "nova-senha-456"},
        headers=csrf(c),
    )
    assert r.status_code == 204
    assert c.post("/api/auth/logout", headers=csrf(c)).status_code == 204
    assert c.get("/api/eu").status_code == 401


def test_patch_de_plano_com_id_no_corpo_e_logs_com_email() -> None:
    app = preparar()
    adm = app.cliente()
    entrar_admin(app, adm)
    h = csrf(adm)
    p = adm.get("/api/admin/planos").json()[0]
    p["preco_centavos"] = 4321
    r = adm.patch("/api/admin/planos", json=p, headers=h)
    assert r.status_code == 200 and r.json() == p
    sem_id = {k: v for k, v in p.items() if k != "id"}
    assert adm.patch("/api/admin/planos", json=sem_id, headers=h).status_code == 422
    outro = {**p, "id": p["id"] + 99}
    assert adm.patch(f"/api/admin/planos/{p['id']}", json=outro, headers=h).status_code == 422
    aud = adm.get("/api/admin/auditoria").json()[0]
    assert aud["admin_email"] == "admin@exemplo.com" and aud["ts"] == aud["t"]
    acesso = adm.get("/api/admin/acessos").json()[0]
    assert acesso["email"] == "admin@exemplo.com" and acesso["ts"] == acesso["t"]
    assert adm.get("/api/admin/qualidade").json() == []


def test_admin_encerra_assinatura_e_o_cliente_perde_o_acesso_na_hora() -> None:
    app = preparar()
    ana, adm = app.cliente(), app.cliente()
    entrar(ana, "ana@exemplo.com", SENHA)
    entrar_admin(app, adm)
    assert ana.get("/api/ativos").status_code == 200
    uid = ana.get("/api/eu").json()["id"]
    a = asyncio.run(app.amb.repo.assinatura_atual(uid, T0_CONTAS))
    assert a is not None
    # o painel acha o id da assinatura vigente na lista de usuários (botão "Encerrar")
    linha_ana = next(u for u in adm.get("/api/admin/usuarios").json() if u["id"] == uid)
    assert linha_ana["assinatura_id"] == a.id
    assert adm.post(f"/api/admin/assinaturas/{a.id}/encerrar").status_code == 403  # sem CSRF
    r = adm.post(f"/api/admin/assinaturas/{a.id}/encerrar", headers=csrf(adm))
    assert r.status_code == 200 and r.json()["fim"] == T0_CONTAS
    assert ana.get("/api/ativos").status_code == 402
    assert adm.post("/api/admin/assinaturas/9999/encerrar", headers=csrf(adm)).status_code == 404
    assert adm.get("/api/admin/auditoria").json()[0]["acao"] == "assinatura.encerrar"


def test_erro_500_no_formato_e_com_cabecalhos_de_seguranca() -> None:
    from fastapi.testclient import TestClient

    from sinais.api.app import criar_app

    app = preparar()

    class Quebrada:
        async def candles(self, *args: object) -> list[object]:
            raise RuntimeError("banco fora")

        async def qualidade_recentes(self, limite: int) -> list[object]:
            raise RuntimeError("banco fora")

    app.servicos.mercado = Quebrada()  # type: ignore[assignment]
    c = TestClient(
        criar_app(app.servicos), base_url="https://testserver", raise_server_exceptions=False
    )
    entrar(c, "ana@exemplo.com", SENHA)
    r = c.get("/api/candles?simbolo=BTCUSDT")
    assert r.status_code == 500 and erro_de(r)["codigo"] == "erro_interno"
    assert "banco fora" not in r.text
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'none'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"


def test_json_aninhado_demais_da_422() -> None:
    c = preparar().cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    corpo = '{"layout": ' + '{"a": ' * 20000 + "1" + "}" * 20000 + "}"
    r = c.patch(
        "/api/eu/preferencias",
        content=corpo,
        headers={**csrf(c), "content-type": "application/json"},
    )
    assert r.status_code == 422 and erro_de(r)["codigo"] in ("validacao", "layout_invalido")


def test_login_emite_cookie_de_dispositivo_que_escapa_do_teto_global() -> None:
    from sinais.contas.limites import PoliticaLogin
    from sinais.contas.servico import ErroConta, ParametrosContas

    from ..contas.dubles import S, codigo_totp

    app = montar(ParametrosContas(politica=PoliticaLogin(falhas_globais_email=3)))
    asyncio.run(admin(app.amb))
    c = app.cliente()
    r = entrar_admin(app, c)
    disp = next(x for x in r.headers.get_list("set-cookie") if x.startswith("sinais_dispositivo="))
    for k in ("HttpOnly", "Secure", "SameSite=strict", "Path=/api/auth"):
        assert k.lower() in disp.lower(), disp

    async def atacar() -> None:
        for i in range(3):
            try:
                await app.amb.servico.login("admin@exemplo.com", "x" * 10, None, f"6.6.6.{i}", "u")
            except ErroConta:
                pass

    asyncio.run(atacar())
    app.amb.relogio.avancar(31 * S)
    codigo = codigo_totp(app.amb.relogio.agora_ms())
    outro = app.cliente()  # navegador sem o cookie: barrado pelo teto global
    r = entrar(outro, "admin@exemplo.com", "senha-admin-123", codigo)
    assert r.status_code == 423 and erro_de(r)["codigo"] == "conta_bloqueada"
    c.post("/api/auth/logout", headers=csrf(c))  # sair não apaga o dispositivo confiável
    r = entrar(c, "admin@exemplo.com", "senha-admin-123", codigo)
    assert r.status_code == 200, r.text


def test_historico_sem_simbolo_devolve_todos_os_ativos_do_plano() -> None:
    app = preparar(recursos=SO_BTC)
    c = app.cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    assert c.get("/api/sinais/historico").status_code == 200
    assert c.get("/api/sinais/historico").json() == []
    assert c.get("/api/sinais/historico?inicio=1&fim=2").json() == []
    r = c.get("/api/sinais/historico?inicio=10&fim=5")
    assert r.status_code == 422 and erro_de(r)["codigo"] == "periodo_invalido"
    # um ativo fora do plano continua 403 quando pedido explicitamente
    r = c.get("/api/sinais/historico?simbolo=ETHUSDT")
    assert r.status_code == 403 and erro_de(r)["codigo"] == "ativo_nao_incluido"


def test_situacoes_rest_exige_plano_com_modo_avancado() -> None:
    from sinais.situacoes.ao_vivo import situacoes_agora
    from sinais.situacoes.eventos import evento, quadro_eventos

    agora = 1_795_575_600_000
    corpo = situacoes_agora("BTCUSDT", agora, quadro_eventos([evento(agora, "S1", "S1", "topo")]))
    app = preparar(recursos=SO_BTC)
    asyncio.run(app.situacoes.salvar("BTCUSDT", corpo.model_dump_json()))
    c = app.cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    r = c.get("/api/situacoes?simbolo=BTCUSDT")
    assert r.status_code == 403 and erro_de(r)["codigo"] == "recurso_nao_incluido"

    completo = preparar(recursos=TODOS)
    asyncio.run(completo.situacoes.salvar("BTCUSDT", corpo.model_dump_json()))
    c2 = completo.cliente()
    entrar(c2, "ana@exemplo.com", SENHA)
    r = c2.get("/api/situacoes?simbolo=BTCUSDT")
    assert r.status_code == 200 and r.json() == json.loads(corpo.model_dump_json())
    assert (
        r.json()["itens"][0]["historico"] is None
        or "não validado" in (r.json()["itens"][0]["historico"]["rotulo"])
    )
    vazio = c2.get("/api/situacoes?simbolo=ETHUSDT").json()
    assert vazio["itens"] == [] and vazio["aviso"] == "Descritivo — não é sinal"


def test_camadas_por_tempo_grafico_contrato_e_erros() -> None:
    app = preparar(recursos=SO_BTC)
    c = app.cliente()
    assert c.get("/api/camadas?simbolo=BTCUSDT&tg=1h").status_code == 401
    entrar(c, "ana@exemplo.com", SENHA)
    asyncio.run(app.candles.inserir(velas(720)))
    app.amb.relogio.avancar(13 * 3_600_000)
    for tg in ("1m", "1h", "1d"):
        r = c.get(f"/api/camadas?simbolo=BTCUSDT&tg={tg}")
        assert r.status_code == 200, (tg, r.text)
        assert set(r.json()) == {"consolidacoes", "pivos", "eventos", "zonas", "regimes"}
    assert c.get("/api/camadas?simbolo=BTCUSDT&tg=2m").status_code == 422
    assert erro_de(c.get("/api/camadas?simbolo=XRPUSDT&tg=1h"))["codigo"] == "ativo_desconhecido"
    assert erro_de(c.get("/api/camadas?simbolo=ETHUSDT&tg=1h"))["codigo"] == "ativo_nao_incluido"
