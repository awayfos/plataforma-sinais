"""Checkout Pix, webhook idempotente, ativação/renovação e estorno."""

import asyncio
import hashlib
import hmac
from dataclasses import dataclass, field, replace

import pytest

from sinais.contas.contexto import Contexto
from sinais.contas.modelos import NovoPlano, Plano
from sinais.contas.servico import ErroConta
from sinais.negocio.mercadopago import ErroProvedor, PagamentoMp, PixCriado
from sinais.negocio.modelos import StatusPagamento
from sinais.negocio.pagamentos import ServicoPagamentos

from ..contas.dubles import T0, TODOS, D, M, S, admin, codigo_totp
from .apoio import URL, Negocio, montar

SEGREDO = "segredo-webhook"


@dataclass
class MpFalso:
    pagamentos: dict[str, PagamentoMp] = field(default_factory=dict)
    criados: list[dict[str, object]] = field(default_factory=list)
    consultas: int = 0
    falhar: bool = False

    async def criar_pix(
        self,
        referencia: str,
        valor_centavos: int,
        descricao: str,
        email: str,
        nome: str,
        expira_em: int,
        notification_url: str | None,
    ) -> PixCriado:
        if self.falhar:
            raise ErroProvedor("fora do ar")
        pid = str(1000 + len(self.criados))
        self.criados.append(
            {
                "referencia": referencia,
                "valor": valor_centavos,
                "url": notification_url,
                "expira": expira_em,
            }
        )
        self.pagamentos[pid] = PagamentoMp(pid, "pending", "", referencia, valor_centavos)
        return PixCriado(pid, "pending", "000201-copia-e-cola", "iVBORw0K", "https://mp/ticket")

    async def consultar(self, provedor_id: str) -> PagamentoMp:
        self.consultas += 1
        if self.falhar:
            raise ErroProvedor("fora do ar")
        return self.pagamentos[provedor_id]

    def mudar(self, pid: str, status: str) -> None:
        self.pagamentos[pid] = replace(self.pagamentos[pid], status=status)


@dataclass
class Cenario:
    n: Negocio
    mp: MpFalso
    pag: ServicoPagamentos
    plano: Plano


def preparar(verificado: bool = True) -> Cenario:
    n = montar()
    mp = MpFalso()
    pag = ServicoPagamentos(n.repo, n.amb.servico, n.cadastro, mp, URL, SEGREDO)
    plano = asyncio.run(n.amb.repo.criar_plano(NovoPlano("Mensal", 30, 4990, TODOS, True)))
    asyncio.run(
        n.cadastro.cadastrar("cli@exemplo.com", "Cli", "senha-forte-123", True, "1.1.1.1", "ua")
    )
    if verificado:
        u = asyncio.run(n.amb.repo.usuario_por_email("cli@exemplo.com"))
        assert u is not None
        asyncio.run(n.repo.marcar_email_verificado(u.id, T0))
    return Cenario(n, mp, pag, plano)


def ctx(c: Cenario, email: str = "cli@exemplo.com") -> Contexto:
    r = asyncio.run(c.n.amb.servico.login(email, "senha-forte-123", None, "1.1.1.1", "ua"))
    return asyncio.run(c.n.amb.servico.autenticar(r.token))


def assinar(data_id: str, req: str = "req-1", ts: str = str(T0)) -> str:
    m = f"id:{data_id};request-id:{req};ts:{ts};"
    return f"ts={ts},v1=" + hmac.new(SEGREDO.encode(), m.encode(), hashlib.sha256).hexdigest()


def webhook(c: Cenario, pid: str, req: str = "req-1") -> str:
    ts = str(c.n.amb.relogio.agora_ms())
    return asyncio.run(c.pag.webhook("payment", pid, assinar(pid, req, ts), req))


def test_checkout_cria_pix_e_reaproveita_o_pendente() -> None:
    c = preparar()
    cx = ctx(c)
    p = asyncio.run(c.pag.checkout(cx, c.plano.id))
    assert p.status is StatusPagamento.PENDENTE and p.valor_centavos == 4990
    assert p.qr_code == "000201-copia-e-cola" and p.provedor_id == "1000"
    assert p.expira_em == T0 + 30 * M
    assert c.mp.criados[0]["url"] == URL + "/api/pagamentos/webhook/mercadopago"
    assert c.mp.criados[0]["referencia"] == p.referencia
    p2 = asyncio.run(c.pag.checkout(cx, c.plano.id))
    assert p2.id == p.id and len(c.mp.criados) == 1
    eventos = asyncio.run(c.n.repo.eventos(p.id))
    assert [e.origem for e in eventos] == ["checkout"]


def test_checkout_exige_email_verificado_plano_a_venda_e_provedor() -> None:
    c = preparar(verificado=False)
    with pytest.raises(ErroConta) as e:
        asyncio.run(c.pag.checkout(ctx(c), c.plano.id))
    assert e.value.codigo == "email_nao_verificado"
    c = preparar()
    gratis = asyncio.run(c.n.amb.repo.criar_plano(NovoPlano("Demo", 30, 0, TODOS, True)))
    with pytest.raises(ErroConta) as e:
        asyncio.run(c.pag.checkout(ctx(c), gratis.id))
    assert e.value.codigo == "plano_indisponivel"
    with pytest.raises(ErroConta) as e:
        asyncio.run(c.pag.checkout(ctx(c), 999))
    assert e.value.codigo == "plano_indisponivel"
    c.mp.falhar = True
    with pytest.raises(ErroConta) as e:
        asyncio.run(c.pag.checkout(ctx(c), c.plano.id))
    assert e.value.status == 502
    [p] = asyncio.run(c.n.repo.listar_pagamentos())
    assert p.status is StatusPagamento.CANCELADO


def test_sem_provedor_pagamentos_desligados() -> None:
    n = montar()
    pag = ServicoPagamentos(n.repo, n.amb.servico, n.cadastro, None, URL, None)
    assert pag.habilitado is False
    with pytest.raises(ErroConta) as e:
        asyncio.run(pag.webhook("payment", "1", None, None))
    assert e.value.status == 404


def test_webhook_aprova_ativa_assinatura_uma_vez_so() -> None:
    c = preparar()
    cx = ctx(c)
    p = asyncio.run(c.pag.checkout(cx, c.plano.id))
    c.mp.mudar("1000", "approved")
    assert webhook(c, "1000") == "processado"
    assert webhook(c, "1000", "req-2") == "processado"  # repetição: nada muda
    p2 = asyncio.run(c.n.repo.pagamento(p.id))
    assert p2 is not None and p2.status is StatusPagamento.APROVADO and p2.assinatura_id
    assinaturas = asyncio.run(c.n.repo.assinaturas_do_usuario(cx.usuario.id))
    assert len(assinaturas) == 1
    assert (assinaturas[0].inicio, assinaturas[0].fim, assinaturas[0].origem) == (
        T0,
        T0 + 30 * D,
        "pix",
    )
    atual = asyncio.run(c.n.amb.repo.assinatura_atual(cx.usuario.id, T0))
    assert atual is not None and atual.fim == T0 + 30 * D


def test_webhook_com_assinatura_invalida_e_recusado_sem_consultar() -> None:
    c = preparar()
    asyncio.run(c.pag.checkout(ctx(c), c.plano.id))
    with pytest.raises(ErroConta) as e:
        asyncio.run(c.pag.webhook("payment", "1000", assinar("1000", "req-x"), "req-y"))
    assert e.value.status == 401
    assert c.mp.consultas == 0


def test_webhook_de_outro_tipo_ou_pagamento_alheio_e_ignorado() -> None:
    c = preparar()
    assert asyncio.run(c.pag.webhook("merchant_order", "5", assinar("5"), "req-1")) == "ignorado"
    c.mp.pagamentos["77"] = PagamentoMp("77", "approved", "", "referencia-de-outro-sistema", 4990)
    assert webhook(c, "77") == "ignorado"


def test_valor_divergente_nao_ativa() -> None:
    c = preparar()
    p = asyncio.run(c.pag.checkout(ctx(c), c.plano.id))
    c.mp.pagamentos["1000"] = replace(c.mp.pagamentos["1000"], status="approved", valor_centavos=1)
    webhook(c, "1000")
    p2 = asyncio.run(c.n.repo.pagamento(p.id))
    assert p2 is not None and p2.status is StatusPagamento.PENDENTE and p2.assinatura_id is None
    assert any(e.status == "divergencia" for e in asyncio.run(c.n.repo.eventos(p.id)))


def test_renovacao_soma_os_dias_restantes() -> None:
    c = preparar()
    cx = ctx(c)
    asyncio.run(c.pag.checkout(cx, c.plano.id))
    c.mp.mudar("1000", "approved")
    webhook(c, "1000")
    c.n.amb.relogio.avancar(10 * D)
    asyncio.run(c.pag.checkout(ctx(c), c.plano.id))
    c.mp.mudar("1001", "approved")
    webhook(c, "1001")
    atual = asyncio.run(c.n.amb.repo.assinatura_atual(cx.usuario.id, T0 + 10 * D))
    assert atual is not None and atual.fim == T0 + 30 * D  # a vigente é a primeira
    # A segunda fica empilhada: começa onde a primeira termina e soma os 30 dias.
    depois = asyncio.run(c.n.amb.repo.assinatura_atual(cx.usuario.id, T0 + 40 * D))
    assert depois is not None and (depois.inicio, depois.fim) == (T0 + 30 * D, T0 + 60 * D)


def test_estorno_encerra_so_o_periodo_daquele_pagamento() -> None:
    c = preparar()
    cx = ctx(c)
    asyncio.run(c.pag.checkout(cx, c.plano.id))
    c.mp.mudar("1000", "approved")
    webhook(c, "1000")
    c.n.amb.relogio.avancar(D)
    asyncio.run(c.pag.checkout(ctx(c), c.plano.id))
    c.mp.mudar("1001", "approved")
    webhook(c, "1001")
    c.n.amb.relogio.avancar(D)
    c.mp.mudar("1001", "refunded")
    webhook(c, "1001", "req-9")
    agora = T0 + 2 * D
    atual = asyncio.run(c.n.amb.repo.assinatura_atual(cx.usuario.id, agora))
    # Sobra a primeira assinatura (paga pelo primeiro Pix), até T0 + 30 dias.
    assert atual is not None and atual.fim == T0 + 30 * D
    c.mp.mudar("1000", "charged_back")
    webhook(c, "1000", "req-10")
    atual = asyncio.run(c.n.amb.repo.assinatura_atual(cx.usuario.id, agora))
    assert atual is not None and atual.fim <= agora
    ps = {p.provedor_id: p.status for p in asyncio.run(c.n.repo.listar_pagamentos())}
    assert ps == {"1000": StatusPagamento.CONTESTADO, "1001": StatusPagamento.ESTORNADO}


def test_pix_expirado_e_recusado() -> None:
    c = preparar()
    p = asyncio.run(c.pag.checkout(ctx(c), c.plano.id))
    c.n.amb.relogio.avancar(31 * M)
    c.mp.mudar("1000", "cancelled")
    webhook(c, "1000")
    p2 = asyncio.run(c.n.repo.pagamento(p.id))
    assert p2 is not None and p2.status is StatusPagamento.EXPIRADO
    # Expirado não é reaproveitado: um novo checkout cria outro Pix.
    p3 = asyncio.run(c.pag.checkout(ctx(c), c.plano.id))
    assert p3.id != p.id


def test_consulta_do_cliente_sincroniza_com_intervalo_minimo() -> None:
    c = preparar()
    cx = ctx(c)
    p = asyncio.run(c.pag.checkout(cx, c.plano.id))
    c.mp.mudar("1000", "approved")
    assert asyncio.run(c.pag.meu_pagamento(cx, p.id)).status is StatusPagamento.PENDENTE
    c.n.amb.relogio.avancar(11 * S)
    p1 = asyncio.run(c.pag.meu_pagamento(cx, p.id))
    assert p1.status is StatusPagamento.APROVADO
    consultas = c.mp.consultas
    asyncio.run(c.pag.meu_pagamento(cx, p.id))
    assert c.mp.consultas == consultas  # aprovado não consulta mais


def test_consulta_pendente_respeita_intervalo_e_falha_do_provedor_nao_quebra() -> None:
    c = preparar()
    cx = ctx(c)
    p = asyncio.run(c.pag.checkout(cx, c.plano.id))
    c.n.amb.relogio.avancar(11 * S)
    asyncio.run(c.pag.meu_pagamento(cx, p.id))
    asyncio.run(c.pag.meu_pagamento(cx, p.id))
    assert c.mp.consultas == 1
    c.n.amb.relogio.avancar(11 * S)
    c.mp.falhar = True
    p2 = asyncio.run(c.pag.meu_pagamento(cx, p.id))
    assert p2.status is StatusPagamento.PENDENTE


def test_cliente_nao_ve_pagamento_de_outro() -> None:
    c = preparar()
    p = asyncio.run(c.pag.checkout(ctx(c), c.plano.id))
    asyncio.run(
        c.n.cadastro.cadastrar("b@exemplo.com", "B", "senha-forte-123", True, "2.2.2.2", "ua")
    )
    with pytest.raises(ErroConta) as e:
        asyncio.run(c.pag.meu_pagamento(ctx(c, "b@exemplo.com"), p.id))
    assert e.value.status == 404
    assert asyncio.run(c.pag.meus_pagamentos(ctx(c, "b@exemplo.com"))) == []


def test_admin_nao_compra() -> None:
    c = preparar()
    asyncio.run(admin(c.n.amb))
    r = asyncio.run(
        c.n.amb.servico.login(
            "admin@exemplo.com", "senha-admin-123", codigo_totp(T0), "1.1.1.1", "ua"
        )
    )
    cx = asyncio.run(c.n.amb.servico.autenticar(r.token))
    with pytest.raises(ErroConta) as e:
        asyncio.run(c.pag.checkout(cx, c.plano.id))
    assert e.value.codigo == "admin_nao_compra"


def test_webhook_com_ts_velho_ou_futuro_e_recusado_mesmo_com_assinatura_valida() -> None:
    c = preparar()
    agora = c.n.amb.relogio.agora_ms()
    for ts in (agora - 6 * M, agora + 6 * M):
        with pytest.raises(ErroConta) as e:
            asyncio.run(c.pag.webhook("payment", "1000", assinar("1000", "r", str(ts)), "r"))
        assert e.value.status == 401
    # Dentro da janela passa da verificação (o pagamento é alheio: ignorado).
    ok = assinar("1000", "r", str(agora - 4 * M))
    assert asyncio.run(c.pag.webhook("merchant_order", "1000", ok, "r")) == "ignorado"
