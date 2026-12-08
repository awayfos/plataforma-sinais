"""Esquemas das rotas do negócio (cadastro, pagamentos, site público, admin de negócio)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from sinais.api.esquemas import RecursosPlano

type StatusPagamentoRotulo = Literal[
    "pendente",
    "aprovado",
    "recusado",
    "cancelado",
    "expirado",
    "estornado",
    "contestado",
    "em_disputa",
]


class _Saida(BaseModel):
    model_config = ConfigDict(frozen=True)


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ------------------------------------------------------------------ público
class PlanoPublico(_Saida):
    id: int
    nome: str
    duracao_dias: int
    preco_centavos: int
    recursos: RecursosPlano


class ConfigPublica(_Saida):
    cadastro: bool
    pagamentos: bool
    pagamentos_teste: bool


class Saude(_Saida):
    status: Literal["ok", "alerta", "falha"]


# ----------------------------------------------------------------- cadastro
class CadastroEntrada(_Entrada):
    email: str = Field(max_length=254)
    nome: str = Field(min_length=1, max_length=120)
    senha: str = Field(min_length=10, max_length=256)
    aceite_termos: bool


class Mensagem(_Saida):
    mensagem: str


class TokenEntrada(_Entrada):
    token: str = Field(min_length=10, max_length=256)


class EsqueciEntrada(_Entrada):
    email: str = Field(max_length=254)


class RedefinirEntrada(_Entrada):
    token: str = Field(min_length=10, max_length=256)
    senha: str = Field(min_length=10, max_length=256)


class SituacaoCadastro(_Saida):
    email_verificado: bool


# --------------------------------------------------------------- pagamentos
class CheckoutEntrada(_Entrada):
    plano_id: int


class PagamentoSaida(_Saida):
    id: int
    plano_id: int
    plano: str | None
    valor_centavos: int
    status: StatusPagamentoRotulo
    criado_em: int
    expira_em: int | None
    aprovado_em: int | None
    # Só enquanto pendente.
    qr_code: str | None
    qr_code_base64: str | None
    ticket_url: str | None


class ResultadoWebhook(_Saida):
    resultado: Literal["processado", "ignorado"]


# -------------------------------------------------------------------- admin
class ContagemStatus(_Saida):
    n: int
    valor_centavos: int


class PagamentoAdmin(PagamentoSaida):
    usuario_id: int
    email: str | None
    provedor_id: str | None


class MetricasNegocio(_Saida):
    dias: int
    assinantes_ativos: int
    mrr_centavos: int
    novos_clientes: int
    novos_cadastros: int
    ativos_inicio: int
    cancelados: int
    churn: float | None
    receita_centavos: int
    conversao: float | None
    pagamentos_por_status: dict[str, ContagemStatus]
    avisos: list[str]
    ultimos_pagamentos: list[PagamentoAdmin]


class SaudeAdmin(_Saida):
    status: Literal["ok", "alerta", "falha"]
    versao: str
    t: int
    componentes: dict[str, dict[str, Any]]


class AnonimizarEntrada(_Entrada):
    # O admin digita o e-mail atual da conta para confirmar.
    confirmacao: str = Field(max_length=254)
