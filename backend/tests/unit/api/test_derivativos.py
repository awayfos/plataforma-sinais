"""``GET /api/derivativos``: autenticação, plano, isolamento por ativo e dado defasado."""

import asyncio

import pytest

pytest.importorskip("fastapi")

from sinais.api.derivativos import (  # noqa: E402
    LeitorDerivativosMemoria,
    montar_derivativos,
)
from sinais.contas.modelos import Recursos  # noqa: E402
from sinais.dados.futuros import Liquidacao, MarkPrice, Metrica, OiInstantaneo  # noqa: E402

from ..contas.dubles import SO_BTC, TODOS  # noqa: E402
from .apoio import entrar, entrar_admin  # noqa: E402
from .test_rotas import SENHA, erro_de, preparar  # noqa: E402

S = 1000
M = 60_000
H = 3_600_000
AGORA = 1_795_575_600_000


def leitor_completo(agora: int = AGORA, simbolo: str = "BTCUSDT") -> LeitorDerivativosMemoria:
    lei = LeitorDerivativosMemoria()
    # Coleta viva há mais de 24 h (cobertura completa das duas janelas).
    for t in (agora - 25 * H, agora - 24 * H + 5 * S, agora - H + 5 * S):
        lei.marks.append(MarkPrice(simbolo, t, 59_000.0, 59_000.0, 0.0001, agora))
    lei.marks.append(MarkPrice(simbolo, agora - 2 * S, 60_000.0, 60_010.0, 0.0001, agora + 3 * H))
    lei.ois += [
        OiInstantaneo(simbolo, agora - 24 * H - M, 80_000.0),
        OiInstantaneo(simbolo, agora - H - M, 90_000.0),
        OiInstantaneo(simbolo, agora - 30 * S, 99_000.0),
    ]
    lei.liqs += [
        Liquidacao(simbolo, agora - 10 * M, "SELL", 60_000.0, 2.0),  # long liquidado: 120 000
        Liquidacao(simbolo, agora - 5 * H, "BUY", 61_000.0, 1.0),  # short liquidado: 61 000
    ]
    lei.metricas.append(Metrica(simbolo, agora - 5 * M, 1.0, 2.0, 1.8, 2.4, 0.9, agora - 2 * M))
    return lei


def test_blocos_completos_e_contas() -> None:
    r = asyncio.run(montar_derivativos(leitor_completo(), "BTCUSDT", AGORA))
    assert r.funding is not None
    assert r.funding.taxa == 0.0001 and r.funding.faltam_s == 3 * 3600
    assert r.funding.atualizado_ha_s == 2
    assert r.liquidacoes is not None
    assert [x.lado for x in r.liquidacoes.itens] == ["long", "short"]
    assert r.liquidacoes.h1.long_usd == 120_000.0 and r.liquidacoes.h1.short_usd == 0.0
    assert r.liquidacoes.h1.n_long == 1 and r.liquidacoes.h1.n_short == 0
    assert r.liquidacoes.h24.short_usd == 61_000.0 and r.liquidacoes.h24.n_short == 1
    assert r.open_interest is not None and r.open_interest.valor == 99_000.0
    assert r.open_interest.variacao_1h_pct == pytest.approx((99_000 / 90_000 - 1) * 100)
    assert r.open_interest.variacao_24h_pct == pytest.approx((99_000 / 80_000 - 1) * 100)
    assert r.open_interest.atualizado_ha_s == 30
    assert r.long_short is not None
    assert (r.long_short.top_posicoes, r.long_short.contas, r.long_short.taker_compra_venda) == (
        1.8,
        2.4,
        0.9,
    )


def test_sem_dados_tudo_nulo_sem_numero_inventado() -> None:
    r = asyncio.run(montar_derivativos(LeitorDerivativosMemoria(), "BTCUSDT", AGORA))
    assert r.funding is None and r.liquidacoes is None
    assert r.open_interest is None and r.long_short is None


def test_dado_defasado_vira_nulo() -> None:
    lei = leitor_completo(
        AGORA - 2 * H
    )  # tudo gravado há 2 h: coletor parado (ex.: Binance bloqueada)
    r = asyncio.run(montar_derivativos(lei, "BTCUSDT", AGORA))
    assert r.funding is None and r.liquidacoes is None
    assert r.open_interest is None and r.long_short is None


def test_blocos_defasam_de_forma_independente() -> None:
    lei = leitor_completo()
    lei.marks.clear()  # sem mark price: funding e liquidações não têm prova de frescor
    lei.metricas[0] = Metrica("BTCUSDT", AGORA - 5 * M, 1.0, 2.0, 1.8, 2.4, 0.9, AGORA - 20 * M)
    r = asyncio.run(montar_derivativos(lei, "BTCUSDT", AGORA))
    assert r.funding is None and r.liquidacoes is None and r.long_short is None
    assert r.open_interest is not None


def test_variacao_sem_amostra_comparavel_e_nula() -> None:
    lei = leitor_completo()
    lei.ois = [o for o in lei.ois if o.t > AGORA - 2 * M]  # só a amostra atual
    r = asyncio.run(montar_derivativos(lei, "BTCUSDT", AGORA))
    assert r.open_interest is not None
    assert r.open_interest.variacao_1h_pct is None and r.open_interest.variacao_24h_pct is None
    # Amostra de ~3 h atrás não serve de base para 1 h.
    lei.ois.append(OiInstantaneo("BTCUSDT", AGORA - 3 * H, 50_000.0))
    r = asyncio.run(montar_derivativos(lei, "BTCUSDT", AGORA))
    assert r.open_interest is not None and r.open_interest.variacao_1h_pct is None


def test_funding_ja_vencido_nao_fica_negativo() -> None:
    lei = leitor_completo()
    lei.marks[0] = MarkPrice("BTCUSDT", AGORA - S, 1.0, 1.0, 0.0001, AGORA - 5 * S)
    r = asyncio.run(montar_derivativos(lei, "BTCUSDT", AGORA))
    assert r.funding is not None and r.funding.faltam_s == 0


def test_nenhuma_liquidacao_com_coletor_vivo_e_lista_vazia_nao_lacuna() -> None:
    lei = leitor_completo()
    lei.liqs.clear()
    r = asyncio.run(montar_derivativos(lei, "BTCUSDT", AGORA))
    assert r.liquidacoes is not None and r.liquidacoes.itens == []
    assert r.liquidacoes.h1.long_usd == 0.0 and r.liquidacoes.h24.n_short == 0


def test_so_os_dados_do_ativo_pedido() -> None:
    lei = leitor_completo(simbolo="ETHUSDT")
    r = asyncio.run(montar_derivativos(lei, "BTCUSDT", AGORA))
    assert r.funding is None and r.liquidacoes is None
    assert r.open_interest is None and r.long_short is None


# ------------------------------------------------------------------------- REST
def _agora(app) -> int:  # type: ignore[no-untyped-def]
    return int(app.amb.relogio.agora_ms())


def _popular(app, simbolo: str = "BTCUSDT") -> None:  # type: ignore[no-untyped-def]
    lei = leitor_completo(_agora(app), simbolo)
    app.servicos.derivativos = lei


def test_exige_login() -> None:
    app = preparar(recursos=TODOS)
    r = app.cliente().get("/api/derivativos?simbolo=BTCUSDT")
    assert r.status_code == 401


def test_plano_sem_modo_avancado_recebe_403() -> None:
    app = preparar(recursos=SO_BTC)
    _popular(app)
    c = app.cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    r = c.get("/api/derivativos?simbolo=BTCUSDT")
    assert r.status_code == 403 and erro_de(r)["codigo"] == "recurso_nao_incluido"


def test_ativo_fora_do_plano_e_desconhecido() -> None:
    so_btc_avancado = Recursos(("BTCUSDT",), ("1m", "5m"), True, False)
    app = preparar(recursos=so_btc_avancado)
    _popular(app, "ETHUSDT")
    c = app.cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    r = c.get("/api/derivativos?simbolo=ETHUSDT")
    assert r.status_code == 403 and erro_de(r)["codigo"] == "ativo_nao_incluido"
    assert erro_de(c.get("/api/derivativos?simbolo=XRPUSDT"))["codigo"] == "ativo_desconhecido"


def test_plano_completo_recebe_o_contrato() -> None:
    app = preparar(recursos=TODOS)
    _popular(app)
    c = app.cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    r = c.get("/api/derivativos?simbolo=BTCUSDT")
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert set(corpo) == {
        "simbolo",
        "t",
        "funding",
        "liquidacoes",
        "open_interest",
        "long_short",
        "aviso",
    }
    assert corpo["simbolo"] == "BTCUSDT"
    assert corpo["funding"]["taxa"] == 0.0001
    assert "não é sinal" in corpo["aviso"]
    # Só o ativo pedido: o ETH não vaza para a resposta do BTC.
    eth = c.get("/api/derivativos?simbolo=ETHUSDT").json()
    assert eth["funding"] is None and eth["open_interest"] is None


def test_resposta_nao_traz_dado_de_usuario_e_e_igual_para_todos() -> None:
    app = preparar(recursos=TODOS)
    _popular(app)
    c1 = app.cliente()
    entrar(c1, "ana@exemplo.com", SENHA)
    corpo = c1.get("/api/derivativos?simbolo=BTCUSDT").text
    for proibido in ("ana@exemplo.com", "email", "usuario", "senha"):
        assert proibido not in corpo
    # Admin (outro usuário) vê o mesmo conteúdo de mercado.
    c2 = app.cliente()
    entrar_admin(app, c2)
    assert (
        c2.get("/api/derivativos?simbolo=BTCUSDT").json()
        == c1.get("/api/derivativos?simbolo=BTCUSDT").json()
    )


def test_banco_sem_dados_responde_200_com_blocos_nulos() -> None:
    app = preparar(recursos=TODOS)  # leitor padrão: vazio
    c = app.cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    r = c.get("/api/derivativos?simbolo=BTCUSDT")
    assert r.status_code == 200
    corpo = r.json()
    assert [corpo[k] for k in ("funding", "liquidacoes", "open_interest", "long_short")] == [
        None
    ] * 4


def test_dado_antigo_na_rota_vira_nulo() -> None:
    app = preparar(recursos=TODOS)
    app.servicos.derivativos = leitor_completo(_agora(app) - 3 * H)
    c = app.cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    corpo = c.get("/api/derivativos?simbolo=BTCUSDT").json()
    assert [corpo[k] for k in ("funding", "liquidacoes", "open_interest", "long_short")] == [
        None
    ] * 4


def test_totais_completos_trazem_a_cobertura_total() -> None:
    r = asyncio.run(montar_derivativos(leitor_completo(), "BTCUSDT", AGORA))
    assert r.liquidacoes is not None
    assert (r.liquidacoes.h1.janela_s, r.liquidacoes.h1.cobertura_s) == (3600, 3600)
    assert (r.liquidacoes.h24.janela_s, r.liquidacoes.h24.cobertura_s) == (86400, 86400)


def test_coleta_recente_deixa_os_totais_parciais() -> None:
    lei = leitor_completo()
    lei.marks = [m for m in lei.marks if m.t > AGORA - 40 * M]  # coleta começou há 30 min
    lei.marks.append(MarkPrice("BTCUSDT", AGORA - 30 * M, 1.0, 1.0, 0.0001, AGORA))
    r = asyncio.run(montar_derivativos(lei, "BTCUSDT", AGORA))
    assert r.liquidacoes is not None
    assert r.liquidacoes.h1.cobertura_s == 30 * 60 < r.liquidacoes.h1.janela_s
    assert r.liquidacoes.h24.cobertura_s == 30 * 60


def test_cache_por_ativo_compartilhado_entre_usuarios_e_expira() -> None:
    app = preparar(recursos=TODOS)
    chamadas: list[str] = []
    lei = leitor_completo(_agora(app))
    original = lei.mark

    async def contada(simbolo: str):  # type: ignore[no-untyped-def]
        chamadas.append(simbolo)
        return await original(simbolo)

    lei.mark = contada  # type: ignore[method-assign]
    app.servicos.derivativos = lei
    c1, c2 = app.cliente(), app.cliente()
    entrar(c1, "ana@exemplo.com", SENHA)
    entrar_admin(app, c2)
    assert c1.get("/api/derivativos?simbolo=BTCUSDT").status_code == 200
    assert c2.get("/api/derivativos?simbolo=BTCUSDT").status_code == 200
    assert chamadas == ["BTCUSDT"]  # um cálculo para dois usuários
    c1.get("/api/derivativos?simbolo=ETHUSDT")
    assert chamadas == ["BTCUSDT", "ETHUSDT"]  # ativo diferente, outra chave
    app.amb.relogio.avancar(3000)
    c1.get("/api/derivativos?simbolo=BTCUSDT")
    assert chamadas.count("BTCUSDT") == 2


def test_limite_de_pedidos_por_usuario() -> None:
    app = preparar(recursos=TODOS)
    c = app.cliente()
    entrar(c, "ana@exemplo.com", SENHA)
    codigos = [c.get("/api/derivativos?simbolo=BTCUSDT").status_code for _ in range(62)]
    assert codigos[:60] == [200] * 60
    assert codigos[60:] == [429, 429]
