"""Modo sombra: visível só para o admin; /api/sinais segue AGUARDAR sem estratégia aprovada."""

import asyncio
from decimal import Decimal

import pytest

pytest.importorskip("fastapi")

from sinais.core.dominio import Direcao, Expiracao  # noqa: E402
from sinais.operacoes.liquidacao import ResultadoOperacao  # noqa: E402
from sinais.operacoes.modelos import PUBLICO, SOMBRA, Modo, NovoSinal  # noqa: E402

from ..contas.dubles import T0, admin, cliente  # noqa: E402
from .apoio import App, csrf, entrar, entrar_admin, montar  # noqa: E402

M = 60_000


def gravar(app: App, modo: Modo, i: int = 0, estrategia: str = "situacao:S1:topo") -> str:
    """SIMULAÇÃO DE TESTE: sinal gravado direto no repositório."""
    d = T0 - 60 * M + i * M
    s = asyncio.run(
        app.sinais.inserir(
            NovoSinal(
                estrategia,
                "BTCUSDT",
                Direcao.VENDA,
                Expiracao.M15,
                d,
                d + 5 * M,
                Decimal("43120.55"),
                Decimal("12.5"),
                T0 + 30 * M,
                modo,
            )  # fmt: skip
        )
    )
    assert s is not None
    return s.id


def preparar() -> tuple[App, object, object]:
    app = montar()
    asyncio.run(cliente(app.amb))
    asyncio.run(admin(app.amb))
    c = app.cliente()
    assert entrar(c, "ana@exemplo.com", "senha-forte-123").status_code == 200
    adm = app.cliente()
    entrar_admin(app, adm)
    return app, c, adm


def test_sombra_nunca_chega_ao_cliente() -> None:
    app, c, adm = preparar()
    gravar(app, SOMBRA)
    sinais = c.get("/api/sinais?simbolo=BTCUSDT").json()  # type: ignore[attr-defined]
    assert {s["direcao"] for s in sinais} == {"AGUARDAR"}
    assert c.get("/api/sinais/area").json() == []  # type: ignore[attr-defined]
    assert c.get("/api/sinais/historico").json() == []  # type: ignore[attr-defined]
    assert c.get("/api/publico/estatisticas").json() == []  # type: ignore[attr-defined]
    assert c.get("/api/admin/sombra/sinais").status_code == 403  # type: ignore[attr-defined]
    [s] = adm.get("/api/admin/sombra/sinais").json()  # type: ignore[attr-defined]
    assert s["modo"] == "sombra" and s["direcao"] == "VENDA" and s["expiracao"] == "15m"
    assert s["preco_referencia"] == "43120.55" and s["tolerancia"] == "12.5"


def test_publico_vira_venda_na_tabela_e_na_area_com_resultado() -> None:
    app, c, adm = preparar()
    sid = gravar(app, PUBLICO, estrategia="modelo_v2:v1")
    linhas = {s["expiracao"]: s for s in c.get("/api/sinais?simbolo=BTCUSDT").json()}  # type: ignore[attr-defined]
    assert linhas["15m"]["direcao"] == "VENDA" and linhas["15m"]["preco_referencia"] == "43120.55"
    assert linhas["15m"]["janela_ate"] == T0 - 55 * M and linhas["1m"]["direcao"] == "AGUARDAR"
    asyncio.run(app.sinais.liquidar(sid, Decimal("43120"), Decimal("43000"),
                                    ResultadoOperacao.WIN, T0 + 31 * M))  # fmt: skip
    [a] = c.get("/api/sinais/area?simbolo=BTCUSDT").json()  # type: ignore[attr-defined]
    assert a["resultado"] == "WIN" and a["preco_final"] == "43000"
    [h] = c.get("/api/sinais/historico").json()  # type: ignore[attr-defined]
    assert h["resultado"] == "WIN" and h["vencimento_t"] == T0 + 30 * M
    [e] = c.get("/api/publico/estatisticas").json()  # type: ignore[attr-defined]
    assert (e["n"], e["taxa"], e["expiracao"]) == (1, 1.0, "15m")
    [r] = adm.get("/api/admin/sombra/resumo").json()  # type: ignore[attr-defined]
    assert r["win"] == 1 and r["modo"] == "publico" and r["ligada"] is True
    assert r["p_estrela"] == pytest.approx(1 / 1.85)


def test_alertas_e_payout_da_polarium() -> None:
    app, c, adm = preparar()
    asyncio.run(app.sinais.alertar(T0, "aviso", "x", "BTCUSDT", Expiracao.M1, "cuidado"))
    [a] = adm.get("/api/admin/alertas").json()  # type: ignore[attr-defined]
    assert a["mensagem"] == "cuidado" and a["expiracao"] == "1m"
    corpo = [{"simbolo": "BTCUSDT", "expiracao": "5m", "payout": 0.9}]
    r = adm.put("/api/admin/corretoras/polarium/payout", json=corpo, headers=csrf(adm))  # type: ignore[attr-defined]
    assert r.status_code == 200 and r.json() == corpo
    assert adm.get("/api/admin/corretoras/polarium/payout").json() == corpo  # type: ignore[attr-defined]
    assert adm.get("/api/admin/corretoras/exnova/payout").json() == []  # type: ignore[attr-defined]
    assert adm.get("/api/admin/corretoras/iq/payout").status_code == 422  # type: ignore[attr-defined]
