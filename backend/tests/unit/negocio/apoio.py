"""Montagem do negócio com dublês em memória."""

from __future__ import annotations

import re
from dataclasses import dataclass

from sinais.contas.memoria import RepositorioContasMemoria
from sinais.negocio.cadastro import ServicoCadastro
from sinais.negocio.email import EnviadorMemoria
from sinais.negocio.memoria import RepositorioNegocioMemoria

from ..contas.dubles import Ambiente, ambiente

URL = "https://sinais.exemplo.com"


@dataclass
class Negocio:
    amb: Ambiente
    repo: RepositorioNegocioMemoria
    email: EnviadorMemoria
    cadastro: ServicoCadastro


def montar(com_email: bool = True) -> Negocio:
    amb = ambiente()
    assert isinstance(amb.repo, RepositorioContasMemoria)
    repo = RepositorioNegocioMemoria(amb.repo)
    email = EnviadorMemoria()
    cadastro = ServicoCadastro(repo, amb.servico, email if com_email else None, amb.contador, URL)
    return Negocio(amb, repo, email, cadastro)


def token_do_email(texto: str, rota: str) -> str:
    achado = re.search(re.escape(URL + rota) + r"#token=([A-Za-z0-9_\-]+)", texto)
    assert achado, texto
    return achado.group(1)
