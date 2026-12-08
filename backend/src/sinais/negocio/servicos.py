"""Contêiner dos serviços do negócio injetado na API (``Servicos.negocio``)."""

from __future__ import annotations

from dataclasses import dataclass, field

from sinais.negocio.cadastro import ServicoCadastro
from sinais.negocio.lgpd import ServicoLgpd
from sinais.negocio.pagamentos import ServicoPagamentos
from sinais.negocio.repositorio import RepositorioNegocio
from sinais.negocio.saude import Sonda


@dataclass
class ServicosNegocio:
    repo: RepositorioNegocio
    cadastro: ServicoCadastro
    pagamentos: ServicoPagamentos
    lgpd: ServicoLgpd
    # Sondas rápidas para /api/saude (público, sem detalhes) e completas para o admin.
    sondas_publicas: dict[str, Sonda] = field(default_factory=dict)
    sondas: dict[str, Sonda] = field(default_factory=dict)
    versao: str = "desconhecida"
