import asyncio
from typing import Any

from sinais.core.dominio import Expiracao
from sinais.ia_trader.armazem import RepositorioIAMemoria
from sinais.ia_trader.estatisticas import OperacaoIA
from sinais.operacoes.liquidacao import ResultadoOperacao
from sinais.telegram.avisos_admin import AvisosAdmin
from sinais.telegram.canal import Canal, formatar_post, texto_resumo_diario
from sinais.telegram.notificacoes import Mercado

from .apoio import cena, inserir_sinal, ms_brt

CANAL = -1001234567890
ADMIN = 4242
LEITURA = {
    "leitura": {
        "vies": "neutro",
        "forca": "fraco",
        "contexto": "lateral",
        "o_que_esperar": "Faixa estreita.",
        "aviso": "x",
    }
}


def canal_de(c: Any, licoes: Any = None) -> Canal:
    async def ler(s: str) -> Mercado:
        m: Mercado = c.mercado[s]
        return m

    return Canal(
        c.repo,
        c.fila,
        CANAL,
        c.sinais,
        ler,
        ("BTCUSDT", "ETHUSDT"),
        licoes,
        "https://ravora.exemplo",
    )


def test_resumo_diario_e_descritivo_e_diz_que_nao_e_sinal() -> None:
    t = texto_resumo_diario({"BTCUSDT": LEITURA, "ETHUSDT": None})
    assert t is not None and "não é sinal" in t and "Bitcoin" in t and "Ethereum" not in t
    assert "COMPRA" not in t and "VENDA" not in t and "risco" in t.lower()
    assert texto_resumo_diario({"BTCUSDT": None}) is None


def test_canal_publica_resumo_uma_vez_por_dia_apos_as_8h() -> None:
    async def caso() -> None:
        c = await cena(ms_brt(2026, 12, 8, 7))
        c.mercado["BTCUSDT"] = Mercado(analise=LEITURA)
        k = canal_de(c)
        assert await k.rodar(c.agora) == 0
        c.agora = ms_brt(2026, 12, 8, 8, 1)
        assert await k.rodar(c.agora) == 1
        assert await k.rodar(c.agora + 60_000) == 0
        assert c.textos(CANAL) and "Resumo do dia" in c.textos(CANAL)[0]

    asyncio.run(caso())


def test_resultados_so_publicos_decididos_e_so_quando_existem() -> None:
    async def caso() -> None:
        c = await cena(ms_brt(2026, 12, 8, 21, 5))
        k = canal_de(c)
        assert await k.resultados(c.agora, "2026-12-08") == 0
        s1 = await inserir_sinal(c, "publico", exp=Expiracao.M5, decisao=c.agora - 3_600_000)
        s2 = await inserir_sinal(c, "sombra", exp=Expiracao.M1, decisao=c.agora - 3_600_000)
        await c.sinais.liquidar(s1, None, None, ResultadoOperacao.LOSS, c.agora)
        await c.sinais.liquidar(s2, None, None, ResultadoOperacao.WIN, c.agora)
        assert await k.resultados(c.agora, "2026-12-08") == 1
        t = c.textos(CANAL)[0]
        assert "WIN 0 · LOSS 1" in t and "inclusive as perdas" in t

    asyncio.run(caso())


def test_estatisticas_de_transparencia_na_segunda() -> None:
    async def caso() -> None:
        c = await cena(ms_brt(2026, 12, 7, 10, 5))
        k = canal_de(c)
        assert await k.rodar(c.agora) == 0
        s = await inserir_sinal(c, "publico", decisao=c.agora - 3_600_000)
        await c.sinais.liquidar(s, None, None, ResultadoOperacao.WIN, c.agora)
        assert await k.rodar(c.agora) >= 1
        assert any("Transparência" in t and "5m" in t for t in c.textos(CANAL))
        assert any("Amostras pequenas" in t for t in c.textos(CANAL))

    asyncio.run(caso())


def test_licoes_novas_nao_repetem() -> None:
    async def caso() -> None:
        c = await cena()

        async def licoes() -> list[dict[str, Any]]:
            return [{"id": "1-0", "titulo": "O que é suporte", "resumo": "Conceito.", "url": ""}]

        k = canal_de(c, licoes)
        assert await k.licoes_novas(c.agora) == 1 and await k.licoes_novas(c.agora) == 0
        assert "O que é suporte" in c.textos(CANAL)[0]

    asyncio.run(caso())


def test_post_manual_escapa_html_e_leva_rodape_de_risco() -> None:
    p = formatar_post("  <b>oi</b> & tchau ")
    assert "&lt;b&gt;oi&lt;/b&gt; &amp; tchau" in p and "risco" in p.lower()


def test_post_agendado_so_sai_na_hora_e_uma_vez() -> None:
    async def caso() -> None:
        c = await cena()
        k = canal_de(c)
        await c.repo.criar_post("Olá canal", c.agora + 60_000, 1, c.agora)
        assert await k.posts_agendados(c.agora) == 0
        assert await k.posts_agendados(c.agora + 60_000) == 1
        assert await k.posts_agendados(c.agora + 120_000) == 0
        assert len(c.textos(CANAL)) == 1

    asyncio.run(caso())


def op(id_: str, t: int, resultado: str | None) -> OperacaoIA:
    return OperacaoIA(id_, "BTCUSDT", 1, Expiracao.M5, [], 0.4, 0.55, 1, resultado, "texto", t)


def test_admin_recebe_ia_sombra_e_saude_e_so_o_admin() -> None:
    async def caso() -> None:
        c = await cena()
        ia = RepositorioIAMemoria()
        estado: dict[str, Any] = {"ticks": {"ok": True}}

        async def saude() -> dict[str, Any]:
            return {"componentes": dict(estado)}

        adm = AvisosAdmin(c.repo, c.fila, ADMIN, ia, c.sinais, saude)
        assert await adm.rodar(c.agora) == 0  # primeira rodada marca cursores
        await ia.registrar(op("a", c.agora + 1, "WIN"))
        await ia.registrar(op("b", c.agora + 2, None))
        await ia.registrar(op("velha", c.agora - 5, "LOSS"))
        await c.sinais.alertar(
            c.agora,
            "desligamento",
            "estrat",
            "BTCUSDT",
            Expiracao.M5,
            "Wilson abaixo do equilíbrio",
        )
        estado["ticks"] = {"ok": False, "erro": "tempo_esgotado"}
        assert await adm.rodar(c.agora + 10) == 3
        assert await adm.rodar(c.agora + 20) == 0  # nada repete
        estado["ticks"] = {"ok": True}
        assert await adm.rodar(c.agora + 30) == 1
        textos = c.textos(ADMIN)
        assert any("Mente da IA" in t and "só admin" in t for t in textos)
        assert any("Desligamento automático" in t for t in textos)
        assert any("problema: ticks" in t for t in textos) and any(
            "recuperado: ticks" in t for t in textos
        )
        assert {i.chat_id for _, i in c.fila.itens} == {ADMIN}

    asyncio.run(caso())
