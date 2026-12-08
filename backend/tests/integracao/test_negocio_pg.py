"""Negócio contra o PostgreSQL real: cadastro, Pix aprovado/estornado (idempotente) e LGPD."""

import asyncio
import json

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("alembic")

from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

from sinais.contas.modelos import NovoPlano, StatusUsuario  # noqa: E402
from sinais.negocio.cadastro import ServicoCadastro  # noqa: E402
from sinais.negocio.email import EnviadorMemoria  # noqa: E402
from sinais.negocio.lgpd import ServicoLgpd  # noqa: E402
from sinais.negocio.metricas import calcular_metricas  # noqa: E402
from sinais.negocio.modelos import StatusPagamento  # noqa: E402
from sinais.negocio.pagamentos import ServicoPagamentos  # noqa: E402
from sinais.persistencia.repositorio_contas_pg import RepositorioContasPg  # noqa: E402
from sinais.persistencia.repositorio_negocio_pg import RepositorioNegocioPg  # noqa: E402

from ..unit.contas.dubles import T0, TODOS, D, admin, ambiente, codigo_totp  # noqa: E402
from ..unit.negocio.apoio import URL, token_do_email  # noqa: E402
from ..unit.negocio.test_pagamentos import SEGREDO, MpFalso, assinar  # noqa: E402
from .banco import limpar_contas, migrar  # noqa: E402
from .conftest import exigir_db  # noqa: E402

pytestmark = pytest.mark.integracao


def test_fluxo_de_negocio_no_postgres() -> None:
    url = migrar(exigir_db())

    async def caso() -> None:
        engine = create_async_engine(url)
        await limpar_contas(engine)
        amb = ambiente(repo=RepositorioContasPg(engine))
        repo = RepositorioNegocioPg(engine)
        email = EnviadorMemoria()
        cad = ServicoCadastro(repo, amb.servico, email, amb.contador, URL)
        mp = MpFalso()
        pag = ServicoPagamentos(repo, amb.servico, cad, mp, URL, SEGREDO)
        plano = await amb.repo.criar_plano(NovoPlano("Mensal", 30, 4990, TODOS, True))

        await cad.cadastrar(
            "pg@exemplo.com", "Cliente PG", "senha-forte-123", True, "1.1.1.1", "ua"
        )
        u = await amb.repo.usuario_por_email("pg@exemplo.com")
        assert u is not None and not await cad.verificado(u.id)
        await cad.verificar(token_do_email(email.enviadas[0].texto, "/verificar-email"))
        assert await cad.verificado(u.id)

        r = await amb.servico.login("pg@exemplo.com", "senha-forte-123", None, "1.1.1.1", "ua")
        ctx = await amb.servico.autenticar(r.token)
        p = await pag.checkout(ctx, plano.id)
        assert (await pag.checkout(ctx, plano.id)).id == p.id
        mp.mudar("1000", "approved")
        # Duas notificações em paralelo: só uma assinatura.
        await asyncio.gather(
            pag.webhook("payment", "1000", assinar("1000", "a"), "a"),
            pag.webhook("payment", "1000", assinar("1000", "b"), "b"),
        )
        assert len(await repo.assinaturas_do_usuario(u.id)) == 1
        atual = await amb.repo.assinatura_atual(u.id, T0)
        assert atual is not None and atual.fim == T0 + 30 * D and atual.origem == "pix"

        mp.mudar("1000", "refunded")
        await pag.webhook("payment", "1000", assinar("1000", "c"), "c")
        p2 = await repo.pagamento(p.id)
        assert p2 is not None and p2.status is StatusPagamento.ESTORNADO
        atual = await amb.repo.assinatura_atual(u.id, T0)
        assert atual is not None and atual.fim <= T0 + 1
        estados = [e.status for e in await repo.eventos(p.id)]
        assert estados == ["pendente", "aprovado", "estornado"]

        m = calcular_metricas(
            T0,
            30,
            await amb.repo.listar_usuarios(None, None),
            await repo.listar_cadastros(),
            await repo.todas_assinaturas(),
            await amb.repo.listar_planos(),
            await repo.listar_pagamentos(),
        )
        assert m.novos_cadastros == 1 and m.pagamentos_por_status["estornado"]["n"] == 1

        await admin(amb)
        r = await amb.servico.login(
            "admin@exemplo.com", "senha-admin-123", codigo_totp(T0), "9.9.9.9", "ua"
        )
        adm = await amb.servico.autenticar(r.token)
        lgpd = ServicoLgpd(repo, amb.repo, amb.relogio)
        dados = await lgpd.exportar(adm, u.id)
        assert dados["usuario"]["email"] == "pg@exemplo.com"
        assert "senha_hash" not in json.dumps(dados)
        await lgpd.anonimizar(adm, u.id)
        anon = await amb.repo.usuario_por_id(u.id)
        assert anon is not None and anon.status is StatusUsuario.DESATIVADO
        assert anon.email.endswith("@anonimizado.invalid")
        assert all(a.ip == "0.0.0.0" for a in await amb.repo.listar_acessos(u.id, 50))  # noqa: S104
        [pg] = await repo.pagamentos_do_usuario(u.id)
        assert pg.qr_code is None and pg.valor_centavos == 4990
        await limpar_contas(engine)
        await engine.dispose()

    asyncio.run(caso())
