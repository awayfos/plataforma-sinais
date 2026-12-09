import asyncio
import json

import httpx
import pytest

from sinais.core.config import ErroConfiguracao
from sinais.telegram.cliente import ClienteTelegram, ErroRede, ErroTelegram
from sinais.telegram.config import carregar_configuracao_telegram

from .apoio import gravado


def test_sem_token_o_servico_fica_desligado() -> None:
    assert carregar_configuracao_telegram({}) is None
    assert carregar_configuracao_telegram({"SINAIS_TELEGRAM_TOKEN": "  "}) is None


def test_configuracao_completa_e_modo() -> None:
    cfg = carregar_configuracao_telegram(
        {
            "SINAIS_TELEGRAM_TOKEN": "123:ABC",
            "SINAIS_TELEGRAM_CANAL_ID": "-1001234567890",
            "SINAIS_TELEGRAM_ADMIN_CHAT_ID": "42",
        }
    )
    assert cfg is not None and cfg.modo == "polling"
    assert cfg.admin_chat_id == 42 and cfg.canal_id == "-1001234567890"
    assert "123:ABC" not in repr(cfg)


def test_webhook_exige_https_e_segredo_e_chat_do_admin_numerico() -> None:
    base = {"SINAIS_TELEGRAM_TOKEN": "123:ABC"}
    for extra in (
        {"SINAIS_TELEGRAM_WEBHOOK_URL": "http://x.com/w", "SINAIS_TELEGRAM_WEBHOOK_SEGREDO": "s"},
        {"SINAIS_TELEGRAM_WEBHOOK_URL": "https://x.com/w"},
        {"SINAIS_TELEGRAM_ADMIN_CHAT_ID": "abc"},
    ):
        with pytest.raises(ErroConfiguracao) as e:
            carregar_configuracao_telegram({**base, **extra})
        assert "123:ABC" not in str(e.value)
    ok = carregar_configuracao_telegram(
        {
            **base,
            "SINAIS_TELEGRAM_WEBHOOK_URL": "https://x.com/w",
            "SINAIS_TELEGRAM_WEBHOOK_SEGREDO": "s",
        }
    )
    assert ok is not None and ok.modo == "webhook"


def cliente_com(resposta: object, status: int = 200) -> tuple[ClienteTelegram, list[httpx.Request]]:
    vistos: list[httpx.Request] = []

    def tratar(req: httpx.Request) -> httpx.Response:
        vistos.append(req)
        return httpx.Response(status, json=resposta)

    http = httpx.AsyncClient(transport=httpx.MockTransport(tratar))
    return ClienteTelegram("111:SEGREDO", http), vistos


def test_get_me_e_envio_usam_a_url_oficial_com_html() -> None:
    async def caso() -> None:
        c, vistos = cliente_com(gravado("get_me"))
        assert (await c.get_me())["username"] == "ravora_sinais_bot"
        c2, vistos2 = cliente_com(gravado("send_message_ok"))
        r = await c2.enviar(555, "<b>oi</b>", [[{"text": "ok", "callback_data": "x"}]])
        assert r["message_id"] == 101
        req = vistos2[0]
        assert str(req.url) == "https://api.telegram.org/bot111:SEGREDO/sendMessage"
        corpo = json.loads(req.content)
        assert corpo["parse_mode"] == "HTML" and corpo["reply_markup"]["inline_keyboard"]
        assert vistos[0].url.path.endswith("/getMe")

    asyncio.run(caso())


def test_erros_da_api_trazem_codigo_e_retry_after() -> None:
    async def caso() -> None:
        c, _ = cliente_com(gravado("send_message_429"), 429)
        with pytest.raises(ErroTelegram) as e:
            await c.enviar(1, "x")
        assert e.value.codigo == 429 and e.value.retry_apos == 7
        c, _ = cliente_com(gravado("send_message_403"), 403)
        with pytest.raises(ErroTelegram) as e2:
            await c.enviar(1, "x")
        assert e2.value.codigo == 403

    asyncio.run(caso())


def test_falha_de_rede_nao_vaza_o_token() -> None:
    async def caso() -> None:
        def falhar(req: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("boom", request=req)

        c = ClienteTelegram("111:SEGREDO", httpx.AsyncClient(transport=httpx.MockTransport(falhar)))
        with pytest.raises(ErroRede) as e:
            await c.get_me()
        assert "SEGREDO" not in str(e.value) and "SEGREDO" not in repr(e.value.__cause__)

    asyncio.run(caso())


def test_get_updates_gravado_e_webhook() -> None:
    async def caso() -> None:
        c, vistos = cliente_com(gravado("get_updates"))
        ups = await c.get_updates(900001, 0)
        assert [u["update_id"] for u in ups] == [900001, 900002]
        assert json.loads(vistos[0].content)["offset"] == 900001
        c, vistos = cliente_com({"ok": True, "result": True})
        await c.definir_webhook("https://x.com/api/telegram/webhook", "seg")
        corpo = json.loads(vistos[0].content)
        assert corpo["secret_token"] == "seg"  # noqa: S105

    asyncio.run(caso())
