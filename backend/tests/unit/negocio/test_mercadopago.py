"""Cliente do Mercado Pago (sem SDK) com respostas gravadas e vetores de assinatura do webhook."""

import asyncio
import hashlib
import hmac
import json

import httpx
import pytest

from sinais.negocio.mercadopago import (
    ClienteMercadoPago,
    ErroProvedor,
    assinatura_webhook_valida,
    mapear_status,
)
from sinais.negocio.modelos import StatusPagamento

T0 = 1795575600000  # 2026-11-27T00:20:00Z

# Resposta gravada (formato da API v1/payments para Pix, valores fictícios de teste).
RESPOSTA_CRIAR = {
    "id": 1325891234,
    "status": "pending",
    "status_detail": "pending_waiting_transfer",
    "external_reference": "ref-abc",
    "transaction_amount": 49.9,
    "date_of_expiration": "2026-11-26T21:50:00.000-03:00",
    "point_of_interaction": {
        "type": "PIX",
        "transaction_data": {
            "qr_code": "00020126580014br.gov.bcb.pix0136teste-copia-e-cola5204000053039865406"
            "49.905802BR6304ABCD",
            "qr_code_base64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk",
            "ticket_url": "https://www.mercadopago.com.br/payments/1325891234/ticket?caller_id=1",
        },
    },
}
RESPOSTA_CONSULTA = {**RESPOSTA_CRIAR, "status": "approved", "status_detail": "accredited"}


def cliente(responder: object) -> tuple[ClienteMercadoPago, list[httpx.Request]]:
    pedidos: list[httpx.Request] = []

    def tratar(req: httpx.Request) -> httpx.Response:
        pedidos.append(req)
        return responder(req)  # type: ignore[operator, no-any-return]

    c = ClienteMercadoPago(
        "TEST-123", "https://api.mercadopago.com", transport=httpx.MockTransport(tratar)
    )
    return c, pedidos


def test_criar_pix_envia_idempotencia_e_le_qr() -> None:
    c, pedidos = cliente(lambda r: httpx.Response(201, json=RESPOSTA_CRIAR))
    pix = asyncio.run(
        c.criar_pix(
            referencia="ref-abc",
            valor_centavos=4990,
            descricao="Plano Mensal",
            email="ana@exemplo.com",
            nome="Ana",
            expira_em=T0 + 30 * 60_000,
            notification_url="https://sinais.exemplo.com/api/pagamentos/webhook/mercadopago",
        )
    )
    req = pedidos[0]
    assert req.method == "POST" and req.url.path == "/v1/payments"
    assert req.headers["Authorization"] == "Bearer TEST-123"
    assert req.headers["X-Idempotency-Key"] == "ref-abc"
    corpo = json.loads(req.content)
    assert corpo["payment_method_id"] == "pix"
    assert corpo["transaction_amount"] == 49.9
    assert corpo["external_reference"] == "ref-abc"
    assert corpo["payer"]["email"] == "ana@exemplo.com"
    assert corpo["date_of_expiration"].endswith("-03:00")
    assert corpo["notification_url"].startswith("https://")
    assert pix.provedor_id == "1325891234"
    assert pix.qr_code.startswith("000201")
    assert pix.qr_code_base64.startswith("iVBOR")
    assert pix.ticket_url.startswith("https://")


def test_criar_sem_notification_url_quando_nao_https() -> None:
    c, pedidos = cliente(lambda r: httpx.Response(201, json=RESPOSTA_CRIAR))
    asyncio.run(c.criar_pix("ref-abc", 100, "x", "a@b.com", "A", T0, None))
    assert "notification_url" not in json.loads(pedidos[0].content)


def test_consultar_le_status_valor_e_referencia() -> None:
    c, pedidos = cliente(lambda r: httpx.Response(200, json=RESPOSTA_CONSULTA))
    mp = asyncio.run(c.consultar("1325891234"))
    assert pedidos[0].url.path == "/v1/payments/1325891234"
    assert (mp.id, mp.status, mp.external_reference, mp.valor_centavos) == (
        "1325891234",
        "approved",
        "ref-abc",
        4990,
    )


def test_consultar_recusa_id_estranho() -> None:
    c, pedidos = cliente(lambda r: httpx.Response(200, json=RESPOSTA_CONSULTA))
    with pytest.raises(ErroProvedor):
        asyncio.run(c.consultar("../v1/users/me"))
    assert pedidos == []


@pytest.mark.parametrize("status", [400, 401, 500, 503])
def test_erros_http_viram_erro_provedor(status: int) -> None:
    c, _ = cliente(lambda r: httpx.Response(status, json={"message": "x"}))
    with pytest.raises(ErroProvedor):
        asyncio.run(c.consultar("1"))


def test_erro_de_rede_vira_erro_provedor() -> None:
    def falhar(r: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("sem rede")

    c, _ = cliente(falhar)
    with pytest.raises(ErroProvedor):
        asyncio.run(c.consultar("1"))


# ----------------------------------------------------------------- webhook
SEGREDO = "segredo-de-teste-do-webhook"


def assinar(data_id: str, request_id: str, ts: str, segredo: str = SEGREDO) -> str:
    manifesto = f"id:{data_id};request-id:{request_id};ts:{ts};"
    v1 = hmac.new(segredo.encode(), manifesto.encode(), hashlib.sha256).hexdigest()
    return f"ts={ts},v1={v1}"


def test_vetor_fixo_de_assinatura() -> None:
    # Vetor calculado fora do código (openssl dgst -sha256 -hmac segredo-de-teste-do-webhook)
    # sobre "id:123456;request-id:bb56a2f1-6aae-46ac-982e-9dcd3581d08e;ts:1742505638683;".
    v1 = "443c4734a40d2a4b5a0300ca2cb64ebc3469de15d88c8e35e9b01eedd547962e"
    cabecalho = f"ts=1742505638683,v1={v1}"
    assert assinatura_webhook_valida(
        SEGREDO, cabecalho, "bb56a2f1-6aae-46ac-982e-9dcd3581d08e", "123456"
    )
    assert not assinatura_webhook_valida(
        SEGREDO, cabecalho, "bb56a2f1-6aae-46ac-982e-9dcd3581d08f", "123456"
    )


def test_assinatura_valida_e_invalida() -> None:
    cab = assinar("123456", "req-1", "1700000000")
    assert assinatura_webhook_valida(SEGREDO, cab, "req-1", "123456")
    assert not assinatura_webhook_valida(SEGREDO, cab, "req-2", "123456")
    assert not assinatura_webhook_valida(SEGREDO, cab, "req-1", "654321")
    assert not assinatura_webhook_valida("outro", cab, "req-1", "123456")
    assert not assinatura_webhook_valida(SEGREDO, None, "req-1", "123456")
    assert not assinatura_webhook_valida(SEGREDO, "lixo", "req-1", "123456")
    assert not assinatura_webhook_valida(SEGREDO, "ts=1,v1=", "req-1", "123456")


def test_id_alfanumerico_vai_em_minusculas_e_espacos_no_cabecalho() -> None:
    cab = assinar("abc123", "req-1", "1700000000").replace(",", ", ")
    assert assinatura_webhook_valida(SEGREDO, cab, "req-1", "ABC123")


def test_partes_ausentes_saem_do_manifesto() -> None:
    manifesto = "id:99;ts:1700000000;"
    v1 = hmac.new(SEGREDO.encode(), manifesto.encode(), hashlib.sha256).hexdigest()
    assert assinatura_webhook_valida(SEGREDO, f"ts=1700000000,v1={v1}", None, "99")


@pytest.mark.parametrize(
    ("mp", "expirou", "nosso"),
    [
        ("pending", False, StatusPagamento.PENDENTE),
        ("in_process", False, StatusPagamento.PENDENTE),
        ("authorized", False, StatusPagamento.PENDENTE),
        ("approved", False, StatusPagamento.APROVADO),
        ("approved", True, StatusPagamento.APROVADO),
        ("rejected", False, StatusPagamento.RECUSADO),
        ("cancelled", False, StatusPagamento.CANCELADO),
        ("cancelled", True, StatusPagamento.EXPIRADO),
        ("refunded", False, StatusPagamento.ESTORNADO),
        ("charged_back", False, StatusPagamento.CONTESTADO),
        ("in_mediation", False, StatusPagamento.EM_DISPUTA),
        ("desconhecido", False, StatusPagamento.PENDENTE),
    ],
)
def test_mapa_de_status(mp: str, expirou: bool, nosso: StatusPagamento) -> None:
    assert mapear_status(mp, expirou) is nosso
