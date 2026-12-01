"""Envio de e-mail: console (dev), memória (testes) e SMTP (produção)."""

import asyncio
import logging
from email.message import EmailMessage
from typing import Any

import pytest

from sinais.core.config import ErroConfiguracao
from sinais.negocio.email import (
    EnviadorConsole,
    EnviadorMemoria,
    EnviadorSmtp,
    Mensagem,
    carregar_enviador,
)


def test_memoria_guarda_as_mensagens() -> None:
    e = EnviadorMemoria()
    asyncio.run(e.enviar(Mensagem("a@b.com", "Oi", "corpo")))
    assert e.enviadas == [Mensagem("a@b.com", "Oi", "corpo")]


def test_console_registra_no_log(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    asyncio.run(EnviadorConsole().enviar(Mensagem("a@b.com", "Assunto", "link https://x/t")))
    assert any("https://x/t" in str(getattr(r, "campos", "")) for r in caplog.records)


class SmtpFalso:
    instancias: list["SmtpFalso"] = []

    def __init__(self, host: str, porta: int, timeout: float) -> None:
        self.host, self.porta = host, porta
        self.chamadas: list[Any] = []
        SmtpFalso.instancias.append(self)

    def __enter__(self) -> "SmtpFalso":
        return self

    def __exit__(self, *a: object) -> None:
        self.chamadas.append("quit")

    def starttls(self, context: object = None) -> None:
        self.chamadas.append("starttls")

    def login(self, u: str, s: str) -> None:
        self.chamadas.append(("login", u))

    def send_message(self, msg: EmailMessage) -> None:
        self.chamadas.append(("enviar", msg["To"], msg["Subject"], msg["From"]))


def test_smtp_starttls_com_login() -> None:
    SmtpFalso.instancias.clear()
    e = EnviadorSmtp(
        "smtp.exemplo.com",
        587,
        "user",
        "pw",
        "Sinais <nao-responda@x.com>",
        "starttls",
        fabrica=SmtpFalso,
    )
    asyncio.run(e.enviar(Mensagem("c@d.com", "Confirme", "texto")))
    s = SmtpFalso.instancias[0]
    assert (s.host, s.porta) == ("smtp.exemplo.com", 587)
    assert s.chamadas[0] == "starttls"
    assert ("login", "user") in s.chamadas
    assert ("enviar", "c@d.com", "Confirme", "Sinais <nao-responda@x.com>") in s.chamadas


def test_carregar_padroes() -> None:
    assert carregar_enviador({}) is None
    assert isinstance(carregar_enviador({"SINAIS_EMAIL_BACKEND": "console"}), EnviadorConsole)
    smtp = carregar_enviador(
        {
            "SINAIS_EMAIL_BACKEND": "smtp",
            "SINAIS_SMTP_HOST": "smtp.x.com",
            "SINAIS_SMTP_REMETENTE": "n@x.com",
        }
    )
    assert isinstance(smtp, EnviadorSmtp)


def test_producao_recusa_console_e_smtp_incompleto() -> None:
    with pytest.raises(ErroConfiguracao, match="SINAIS_EMAIL_BACKEND"):
        carregar_enviador({"SINAIS_EMAIL_BACKEND": "console", "SINAIS_AMBIENTE": "prod"})
    with pytest.raises(ErroConfiguracao, match="SINAIS_SMTP_HOST"):
        carregar_enviador({"SINAIS_EMAIL_BACKEND": "smtp"})
    with pytest.raises(ErroConfiguracao, match="SINAIS_EMAIL_BACKEND"):
        carregar_enviador({"SINAIS_EMAIL_BACKEND": "pombo"})
