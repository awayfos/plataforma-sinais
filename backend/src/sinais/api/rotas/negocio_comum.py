"""Apoio das rotas do negócio: acesso aos serviços e conversão de pagamentos."""

from __future__ import annotations

from sinais.api import esquemas_negocio as en
from sinais.api.servicos import Servicos
from sinais.contas.servico import ErroConta
from sinais.negocio.modelos import Pagamento, StatusPagamento
from sinais.negocio.servicos import ServicosNegocio


def negocio(s: Servicos) -> ServicosNegocio:
    if s.negocio is None:
        raise ErroConta(503, "indisponivel", "Recurso indisponível neste servidor.")
    return s.negocio


def pagamento_saida(p: Pagamento, plano: str | None) -> en.PagamentoSaida:
    pendente = p.status is StatusPagamento.PENDENTE
    return en.PagamentoSaida(
        id=p.id,
        plano_id=p.plano_id,
        plano=plano,
        valor_centavos=p.valor_centavos,
        status=p.status.value,
        criado_em=p.criado_em,
        expira_em=p.expira_em,
        aprovado_em=p.aprovado_em,
        qr_code=p.qr_code if pendente else None,
        qr_code_base64=p.qr_code_base64 if pendente else None,
        ticket_url=p.ticket_url if pendente else None,
    )


async def nomes_planos(s: Servicos) -> dict[int, str]:
    return {p.id: p.nome for p in await s.contas.repo.listar_planos()}
