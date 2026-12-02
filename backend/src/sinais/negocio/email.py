"""Envio de e-mail plugável: ``console`` (só desenvolvimento: escreve no log, inclusive links com
token), ``smtp`` (produção) e memória (testes). Sem backend configurado, o autocadastro fica
desligado."""

from __future__ import annotations

import asyncio
import smtplib
import ssl
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from typing import Any, Protocol

from sinais.core.config import ErroConfiguracao
from sinais.logs import obter_logger

_log = obter_logger(__name__)


@dataclass(frozen=True, slots=True)
class Mensagem:
    para: str
    assunto: str
    texto: str


class EnviadorEmail(Protocol):
    async def enviar(self, mensagem: Mensagem) -> None: ...


@dataclass
class EnviadorMemoria:
    enviadas: list[Mensagem] = field(default_factory=list)

    async def enviar(self, mensagem: Mensagem) -> None:
        self.enviadas.append(mensagem)


class EnviadorConsole:
    """Desenvolvimento: o e-mail inteiro vai para o log (nunca em produção)."""

    async def enviar(self, mensagem: Mensagem) -> None:
        _log.info(
            "email.console",
            extra={
                "campos": {
                    "para": mensagem.para,
                    "assunto": mensagem.assunto,
                    "texto": mensagem.texto,
                }
            },
        )


class EnviadorSmtp:
    def __init__(
        self,
        host: str,
        porta: int,
        usuario: str | None,
        senha: str | None,
        remetente: str,
        seguranca: str = "starttls",
        fabrica: Callable[..., Any] | None = None,
        timeout_s: float = 15.0,
    ) -> None:
        self._host, self._porta = host, porta
        self._usuario, self._senha = usuario, senha
        self._remetente = remetente
        self._seguranca = seguranca
        self._timeout = timeout_s
        if fabrica is None:
            fabrica = smtplib.SMTP_SSL if seguranca == "ssl" else smtplib.SMTP
        self._fabrica = fabrica

    def _enviar(self, m: Mensagem) -> None:
        msg = EmailMessage()
        msg["From"] = self._remetente
        msg["To"] = m.para
        msg["Subject"] = m.assunto
        msg["Date"] = formatdate(localtime=False)
        msg["Message-ID"] = make_msgid()
        msg.set_content(m.texto)
        with self._fabrica(self._host, self._porta, timeout=self._timeout) as smtp:
            if self._seguranca == "starttls":
                smtp.starttls(context=ssl.create_default_context())
            if self._usuario:
                smtp.login(self._usuario, self._senha or "")
            smtp.send_message(msg)

    async def enviar(self, mensagem: Mensagem) -> None:
        await asyncio.to_thread(self._enviar, mensagem)
        _log.info("email.enviado", extra={"campos": {"assunto": mensagem.assunto}})


def carregar_enviador(env: Mapping[str, str]) -> EnviadorEmail | None:
    """``SINAIS_EMAIL_BACKEND``: vazio/``desligado`` (sem e-mail), ``console`` ou ``smtp``."""
    backend = env.get("SINAIS_EMAIL_BACKEND", "").strip().lower()
    prod = env.get("SINAIS_AMBIENTE", "dev") == "prod"
    if backend in ("", "desligado"):
        return None
    if backend == "console":
        if prod:
            raise ErroConfiguracao(
                "configuração inválida: SINAIS_EMAIL_BACKEND (console só no desenvolvimento)"
            )
        return EnviadorConsole()
    if backend != "smtp":
        raise ErroConfiguracao("configuração inválida: SINAIS_EMAIL_BACKEND (valor inválido)")
    faltando = [v for v in ("SINAIS_SMTP_HOST", "SINAIS_SMTP_REMETENTE") if not env.get(v)]
    if faltando:
        raise ErroConfiguracao(
            "configuração inválida: " + ", ".join(f"{v} (ausente)" for v in faltando)
        )
    seguranca = env.get("SINAIS_SMTP_SEGURANCA", "starttls")
    if seguranca not in ("starttls", "ssl", "nenhuma"):
        raise ErroConfiguracao("configuração inválida: SINAIS_SMTP_SEGURANCA (valor inválido)")
    try:
        porta = int(env.get("SINAIS_SMTP_PORTA", "465" if seguranca == "ssl" else "587"))
    except ValueError:
        raise ErroConfiguracao(
            "configuração inválida: SINAIS_SMTP_PORTA (valor inválido)"
        ) from None
    return EnviadorSmtp(
        env["SINAIS_SMTP_HOST"],
        porta,
        env.get("SINAIS_SMTP_USUARIO") or None,
        env.get("SINAIS_SMTP_SENHA") or None,
        env["SINAIS_SMTP_REMETENTE"],
        seguranca,
    )
