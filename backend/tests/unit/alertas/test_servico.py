import asyncio
from collections import Counter
from typing import Any

import pytest
from pydantic import ValidationError

from sinais.alertas.repositorio import RepositorioAlertasMemoria
from sinais.alertas.servico import (
    MAX_ATIVOS,
    MAX_CRIACOES_POR_HORA,
    MAX_DISPAROS_POR_HORA,
    NovoAlerta,
    ServicoAlertas,
)
from sinais.contas.servico import ErroConta


def servico() -> ServicoAlertas:
    contagem: Counter[str] = Counter()

    async def limitar(chave: str, janela_s: int) -> int:
        contagem[chave] += 1
        return contagem[chave]

    return ServicoAlertas(RepositorioAlertasMemoria(), limitar, lambda: 1_000)


def novo(**kw: Any) -> NovoAlerta:
    base: dict[str, Any] = {
        "simbolo": "BTCUSDT",
        "tipo": "preco",
        "parametros": {"nivel": 47000.0, "sentido": "acima"},
    }
    base.update(kw)
    return NovoAlerta.model_validate(base)


def test_cria_lista_remove_e_marca_disparado() -> None:
    async def caso() -> None:
        s = servico()
        a = await s.criar(7, novo())
        assert a.ativo and a.disparado_em is None and a.criado_em == 1_000
        assert [x.id for x in await s.listar(7)] == [a.id]
        d = await s.marcar_disparado(7, a.id)
        assert d.disparado_em == 1_000 and not d.ativo  # alerta de preço dispara uma vez
        await s.remover(7, a.id)
        assert await s.listar(7) == []

    asyncio.run(caso())


def test_isolamento_por_usuario() -> None:
    async def caso() -> None:
        s = servico()
        a = await s.criar(1, novo())
        assert await s.listar(2) == []
        for operacao in (s.remover, s.marcar_disparado):
            with pytest.raises(ErroConta) as e:
                await operacao(2, a.id)
            assert e.value.status == 404
        assert len(await s.listar(1)) == 1  # nada mudou para o dono

    asyncio.run(caso())


def test_limite_de_alertas_ativos_e_taxa_de_criacao() -> None:
    async def caso() -> None:
        s = servico()
        for i in range(MAX_ATIVOS):
            await s.criar(1, novo(parametros={"nivel": 100.0 + i, "sentido": "acima"}))
        with pytest.raises(ErroConta) as e:
            await s.criar(1, novo())
        assert e.value.status == 409 and e.value.codigo == "limite_alertas"
        t = servico()
        with pytest.raises(ErroConta) as e2:
            for _ in range(MAX_CRIACOES_POR_HORA + 1):
                a = await t.criar(2, novo())
                await t.remover(2, a.id)
        assert e2.value.status == 429

    asyncio.run(caso())


@pytest.mark.parametrize(
    "corpo",
    [
        {"simbolo": "BTCUSDT", "tipo": "preco", "parametros": {"nivel": -1, "sentido": "acima"}},
        {"simbolo": "BTCUSDT", "tipo": "preco", "parametros": {"nivel": 1, "sentido": "lado"}},
        {"simbolo": "BTCUSDT", "tipo": "regiao", "parametros": {"margem_atr": 9}},
        {"simbolo": "BTCUSDT", "tipo": "situacao", "parametros": {"variacao": "S99"}},
        {"simbolo": "BTCUSDT", "tipo": "rompimento", "parametros": {"x": 1}},
        {"simbolo": "BTCUSDT", "tipo": "outro", "parametros": {}},
    ],
)
def test_parametros_invalidos_sao_recusados(corpo: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        NovoAlerta.model_validate(corpo)


def test_alertas_de_situacao_regiao_e_rompimento_repetem() -> None:
    async def caso() -> None:
        s = servico()
        a = await s.criar(1, novo(tipo="rompimento", parametros={}))
        d = await s.marcar_disparado(1, a.id)
        assert d.disparado_em == 1_000 and d.ativo  # continua valendo

    asyncio.run(caso())


def test_disparado_tem_limite_de_taxa() -> None:
    async def caso() -> None:
        s = servico()
        a = await s.criar(1, novo(tipo="rompimento", parametros={}))
        with pytest.raises(ErroConta) as e:
            for _ in range(MAX_DISPAROS_POR_HORA + 1):
                await s.marcar_disparado(1, a.id)
        assert e.value.status == 429

    asyncio.run(caso())
