"""Exportação e anonimização de dados pessoais (LGPD), auditadas."""

import asyncio
import json

import pytest

from sinais.contas.contexto import Contexto
from sinais.contas.modelos import StatusUsuario
from sinais.contas.servico import ErroConta
from sinais.negocio.lgpd import ServicoLgpd

from ..contas.dubles import T0, admin, codigo_totp
from .test_pagamentos import Cenario, ctx, preparar, webhook


def montar() -> tuple[Cenario, Contexto, Contexto, ServicoLgpd]:
    c = preparar()
    cx = ctx(c)
    asyncio.run(c.pag.checkout(cx, c.plano.id))
    c.mp.mudar("1000", "approved")
    webhook(c, "1000")
    asyncio.run(admin(c.n.amb))
    r = asyncio.run(
        c.n.amb.servico.login(
            "admin@exemplo.com", "senha-admin-123", codigo_totp(T0), "9.9.9.9", "ua"
        )
    )
    adm = asyncio.run(c.n.amb.servico.autenticar(r.token))
    lgpd = ServicoLgpd(c.n.repo, c.n.amb.repo, c.n.amb.relogio)
    return c, cx, adm, lgpd


def test_exportacao_traz_tudo_sem_segredos_e_e_auditada() -> None:
    c, cx, adm, lgpd = montar()
    dados = asyncio.run(lgpd.exportar(adm, cx.usuario.id))
    texto = json.dumps(dados, ensure_ascii=False)
    assert dados["usuario"]["email"] == "cli@exemplo.com"
    assert "senha_hash" not in texto and "h:senha" not in texto and "totp" not in texto
    assert dados["cadastro"]["consentimento_ip"] == "1.1.1.1"
    assert len(dados["assinaturas"]) == 1 and len(dados["pagamentos"]) == 1
    assert "qr_code_base64" not in texto
    assert any(a["evento"] == "login" for a in dados["acessos"])
    [reg] = asyncio.run(c.n.amb.repo.listar_auditoria(10))
    assert (reg.acao, reg.alvo) == ("lgpd.exportar", f"usuario:{cx.usuario.id}")


def test_anonimizacao_apaga_dados_pessoais_mantem_pagamentos_e_revoga_sessoes() -> None:
    c, cx, adm, lgpd = montar()
    asyncio.run(lgpd.anonimizar(adm, cx.usuario.id))
    u = asyncio.run(c.n.amb.repo.usuario_por_id(cx.usuario.id))
    assert u is not None
    assert u.email == f"anonimizado-{u.id}@anonimizado.invalid"
    assert u.nome == "Conta anonimizada" and u.status is StatusUsuario.DESATIVADO
    assert u.senha_hash.startswith("!")
    assert asyncio.run(c.n.amb.repo.sessoes_ativas(u.id, T0)) == []
    acessos = asyncio.run(c.n.amb.repo.listar_acessos(u.id, 100))
    assert acessos and all(a.ip == "0.0.0.0" and a.user_agent == "" for a in acessos)  # noqa: S104
    [p] = asyncio.run(c.n.repo.pagamentos_do_usuario(u.id))
    assert p.valor_centavos == 4990 and p.qr_code is None
    reg = asyncio.run(c.n.amb.repo.listar_auditoria(10))[0]
    assert reg.acao == "lgpd.anonimizar"
    assert "cli@exemplo.com" not in json.dumps([reg.antes, reg.depois])
    # O e-mail fica livre para um novo cadastro.
    asyncio.run(
        c.n.cadastro.cadastrar("cli@exemplo.com", "Nova", "senha-forte-123", True, "3.3.3.3", "ua")
    )
    assert asyncio.run(c.n.amb.repo.usuario_por_email("cli@exemplo.com")) is not None


def test_nao_anonimiza_admin_nem_inexistente() -> None:
    c, cx, adm, lgpd = montar()
    with pytest.raises(ErroConta) as e:
        asyncio.run(lgpd.anonimizar(adm, adm.usuario.id))
    assert e.value.codigo == "acao_invalida"
    with pytest.raises(ErroConta) as e:
        asyncio.run(lgpd.exportar(adm, 999))
    assert e.value.status == 404


def test_titular_exporta_os_proprios_dados() -> None:
    c, cx, adm, lgpd = montar()
    dados = asyncio.run(lgpd.exportar_proprios(cx))
    assert dados["usuario"]["id"] == cx.usuario.id
    assert asyncio.run(c.n.amb.repo.listar_auditoria(10)) == []


def test_diario_entra_na_exportacao_e_sai_na_anonimizacao() -> None:
    from sinais.diario.repositorio import RepositorioDiarioMemoria
    from sinais.negocio.lgpd import lgpd_do_diario

    from ...contrato.repositorio_diario import nova

    c, cx, adm, _ = montar()
    diario = RepositorioDiarioMemoria()
    asyncio.run(diario.inserir(nova(cx.usuario.id)))
    asyncio.run(diario.inserir(nova(999, 1)))  # de outra pessoa: não entra
    fontes, apagadores = lgpd_do_diario(diario)
    lgpd = ServicoLgpd(c.n.repo, c.n.amb.repo, c.n.amb.relogio, fontes, apagadores)
    dados = asyncio.run(lgpd.exportar(adm, cx.usuario.id))
    [op] = dados["diario_operacoes"]
    assert op["nota"] == "minha nota" and op["usuario_id"] == cx.usuario.id
    assert "diario_preferencias" in dados and dados["diario_prints"] == []
    json.dumps(dados, default=str)
    asyncio.run(lgpd.anonimizar(adm, cx.usuario.id))
    assert asyncio.run(diario.listar(cx.usuario.id)) == []
    assert len(asyncio.run(diario.listar(999))) == 1
