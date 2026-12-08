"""Autocadastro, verificação de e-mail e redefinição de senha."""

import asyncio

import pytest

from sinais.contas.modelos import Papel, StatusUsuario
from sinais.contas.servico import ErroConta

from ..contas.dubles import T0, D, M, admin
from .apoio import Negocio, montar, token_do_email

SENHA = "senha-forte-123"


def cadastrar(
    n: Negocio,
    email: str = "nova@exemplo.com",
    aceite: bool = True,
    ip: str = "1.2.3.4",
    senha: str = SENHA,
) -> None:
    asyncio.run(n.cadastro.cadastrar(email, "Nova Cliente", senha, aceite, ip, "ua"))


def test_cadastro_cria_cliente_nao_verificado_com_consentimento_e_envia_link() -> None:
    n = montar()
    cadastrar(n, "  Nova@Exemplo.com ")
    u = asyncio.run(n.amb.repo.usuario_por_email("nova@exemplo.com"))
    assert u is not None and u.papel is Papel.CLIENTE and u.status is StatusUsuario.ATIVO
    assert u.senha_hash == "h:" + SENHA
    cad = asyncio.run(n.repo.cadastro(u.id))
    assert cad is not None and cad.email_verificado_em is None
    assert cad.consentimento_em == T0 and cad.consentimento_ip == "1.2.3.4"
    assert cad.termos_versao and cad.privacidade_versao
    assert asyncio.run(n.cadastro.verificado(u.id)) is False
    [msg] = n.email.enviadas
    assert msg.para == "nova@exemplo.com"
    token = token_do_email(msg.texto, "/verificar-email")
    asyncio.run(n.cadastro.verificar(token))
    assert asyncio.run(n.cadastro.verificado(u.id)) is True
    # O token só serve uma vez.
    with pytest.raises(ErroConta) as e:
        asyncio.run(n.cadastro.verificar(token))
    assert e.value.codigo == "token_invalido"


def test_sem_aceite_dos_termos_recusa() -> None:
    n = montar()
    with pytest.raises(ErroConta) as e:
        cadastrar(n, aceite=False)
    assert e.value.codigo == "consentimento_obrigatorio"


@pytest.mark.parametrize(
    ("email", "senha", "codigo"),
    [("sem-arroba", SENHA, "email_invalido"), ("a@b.com", "curta", "senha_fraca")],
)
def test_validacoes(email: str, senha: str, codigo: str) -> None:
    n = montar()
    with pytest.raises(ErroConta) as e:
        cadastrar(n, email=email, senha=senha)
    assert e.value.codigo == codigo


def test_email_existente_nao_revela_conta_e_avisa_o_dono() -> None:
    n = montar()
    cadastrar(n)
    cadastrar(n, ip="5.6.7.8")  # mesma resposta (sem erro)
    assert len(n.email.enviadas) == 2
    assert "já existe uma conta" in n.email.enviadas[1].texto.lower()
    assert "#token=" not in n.email.enviadas[1].texto


def test_admin_conta_como_verificado_e_token_expirado_falha() -> None:
    n = montar()
    a = asyncio.run(admin(n.amb))
    assert asyncio.run(n.cadastro.verificado(a.id)) is True
    cadastrar(n)
    token = token_do_email(n.email.enviadas[0].texto, "/verificar-email")
    n.amb.relogio.avancar(3 * D)
    with pytest.raises(ErroConta):
        asyncio.run(n.cadastro.verificar(token))


def test_limite_por_ip() -> None:
    n = montar()
    for i in range(5):
        cadastrar(n, email=f"c{i}@exemplo.com")
    with pytest.raises(ErroConta) as e:
        cadastrar(n, email="c9@exemplo.com")
    assert e.value.status == 429


def test_sem_email_configurado_cadastro_desligado() -> None:
    n = montar(com_email=False)
    assert n.cadastro.habilitado is False
    with pytest.raises(ErroConta) as e:
        cadastrar(n)
    assert e.value.status == 503


def test_esqueci_e_redefinir_senha_revoga_sessoes_e_verifica_email() -> None:
    n = montar()
    cadastrar(n)
    u = asyncio.run(n.amb.repo.usuario_por_email("nova@exemplo.com"))
    assert u is not None
    asyncio.run(n.amb.servico.login("nova@exemplo.com", SENHA, None, "1.1.1.1", "ua"))
    asyncio.run(n.cadastro.esqueci("nova@exemplo.com", "1.1.1.1"))
    token = token_do_email(n.email.enviadas[-1].texto, "/redefinir-senha")
    with pytest.raises(ErroConta) as e:
        asyncio.run(n.cadastro.redefinir(token, "curta", "1.1.1.1", "ua"))
    assert e.value.codigo == "senha_fraca"
    asyncio.run(n.cadastro.redefinir(token, "senha-nova-456", "1.1.1.1", "ua"))
    u2 = asyncio.run(n.amb.repo.usuario_por_id(u.id))
    assert u2 is not None and u2.senha_hash == "h:senha-nova-456"
    assert asyncio.run(n.amb.repo.sessoes_ativas(u.id, T0)) == []
    assert asyncio.run(n.cadastro.verificado(u.id)) is True
    with pytest.raises(ErroConta):
        asyncio.run(n.cadastro.redefinir(token, "senha-nova-789", "1.1.1.1", "ua"))


def test_esqueci_email_desconhecido_ou_admin_nao_envia_nada() -> None:
    n = montar()
    asyncio.run(admin(n.amb))
    asyncio.run(n.cadastro.esqueci("ninguem@exemplo.com", "1.1.1.1"))
    asyncio.run(n.cadastro.esqueci("admin@exemplo.com", "1.1.1.1"))
    assert n.email.enviadas == []


def test_token_de_redefinicao_vale_uma_hora() -> None:
    n = montar()
    cadastrar(n)
    asyncio.run(n.cadastro.esqueci("nova@exemplo.com", "1.1.1.1"))
    token = token_do_email(n.email.enviadas[-1].texto, "/redefinir-senha")
    n.amb.relogio.avancar(61 * M)
    with pytest.raises(ErroConta):
        asyncio.run(n.cadastro.redefinir(token, "senha-nova-456", "1.1.1.1", "ua"))


def test_reenviar_verificacao() -> None:
    n = montar()
    cadastrar(n)
    u = asyncio.run(n.amb.repo.usuario_por_email("nova@exemplo.com"))
    assert u is not None
    asyncio.run(n.cadastro.reenviar_verificacao(u.id))
    assert len(n.email.enviadas) == 2
    token = token_do_email(n.email.enviadas[-1].texto, "/verificar-email")
    asyncio.run(n.cadastro.verificar(token))
    asyncio.run(n.cadastro.reenviar_verificacao(u.id))  # já verificado: nada a enviar
    assert len(n.email.enviadas) == 2
