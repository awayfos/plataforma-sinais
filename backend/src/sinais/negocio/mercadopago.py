"""Mercado Pago sem SDK: cria cobrança Pix, consulta pagamento e valida o webhook.

- ``POST /v1/payments`` com ``payment_method_id = pix`` e ``X-Idempotency-Key`` (a nossa
  referência: repetir a chamada não cria dois Pix).
- O webhook nunca é confiado sozinho: só diz *qual* pagamento mudou. O status vem sempre de
  ``GET /v1/payments/{id}``.
- Assinatura do webhook (cabeçalho ``x-signature: ts=…,v1=…``): HMAC-SHA256, com a chave
  secreta do painel, do manifesto ``id:{data.id};request-id:{x-request-id};ts:{ts};`` (partes
  ausentes saem do manifesto; ``data.id`` alfanumérico vai em minúsculas).
"""

from __future__ import annotations

import hashlib
import hmac
import re
from dataclasses import dataclass
from datetime import timedelta, timezone
from decimal import Decimal
from typing import Any, Protocol

import httpx

from sinais.core.tempo import InstanteMs, para_datetime
from sinais.logs import obter_logger
from sinais.negocio.modelos import StatusPagamento

_log = obter_logger(__name__)
_BRASILIA = timezone(timedelta(hours=-3))
_ID_VALIDO = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class ErroProvedor(Exception):
    """Falha ao falar com o provedor de pagamento (rede, HTTP ou resposta inesperada)."""


@dataclass(frozen=True, slots=True)
class PixCriado:
    provedor_id: str
    status: str
    qr_code: str
    qr_code_base64: str
    ticket_url: str


@dataclass(frozen=True, slots=True)
class PagamentoMp:
    id: str
    status: str
    status_detail: str
    external_reference: str | None
    valor_centavos: int


class PortaPagamentos(Protocol):
    async def criar_pix(
        self,
        referencia: str,
        valor_centavos: int,
        descricao: str,
        email: str,
        nome: str,
        expira_em: InstanteMs,
        notification_url: str | None,
    ) -> PixCriado: ...

    async def consultar(self, provedor_id: str) -> PagamentoMp: ...


def _data_mp(ms: InstanteMs) -> str:
    dt = para_datetime(ms).astimezone(_BRASILIA)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{ms % 1000:03d}-03:00"


def _centavos(valor: Any) -> int:
    return int((Decimal(str(valor)) * 100).to_integral_value())


class ClienteMercadoPago:
    def __init__(
        self,
        access_token: str,
        base_url: str = "https://api.mercadopago.com",
        transport: httpx.AsyncBaseTransport | None = None,
        timeout_s: float = 15.0,
    ) -> None:
        self._token = access_token
        self._base = base_url.rstrip("/")
        self._transport = transport
        self._timeout = timeout_s

    @property
    def teste(self) -> bool:
        return self._token.startswith("TEST-")

    async def _pedir(
        self,
        metodo: str,
        caminho: str,
        corpo: dict[str, Any] | None = None,
        idem: str | None = None,
    ) -> dict[str, Any]:
        cab = {"Authorization": f"Bearer {self._token}", "Accept": "application/json"}
        if idem:
            cab["X-Idempotency-Key"] = idem
        try:
            async with httpx.AsyncClient(
                base_url=self._base, transport=self._transport, timeout=self._timeout
            ) as c:
                r = await c.request(metodo, caminho, json=corpo, headers=cab)
        except httpx.HTTPError as erro:
            _log.warning("mp.rede", extra={"campos": {"erro": type(erro).__name__}})
            raise ErroProvedor("falha de rede com o Mercado Pago") from erro
        if r.status_code >= 400:
            _log.warning("mp.http", extra={"campos": {"status": r.status_code, "rota": caminho}})
            raise ErroProvedor(f"Mercado Pago respondeu HTTP {r.status_code}")
        try:
            dados = r.json()
        except ValueError as erro:
            raise ErroProvedor("resposta do Mercado Pago ilegível") from erro
        if not isinstance(dados, dict):
            raise ErroProvedor("resposta do Mercado Pago inesperada")
        return dados

    async def criar_pix(
        self,
        referencia: str,
        valor_centavos: int,
        descricao: str,
        email: str,
        nome: str,
        expira_em: InstanteMs,
        notification_url: str | None,
    ) -> PixCriado:
        corpo: dict[str, Any] = {
            "transaction_amount": float(Decimal(valor_centavos) / 100),
            "description": descricao[:200],
            "payment_method_id": "pix",
            "external_reference": referencia,
            "date_of_expiration": _data_mp(expira_em),
            "payer": {"email": email, "first_name": nome[:60]},
        }
        if notification_url and notification_url.startswith("https://"):
            corpo["notification_url"] = notification_url
        d = await self._pedir("POST", "/v1/payments", corpo, idem=referencia)
        try:
            dados = d["point_of_interaction"]["transaction_data"]
            return PixCriado(
                provedor_id=str(d["id"]),
                status=str(d.get("status", "pending")),
                qr_code=str(dados["qr_code"]),
                qr_code_base64=str(dados["qr_code_base64"]),
                ticket_url=str(dados.get("ticket_url") or ""),
            )
        except (KeyError, TypeError) as erro:
            raise ErroProvedor("resposta do Pix sem QR code") from erro

    async def consultar(self, provedor_id: str) -> PagamentoMp:
        if not _ID_VALIDO.match(provedor_id):
            raise ErroProvedor("id de pagamento inválido")
        d = await self._pedir("GET", f"/v1/payments/{provedor_id}")
        try:
            return PagamentoMp(
                id=str(d["id"]),
                status=str(d["status"]),
                status_detail=str(d.get("status_detail") or ""),
                external_reference=(
                    None if d.get("external_reference") is None else str(d["external_reference"])
                ),
                valor_centavos=_centavos(d["transaction_amount"]),
            )
        except (KeyError, TypeError, ArithmeticError) as erro:
            raise ErroProvedor("resposta de pagamento incompleta") from erro


def assinatura_webhook_valida(
    segredo: str, x_signature: str | None, x_request_id: str | None, data_id: str | None
) -> bool:
    if not segredo or not x_signature:
        return False
    partes: dict[str, str] = {}
    for item in x_signature.split(","):
        chave, _, valor = item.strip().partition("=")
        partes[chave.strip()] = valor.strip()
    ts, v1 = partes.get("ts"), partes.get("v1")
    if not ts or not v1:
        return False
    manifesto = ""
    if data_id:
        did = data_id.lower() if data_id.isalnum() else data_id
        manifesto += f"id:{did};"
    if x_request_id:
        manifesto += f"request-id:{x_request_id};"
    manifesto += f"ts:{ts};"
    esperado = hmac.new(segredo.encode(), manifesto.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado, v1.lower())


JANELA_WEBHOOK_MS = 5 * 60 * 1000


def webhook_recente(x_signature: str | None, agora_ms: int) -> bool:
    """Anti-replay: o ``ts`` (ms) da assinatura precisa estar a no máximo 5 min do relógio."""
    if not x_signature:
        return False
    for item in x_signature.split(","):
        chave, _, valor = item.strip().partition("=")
        if chave.strip() == "ts":
            try:
                return abs(agora_ms - int(valor.strip())) <= JANELA_WEBHOOK_MS
            except ValueError:
                return False
    return False


_MAPA = {
    "pending": StatusPagamento.PENDENTE,
    "in_process": StatusPagamento.PENDENTE,
    "authorized": StatusPagamento.PENDENTE,
    "approved": StatusPagamento.APROVADO,
    "rejected": StatusPagamento.RECUSADO,
    "cancelled": StatusPagamento.CANCELADO,
    "refunded": StatusPagamento.ESTORNADO,
    "charged_back": StatusPagamento.CONTESTADO,
    "in_mediation": StatusPagamento.EM_DISPUTA,
}


def mapear_status(status_mp: str, expirou: bool) -> StatusPagamento:
    nosso = _MAPA.get(status_mp, StatusPagamento.PENDENTE)
    if nosso is StatusPagamento.CANCELADO and expirou:
        return StatusPagamento.EXPIRADO
    return nosso
