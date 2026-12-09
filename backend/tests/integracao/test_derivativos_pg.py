"""Leitor de derivativos no PostgreSQL real: o que o coletor grava volta como a API espera."""

import asyncio

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("alembic")

from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

from sinais.api.derivativos import montar_derivativos  # noqa: E402
from sinais.dados.futuros import Liquidacao, MarkPrice, Metrica, OiInstantaneo  # noqa: E402
from sinais.persistencia.leitor_derivativos_pg import LeitorDerivativosPg  # noqa: E402
from sinais.persistencia.repositorio_futuros_pg import RepositorioFuturosPg  # noqa: E402

from .banco import migrar  # noqa: E402
from .conftest import exigir_db  # noqa: E402

pytestmark = pytest.mark.integracao
AGORA = 1_795_575_600_000
S = 1000
M = 60_000
H = 3_600_000


def test_leitor_pg_monta_o_mesmo_resultado_do_dubles() -> None:
    url = migrar(exigir_db())

    async def caso() -> None:
        engine = create_async_engine(url)
        async with engine.begin() as conn:
            for t in ("mark", "liquidacoes", "oi", "metricas"):
                await conn.execute(text(f"TRUNCATE futuros_{t}"))
        repo = RepositorioFuturosPg(engine)
        await repo.inserir(
            "mark", [MarkPrice("BTCUSDT", AGORA - S, 60_000.0, 60_010.0, 0.0001, AGORA + 3 * H)]
        )
        await repo.inserir(
            "mark", [MarkPrice("ETHUSDT", AGORA - S, 3_000.0, 3_001.0, -0.0002, AGORA + 3 * H)]
        )
        await repo.inserir(
            "liquidacoes",
            [
                Liquidacao("BTCUSDT", AGORA - 10 * M, "SELL", 60_000.0, 2.0),
                Liquidacao("BTCUSDT", AGORA - 10 * M, "SELL", 60_000.0, 2.0),  # igual, mesmo ms
                Liquidacao("BTCUSDT", AGORA - 5 * H, "BUY", 61_000.0, 1.0),
                Liquidacao("ETHUSDT", AGORA - M, "BUY", 3_000.0, 10.0),
            ],
        )
        await repo.inserir(
            "oi",
            [
                OiInstantaneo("BTCUSDT", AGORA - H - M, 90_000.0),
                OiInstantaneo("BTCUSDT", AGORA - 30 * S, 99_000.0),
            ],
        )
        await repo.inserir(
            "metricas", [Metrica("BTCUSDT", AGORA - 5 * M, 1.0, 2.0, 1.8, 2.4, 0.9, AGORA - 2 * M)]
        )
        r = await montar_derivativos(LeitorDerivativosPg(engine), "BTCUSDT", AGORA)
        assert r.funding is not None and r.funding.taxa == pytest.approx(0.0001)
        assert r.funding.faltam_s == 3 * 3600
        assert r.liquidacoes is not None
        assert [x.lado for x in r.liquidacoes.itens] == ["long", "long", "short"]
        assert r.liquidacoes.h1.long_usd == pytest.approx(240_000.0)
        assert r.liquidacoes.h1.n_long == 2 and r.liquidacoes.h1.n_short == 0
        # A coleta só tem 1 s de mark price: os totais são parciais.
        assert r.liquidacoes.h1.cobertura_s == 1 and r.liquidacoes.h24.cobertura_s == 1
        assert r.liquidacoes.h24.short_usd == pytest.approx(61_000.0)
        assert r.open_interest is not None
        assert r.open_interest.variacao_1h_pct == pytest.approx((99_000 / 90_000 - 1) * 100)
        assert r.open_interest.variacao_24h_pct is None
        assert r.long_short is not None and r.long_short.contas == pytest.approx(2.4)
        # O outro ativo não aparece no BTC.
        eth = await montar_derivativos(LeitorDerivativosPg(engine), "ETHUSDT", AGORA)
        assert eth.funding is not None and eth.funding.taxa == pytest.approx(-0.0002)
        assert eth.open_interest is None and eth.long_short is None
        await engine.dispose()

    asyncio.run(caso())
