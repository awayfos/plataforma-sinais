"""Painel "Situação agora": eventos dos detectores → itens descritivos com histórico."""

import json
import re
from typing import Any

import pytest

from sinais.situacoes.ao_vivo import (
    ROTULO_HISTORICO,
    carregar_historico,
    situacoes_agora,
)
from sinais.situacoes.eventos import evento, quadro_eventos

M = 60_000
T = 1_795_575_600_000


def _quadro(*linhas: dict[str, Any]) -> Any:
    return quadro_eventos(list(linhas))


def test_historico_commitado_tem_as_quarenta_chaves_da_camada_a() -> None:
    h = carregar_historico()
    assert len(h) == 40
    eth = h[("ETHUSDT", "S1", "topo")]
    assert (eth.n, eth.taxa) == (941, 0.5462)
    assert eth.wilson_inf < eth.taxa < eth.wilson_sup
    assert eth.rotulo == ROTULO_HISTORICO == "Histórico fora da amostra — não validado"
    assert eth.expiracao == "15m"
    for x in h.values():
        assert 0 < x.wilson_inf < x.taxa < x.wilson_sup < 1


def test_so_as_situacoes_dos_ultimos_15_minutos_e_a_mais_nova_primeiro() -> None:
    ev = _quadro(
        evento(T - 20 * M, "S2", "S2", "topo", nivel=100.0),
        evento(T - 10 * M, "S1", "S1", "topo", nivel=101.5),
        evento(T, "S8", "S8", "fundo", nivel=99.0),
    )
    r = situacoes_agora("ETHUSDT", T, ev)
    assert [i.variacao for i in r.itens] == ["S8", "S1"]
    assert [i.ha_min for i in r.itens] == [0, 10]
    assert r.t == T and r.simbolo == "ETHUSDT"


def test_direcao_e_descritiva_nunca_compra_ou_venda() -> None:
    ev = _quadro(evento(T, "S1", "S1", "topo", nivel=101.5), evento(T, "S8", "S8", "fundo"))
    r = situacoes_agora("ETHUSDT", T, ev)
    assert {i.aponta_para for i in r.itens} == {"baixa", "alta"}
    assert not re.search(r"compra|venda|comprar|vender", r.model_dump_json(), re.I)
    assert r.aviso == "Descritivo — não é sinal"


def test_fundamento_so_usa_numeros_do_evento() -> None:
    ev = _quadro(evento(T, "S6a", "S6", "topo", nivel=47429.54, ordem_toque=3.0))
    (i,) = situacoes_agora("BTCUSDT", T, ev).itens
    assert "47.429,54" in i.fundamento and "3" in i.fundamento
    numeros = re.findall(r"\d[\d.]*(?:,\d+)?", re.sub(r"\bS6a\b|\b4 h\b|\b15m\b", "", i.fundamento))
    assert set(numeros) <= {"47.429,54", "3"}


@pytest.mark.parametrize("variacao", ["S1", "S2", "S3", "S3b", "S4", "S5", "S6", "S6a", "S7", "S8"])
@pytest.mark.parametrize("espelho", ["topo", "fundo"])
def test_toda_variacao_tem_nome_e_fundamento(variacao: str, espelho: str) -> None:
    situacao = variacao.rstrip("ab") if variacao != "S3b" else "S3"
    situacao = {"S6a": "S6"}.get(variacao, situacao)
    ev = _quadro(evento(T, variacao, situacao, espelho))
    (i,) = situacoes_agora("ETHUSDT", T, ev).itens
    assert i.nome and i.fundamento and i.fundamento[0].isupper()


def test_historico_anexado_por_ativo_variacao_e_espelho_ou_nulo() -> None:
    ev = _quadro(evento(T, "S1", "S1", "topo"))
    (com,) = situacoes_agora("ETHUSDT", T, ev).itens
    assert com.historico is not None and com.historico.n == 941
    (sem,) = situacoes_agora("XRPUSDT", T, ev).itens
    assert sem.historico is None


def test_conflito_e_confluencia_aparecem() -> None:
    ev = _quadro(
        evento(T, "S1", "S1", "topo", confluencias=1),
        evento(T, "S8", "S8", "fundo"),
    )
    ev["conflito"] = True
    r = situacoes_agora("ETHUSDT", T, ev)
    assert all(i.conflito for i in r.itens)
    assert json.loads(r.model_dump_json())["itens"][0]["historico"] is not None


def test_sem_eventos_lista_vazia() -> None:
    assert situacoes_agora("ETHUSDT", T, quadro_eventos([])).itens == []
