"""Serviço do diário com dublês em memória (preço ao vivo simulado só para teste)."""

import asyncio
from decimal import Decimal

import pytest

from sinais.contas.servico import ErroConta
from sinais.core.dominio import Direcao, Expiracao
from sinais.core.tempo import RelogioFixo
from sinais.diario.importacao import Mapeamento
from sinais.diario.modelos import Preferencias
from sinais.diario.repositorio import RepositorioDiarioMemoria
from sinais.diario.servico import EntradaManual, LiquidadorDiario, ServicoDiario
from sinais.operacoes.liquidacao import ResultadoOperacao
from sinais.persistencia.memoria import RepositorioCandlesMemoria

from ..operacoes.apoio import S, vela
from .apoio import SEG_12H

R = ResultadoOperacao
A, B = 1, 2
PRECOS = {"BTCUSDT": Decimal("43120.5")}


async def _payout(corretora: str, simbolo: str, e: Expiracao) -> float | None:
    return 0.88 if corretora == "exnova" else None


def servico(
    agora: int = SEG_12H + 10 * S,
) -> tuple[ServicoDiario, RelogioFixo, RepositorioDiarioMemoria]:  # noqa: E501
    repo = RepositorioDiarioMemoria()
    rel = RelogioFixo(agora)
    return ServicoDiario(repo, rel, PRECOS.get, _payout), rel, repo


def erro(coro: object) -> ErroConta:
    with pytest.raises(ErroConta) as e:
        asyncio.run(coro)  # type: ignore[arg-type]
    return e.value


def test_entrei_registra_com_relogio_do_servidor_preco_ao_vivo_e_padroes() -> None:
    s, rel, repo = servico()
    asyncio.run(repo.salvar_preferencias(A, Preferencias(banca_centavos=100_000, risco_pct=2)))
    o = asyncio.run(s.entrei(A, "BTCUSDT", Direcao.VENDA, Expiracao.M1, sinal_id="abc"))
    assert o.entrada_t == rel.agora_ms() and o.preco_entrada == Decimal("43120.5")
    assert o.vencimento_t == SEG_12H + 60_000  # 12:00:10 → vence 12:01:00 (Exnova)
    assert (o.corretora, o.payout, o.valor_centavos) == ("exnova", 0.88, 2000)
    assert o.origem == "toque" and o.sinal_id == "abc" and o.resultado is None


def test_entrei_sem_preco_ao_vivo_nao_grava() -> None:
    s, _, repo = servico()
    assert erro(s.entrei(A, "ETHUSDT", Direcao.COMPRA, Expiracao.M5)).codigo == "preco_indisponivel"
    assert asyncio.run(repo.listar(A)) == []


def test_toque_editavel_por_5_minutos() -> None:
    s, rel, _ = servico()
    o = asyncio.run(s.entrei(A, "BTCUSDT", Direcao.VENDA, Expiracao.M1))
    e = asyncio.run(s.editar(A, o.id, {"direcao": Direcao.COMPRA, "expiracao": Expiracao.M5}))
    assert e.direcao is Direcao.COMPRA and e.vencimento_t == SEG_12H + 5 * 60_000
    rel.avancar(5 * 60_000 + 1)
    assert erro(s.editar(A, o.id, {"direcao": Direcao.VENDA})).codigo == "edicao_encerrada"
    assert asyncio.run(s.editar(A, o.id, {"nota": "x"})).nota == "x"


def test_outro_usuario_recebe_404() -> None:
    s, _, _ = servico()
    o = asyncio.run(s.entrei(A, "BTCUSDT", Direcao.VENDA, Expiracao.M1))
    assert erro(s.editar(B, o.id, {"nota": "x"})).status == 404
    assert erro(s.apagar(B, o.id)).status == 404
    assert erro(s.obter_print(B, 1)).status == 404


def test_manual_valida_e_resultado_manual() -> None:
    s, _, _ = servico()
    base = EntradaManual(simbolo="BTCUSDT", direcao=Direcao.COMPRA, expiracao=Expiracao.M5,
                         corretora="polarium", entrada_t=SEG_12H, valor_centavos=1000,
                         payout=0.9, resultado=R.WIN)  # fmt: skip
    o = asyncio.run(s.criar(A, base))
    assert o.origem == "manual" and o.resultado_fonte == "manual" and o.corretora == "polarium"
    from dataclasses import replace

    assert erro(s.criar(A, replace(base, simbolo="DOGE"))).codigo == "ativo_desconhecido"
    assert erro(s.criar(A, replace(base, corretora="iq"))).codigo == "corretora_invalida"
    assert erro(s.criar(A, replace(base, entrada_t=SEG_12H + 3_600_000))).codigo == "validacao"
    # manual continua editável depois de 5 min; tirar o resultado volta para o automático
    e = asyncio.run(s.editar(A, o.id, {"resultado": None}))
    assert e.resultado is None and e.resultado_fonte is None


def test_liquidacao_pela_binance() -> None:
    s, rel, repo = servico()
    o = asyncio.run(s.entrei(A, "BTCUSDT", Direcao.VENDA, Expiracao.M1))
    candles = RepositorioCandlesMemoria()
    asyncio.run(candles.inserir([vela(o.entrada_t - S, "100"), vela(o.vencimento_t - S, "99")]))
    liq = LiquidadorDiario(repo, candles, rel)
    assert asyncio.run(liq.rodar_uma_vez()) == 0
    rel.definir(o.vencimento_t + 3000)
    assert asyncio.run(liq.rodar_uma_vez()) == 1
    x = asyncio.run(repo.obter(A, o.id))
    assert x and x.resultado is R.WIN and x.resultado_fonte == "binance"
    assert x.preco_entrada_binance == Decimal("100") and x.preco_final == Decimal("99")


def test_importar_revalida_no_servidor_e_salva_mapeamento() -> None:
    s, _, repo = servico()
    m = Mapeamento(colunas={"horario": 0, "ativo": 1, "direcao": 2, "valor": 3},
                   expiracao_padrao="5m")  # fmt: skip
    texto = "30/11/2026 11:00\tBTC\tcompra\t10\n30/11/2026 11:00\tBTC\tcompra\t10\nruim\n"
    linhas = asyncio.run(s.previa(A, "exnova", texto, m))
    assert [li.valida for li in linhas] == [True, False, False]
    assert asyncio.run(repo.preferencias(A)).mapeamentos["exnova"]["colunas"]["horario"] == 0
    r = asyncio.run(s.importar(A, "exnova", texto, m, print_id=None))
    assert (r.importadas, r.ignoradas) == (1, 2)
    [o] = asyncio.run(repo.listar(A))
    assert o.origem == "importado" and o.payout == 0.88 and o.vencimento_t > o.entrada_t
    # importar de novo: tudo duplicado
    assert asyncio.run(s.importar(A, "exnova", texto, m, print_id=None)).importadas == 0
    assert asyncio.run(repo.listar(B)) == []


def test_preferencias_consentimento_registra_o_instante() -> None:
    s, rel, _ = servico()
    p = asyncio.run(s.salvar_preferencias(A, Preferencias(consentimento_dados=True)))
    assert p.consentimento_em == rel.agora_ms()
    p2 = asyncio.run(s.salvar_preferencias(A, Preferencias(consentimento_dados=False)))
    assert p2.consentimento_em is None
    assert erro(s.salvar_preferencias(A, Preferencias(risco_pct=50))).codigo == "validacao"


def test_agregado_do_admin_so_de_quem_consentiu_e_com_5_usuarios() -> None:
    s, _, repo = servico()
    for uid in range(1, 7):
        asyncio.run(repo.salvar_preferencias(uid, Preferencias(consentimento_dados=uid <= 5)))
        asyncio.run(s.criar(uid, EntradaManual("BTCUSDT", Direcao.COMPRA, Expiracao.M5, "exnova",
                                                SEG_12H, 1000, 0.86, R.WIN)))  # fmt: skip
    asyncio.run(s.criar(1, EntradaManual("ETHUSDT", Direcao.COMPRA, Expiracao.M1, "exnova",
                                          SEG_12H, 1000, 0.86, R.LOSS)))  # fmt: skip
    ag = asyncio.run(s.agregado_admin())
    assert ag.usuarios_consentidos == 5
    assert [(g.simbolo, g.expiracao, g.usuarios, g.win) for g in ag.grupos] == [
        ("BTCUSDT", "5m", 5, 5)
    ]
    assert ag.ocultos == 1
