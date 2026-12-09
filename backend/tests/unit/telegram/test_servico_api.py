import asyncio
from collections import Counter
from typing import Any

import pytest

from sinais.contas.servico import ErroConta
from sinais.negocio.lgpd import ServicoLgpd
from sinais.telegram.fila import FilaMemoria
from sinais.telegram.lgpd import lgpd_do_telegram
from sinais.telegram.repositorio import RepositorioTelegramMemoria
from sinais.telegram.servico_api import AVISO_DESLIGADO, ServicoTelegramApi, normalizar_telefone

from ..contas.dubles import T0


def servico(
    status: dict[str, Any] | None, **kw: Any
) -> tuple[ServicoTelegramApi, RepositorioTelegramMemoria, FilaMemoria]:
    repo, fila, cont = RepositorioTelegramMemoria(), FilaMemoria(), Counter[str]()

    async def ler() -> dict[str, Any] | None:
        return status

    async def limitar(chave: str, janela: int) -> int:
        cont[chave] += 1
        return cont[chave]

    return ServicoTelegramApi(repo, ler, lambda: T0, limitar, fila, **kw), repo, fila


ATIVO = {"ativo": True, "modo": "polling", "bot": "ravora_bot", "canal": True, "admin": True}


def test_status_desligado_e_parado_mostram_aviso() -> None:
    async def caso() -> None:
        s, _, _ = servico({"ativo": False})
        st = await s.status()
        assert (
            st["ativo"] is False
            and st["aviso"] == AVISO_DESLIGADO
            and "SINAIS_TELEGRAM_TOKEN" in st["aviso"]
        )
        s, _, _ = servico(None)
        assert "não respondeu" in (await s.status())["aviso"]
        s, _, _ = servico(ATIVO)
        assert (await s.status())["ativo"] and (await s.status())["bot"] == "ravora_bot"

    asyncio.run(caso())


def test_ligacao_gera_link_profundo_e_limita_por_hora() -> None:
    async def caso() -> None:
        s, repo, _ = servico(ATIVO)
        url, expira = await s.gerar_ligacao(1)
        assert url.startswith("https://t.me/ravora_bot?start=") and expira == T0 + 600_000
        token = url.split("=", 1)[1]
        assert token not in repr(repo._tokens)
        for _ in range(4):
            await s.gerar_ligacao(1)
        with pytest.raises(ErroConta) as e:
            await s.gerar_ligacao(1)
        assert e.value.status == 429
        off, _, _ = servico({"ativo": False})
        with pytest.raises(ErroConta) as e2:
            await off.gerar_ligacao(1)
        assert e2.value.status == 503

    asyncio.run(caso())


def test_desvincular_pelo_site_avisa_o_chat_e_preferencias() -> None:
    async def caso() -> None:
        s, repo, fila = servico(ATIVO)
        with pytest.raises(ErroConta):
            await s.preferencias(1, None, False, True)
        await repo.vincular(1, 55, T0)
        v = await s.preferencias(1, {"sinais": False}, (22, 7), True)
        assert v.pausado and v.silencio == (22, 7) and v.tipos["sinais"] is False
        v = await s.preferencias(1, None, None, None)
        assert v.silencio is None
        with pytest.raises(ErroConta):
            await s.preferencias(1, {"foo": True}, False, None)
        est = await s.estado(1)
        assert est["vinculado"] and est["disponivel"]
        await s.desvincular(1)
        assert (await s.estado(1))["vinculado"] is False
        assert fila.itens[0][1].chat_id == 55 and "desconectada" in fila.itens[0][1].texto

    asyncio.run(caso())


def test_telefone_normalizado_e_consentimento_com_data_e_opt_out() -> None:
    assert normalizar_telefone("(11) 91234-5678") == "+5511912345678"
    assert normalizar_telefone("+55 11 3123-4567") == "+551131234567"
    for ruim in ("123", "abc", "551199"):
        with pytest.raises(ErroConta):
            normalizar_telefone(ruim)

    async def caso() -> None:
        s, repo, _ = servico(ATIVO)
        with pytest.raises(ErroConta):
            await s.salvar_contato(1, None, True)
        c = await s.salvar_contato(1, "11 91234-5678", True)
        assert c.consentimento and c.consentimento_em == T0 and c.telefone == "+5511912345678"
        c = await s.salvar_contato(1, None, False)  # opt-out
        assert not c.consentimento and c.telefone is None and c.revogado_em == T0
        assert (await repo.contato(1)).telefone is None  # type: ignore[union-attr]

    asyncio.run(caso())


def test_webhook_confere_o_segredo() -> None:
    async def caso() -> None:
        recebidos: list[str] = []

        async def empurrar(corpo: str) -> None:
            recebidos.append(corpo)

        s, _, _ = servico(ATIVO, webhook_segredo="segredo-123", empurrar_update=empurrar)
        await s.receber_webhook("segredo-123", "{}")
        assert recebidos == ["{}"]
        for ruim in (None, "", "errado"):
            with pytest.raises(ErroConta) as e:
                await s.receber_webhook(ruim, "{}")
            assert e.value.status == 403
        sem, _, _ = servico(ATIVO)
        with pytest.raises(ErroConta) as e2:
            await sem.receber_webhook("x", "{}")
        assert e2.value.status == 404

    asyncio.run(caso())


def test_agendar_valida_texto_e_cancelar_so_agendado() -> None:
    async def caso() -> None:
        s, _, _ = servico(ATIVO)
        with pytest.raises(ErroConta):
            await s.agendar("   ", None, 1)
        p = await s.agendar("Olá", T0 + 1000, 1)
        assert p.status == "agendado" and "risco" in s.previa("Olá").lower()
        await s.cancelar_post(p.id)
        with pytest.raises(ErroConta) as e:
            await s.cancelar_post(p.id)
        assert e.value.status == 409

    asyncio.run(caso())


def test_lgpd_exporta_e_apaga_vinculo_e_contato() -> None:
    async def caso() -> None:
        s, repo, _ = servico(ATIVO)
        await repo.vincular(1, 55, T0)
        await s.salvar_contato(1, "11 91234-5678", True)
        token_url, _ = await s.gerar_ligacao(1)
        fontes, apagadores = lgpd_do_telegram(repo)
        dados = {nome: await f(1) for nome, f in fontes}
        assert dados["telegram_vinculo"]["chat_id"] == 55
        assert dados["contato_mensagens"]["telefone"] == "+5511912345678"
        assert dados["contato_mensagens"]["consentimento_em"] == T0
        assert token_url.split("=")[1] not in str(dados)  # nunca exporta o token
        for apagar in apagadores:
            await apagar(1)
        for _, f in fontes:
            assert await f(1) is None
        assert ServicoLgpd is not None

    asyncio.run(caso())
