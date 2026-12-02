"""Correções da revisão independente do PR #21 (cada teste falhou antes da correção)."""

import asyncio
from dataclasses import replace
from decimal import Decimal

import pytest

from sinais.contas.servico import ErroConta
from sinais.core.dominio import Direcao, Expiracao
from sinais.core.tempo import RelogioFixo
from sinais.diario.estatisticas import resumir
from sinais.diario.importacao import (
    LIMITE_LINHAS,
    Mapeamento,
    ler_payout,
    ler_resultado,
    previa,
)
from sinais.diario.modelos import Preferencias
from sinais.diario.repositorio import RepositorioDiarioMemoria
from sinais.diario.servico import COTA_PRINTS, EntradaManual, ServicoDiario
from sinais.operacoes.liquidacao import ResultadoOperacao

from .apoio import SEG_12H, op

R = ResultadoOperacao
A, B = 1, 2
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
MAPA = Mapeamento(
    colunas={"horario": 0, "ativo": 1, "direcao": 2, "valor": 3, "expiracao": 4, "preco_entrada": 5}
)


async def _payout(c: str, s: str, e: Expiracao) -> float | None:
    return 0.88


def servico(
    agora: int = SEG_12H + 10_000, limite: int = 1000
) -> tuple[ServicoDiario, RelogioFixo, RepositorioDiarioMemoria]:
    repo = RepositorioDiarioMemoria()
    rel = RelogioFixo(agora)
    contagem: dict[str, int] = {}

    async def limitar(chave: str, janela_s: int) -> int:
        contagem[chave] = contagem.get(chave, 0) + 1
        return contagem[chave]

    s = ServicoDiario(
        repo, rel, {"BTCUSDT": Decimal("43120.5")}.get, _payout, limitar=limitar,
        limite_prints_hora=limite,
    )  # fmt: skip
    return s, rel, repo


def erro(coro: object) -> ErroConta:
    with pytest.raises(ErroConta) as e:
        asyncio.run(coro)  # type: ignore[arg-type]
    return e.value


# ------------------------------------------------------------------ #2 e #3: edição
def test_2_mudar_a_operacao_liquidada_pela_binance_limpa_o_resultado() -> None:
    s, _, repo = servico()
    o = asyncio.run(s.entrei(A, "BTCUSDT", Direcao.VENDA, Expiracao.M1))
    asyncio.run(repo.liquidar(o.id, Decimal("1"), Decimal("2"), R.LOSS))
    e = asyncio.run(s.editar(A, o.id, {"direcao": Direcao.COMPRA}))
    assert (e.resultado, e.resultado_fonte, e.preco_final, e.preco_entrada_binance) == (
        None, None, None, None,
    )  # fmt: skip
    # resultado manual não é apagado por mudar a corretora
    m = asyncio.run(s.editar(A, o.id, {"resultado": R.WIN}))
    assert m.resultado_fonte == "manual"
    m2 = asyncio.run(s.editar(A, o.id, {"corretora": "polarium"}))
    assert m2.resultado is R.WIN and m2.resultado_fonte == "manual"


def test_3_depois_de_5_min_trava_so_o_que_o_servidor_registrou() -> None:
    s, rel, _ = servico()
    o = asyncio.run(s.entrei(A, "BTCUSDT", Direcao.VENDA, Expiracao.M1))
    rel.avancar(5 * 60_000 + 1)
    e = asyncio.run(s.editar(A, o.id, {"resultado": R.WIN, "nota": "corrigido", "setup": "x"}))
    assert e.resultado is R.WIN and e.nota == "corrigido"
    for campo, valor in [
        ("direcao", Direcao.COMPRA), ("entrada_t", SEG_12H), ("expiracao", Expiracao.M5),
        ("simbolo", "ETHUSDT"), ("preco_entrada", Decimal("1")),
    ]:  # fmt: skip
        assert erro(s.editar(A, o.id, {campo: valor})).codigo == "edicao_encerrada", campo


# ------------------------------------------------------------------ #4: célula ruim
@pytest.mark.parametrize(
    "linha",
    [
        "30/11/2026 11:00\tBTC\tcompra\t1e999999\t5m\t1",  # Decimal que estoura quantize
        "30/11/2026 11:00\tBTC\tcompra\t10\t" + "9" * 5000 + "\t1",  # int() além do limite
        "01/01/0001 00:00\tBTC\tcompra\t10\t5m\t1",  # antes de 1970
        "30/11/2026 11:00\tBTC\tcompra\t2.000.000,00\t5m\t1",  # acima de R$ 1 milhão
        "30/11/2026 11:00\tBTC\tcompra\t10\t5m\t" + "9" * 40,  # preço absurdo
        "30/11/2026 11:00\tBTC\tcompra\t" + "1" * 30 + "\t5m\t1",  # dígitos demais
        "30/11/2026 11:00\tBTC\tcompra\t10\t5m\t-5",  # preço negativo
    ],
)
def test_4_celula_ruim_vira_erro_da_linha_e_nunca_excecao(linha: str) -> None:
    [li] = previa(linha, MAPA, [])
    assert not li.valida and li.erros


def test_4_importacao_grava_o_lote_numa_transacao() -> None:
    s, _, repo = servico()
    chamadas: list[int] = []
    original = repo.inserir_lote_exclusivo

    async def espiao(uid, preparar):  # type: ignore[no-untyped-def]
        chamadas.append(uid)
        return await original(uid, preparar)

    repo.inserir_lote_exclusivo = espiao  # type: ignore[method-assign]
    texto = "30/11/2026 11:00\tBTC\tcompra\t10\t5m\n30/11/2026 11:01\tBTC\tcompra\t10\t5m"
    m = Mapeamento(colunas={"horario": 0, "ativo": 1, "direcao": 2, "valor": 3, "expiracao": 4})
    r = asyncio.run(s.importar(A, "exnova", texto, m, print_id=None))
    assert r.importadas == 2 and chamadas == [A]


# ------------------------------------------------------- #5: toque + importação
def test_5_mesma_operacao_do_toque_vira_possivel_duplicada() -> None:
    existente = replace(op(0, None, t=SEG_12H + 3000), direcao=Direcao.COMPRA, valor_centavos=999)
    m = Mapeamento(colunas={"horario": 0, "ativo": 1, "direcao": 2, "valor": 3, "expiracao": 4})
    [li] = previa("30/11/2026 12:00:00\tBTC\tcompra\t10\t5m", m, [existente])
    assert li.possivel_duplicada and not li.duplicada and not li.valida
    [li2] = previa("30/11/2026 12:00:09\tBTC\tcompra\t10\t5m", m, [existente])
    assert not li2.possivel_duplicada and li2.valida  # 6 s de diferença
    [li3] = previa("30/11/2026 12:00:00\tBTC\tcompra\t10\t1m", m, [existente])
    assert not li3.possivel_duplicada  # outra expiração


def test_5_possivel_duplicada_so_entra_se_o_usuario_confirmar_e_importacoes_simultaneas() -> None:
    s, _, repo = servico()
    asyncio.run(
        s.criar(
            A,
            EntradaManual(
                "BTCUSDT", Direcao.COMPRA, Expiracao.M5, "exnova", SEG_12H + 2000, 999, 0.86
            ),
        )  # fmt: skip
    )
    m = Mapeamento(colunas={"horario": 0, "ativo": 1, "direcao": 2, "valor": 3, "expiracao": 4})
    texto = "30/11/2026 12:00:00\tBTC\tcompra\t10\t5m\n30/11/2026 11:00:00\tBTC\tcompra\t10\t5m"
    assert asyncio.run(s.importar(A, "exnova", texto, m, None)).importadas == 1
    assert asyncio.run(s.importar(A, "exnova", texto, m, None, confirmar=[1])).importadas == 1
    assert len(asyncio.run(repo.listar(A))) == 3

    async def duas() -> list[int]:
        texto2 = "29/11/2026 10:00:00\tBTC\tvenda\t10\t5m"
        r = await asyncio.gather(
            s.importar(B, "exnova", texto2, m, None), s.importar(B, "exnova", texto2, m, None)
        )
        return sorted(x.importadas for x in r)

    assert asyncio.run(duas()) == [0, 1]


# ------------------------------------------------------------------ #6: prints
def test_6_cota_e_limite_de_prints_e_tipo_declarado() -> None:
    s, _, _ = servico(limite=3)
    for _ in range(3):
        asyncio.run(s.salvar_print(A, PNG, "image/png"))
    assert erro(s.salvar_print(A, PNG, "image/png")).codigo == "muitas_tentativas"
    s2, _, repo2 = servico()
    assert erro(s2.salvar_print(A, PNG, "image/jpeg")).codigo == "print_invalido"
    assert COTA_PRINTS == (200, 200 * 1024 * 1024)
    asyncio.run(repo2.salvar_print(A, "image/png", b"x" * 10, SEG_12H))
    s2._cota = (1, 10**9)
    assert erro(s2.salvar_print(A, PNG, "image/png")).codigo == "cota_prints"


def test_6_apagar_print_operacao_leva_o_print_orfao_e_gc() -> None:
    s, rel, repo = servico()
    p = asyncio.run(s.salvar_print(A, PNG, "image/png"))
    o = asyncio.run(
        s.criar(
            A,
            EntradaManual(
                "BTCUSDT",
                Direcao.COMPRA,
                Expiracao.M5,
                "exnova",
                SEG_12H,
                1000,
                0.86,
                print_id=p.id,
            ),
        )  # fmt: skip
    )
    asyncio.run(s.apagar(A, o.id))
    assert asyncio.run(repo.obter_print(A, p.id)) is None
    p2 = asyncio.run(s.salvar_print(A, PNG, "image/png"))
    assert erro(s.apagar_print(B, p2.id)).status == 404
    asyncio.run(s.apagar_print(A, p2.id))
    assert asyncio.run(repo.listar_prints(A)) == []
    orfao = asyncio.run(s.salvar_print(A, PNG, "image/png"))
    rel.avancar(23 * 3_600_000)
    assert asyncio.run(repo.apagar_prints_orfaos(rel.agora_ms() - 24 * 3_600_000)) == 0
    rel.avancar(2 * 3_600_000)
    assert asyncio.run(repo.apagar_prints_orfaos(rel.agora_ms() - 24 * 3_600_000)) == 1
    assert asyncio.run(repo.obter_print(A, orfao.id)) is None


# ------------------------------------------------- #9: resultado numérico ambíguo
def test_9_resultado_numerico_exige_o_tipo_da_coluna() -> None:
    assert ler_resultado("0", None, 1000) is None  # nunca EMPATE sem saber o tipo
    assert ler_resultado("Ganho", None, 1000) is R.WIN
    assert ler_resultado("0", "lucro_liquido", 1000) is R.EMPATE
    assert ler_resultado("8,60", "lucro_liquido", 1000) is R.WIN
    assert ler_resultado("-10", "lucro_liquido", 1000) is R.LOSS
    assert ler_resultado("0", "retorno_bruto", 1000) is R.LOSS
    assert ler_resultado("10,00", "retorno_bruto", 1000) is R.EMPATE
    assert ler_resultado("18,60", "retorno_bruto", 1000) is R.WIN
    m = Mapeamento(colunas={"horario": 0, "ativo": 1, "direcao": 2, "valor": 3, "resultado": 4},
                   expiracao_padrao="5m")  # fmt: skip
    [li] = previa("30/11/2026 11:00\tBTC\tcompra\t10\t0", m, [])
    assert not li.valida and any("lucro líquido ou retorno bruto" in x for x in li.erros)
    m2 = replace(m, resultado_tipo="retorno_bruto")
    [li] = previa("30/11/2026 11:00\tBTC\tcompra\t10\t0", m2, [])
    assert li.valida and li.dados and li.dados.resultado is R.LOSS


# --------------------------------------------------------------------- menores
def test_payout_acima_de_1_e_percentual_e_fora_da_faixa_e_invalido() -> None:
    assert ler_payout("86") == pytest.approx(0.86)
    assert ler_payout("86%") == pytest.approx(0.86)
    assert ler_payout("0,87") == pytest.approx(0.87)
    assert ler_payout("2") is None  # 2% não é payout de opção binária
    assert ler_payout("150") is None


def test_linhas_alem_do_limite_contam_e_linhas_em_branco_antes_do_cabecalho() -> None:
    m = Mapeamento(colunas={"horario": 0, "ativo": 1, "direcao": 2, "valor": 3},
                   expiracao_padrao="5m", cabecalho=True)  # fmt: skip
    texto = "\n\n  \nData\tAtivo\tDir\tValor\n30/11/2026 11:00\tBTC\tcompra\t10\n"
    [li] = previa(texto, m, [])
    assert li.valida and li.numero == 5
    muitas = "\n".join(f"30/11/2026 11:{i % 60:02d}\tBTC\tcompra\t{i + 1}" for i in range(2100))
    s, _, _ = servico()
    r = asyncio.run(s.importar(A, "exnova", muitas, replace(m, cabecalho=False), None))
    assert r.importadas == LIMITE_LINHAS and r.ignoradas == 100


def test_equilibrio_ponderado_pelo_valor() -> None:
    ops = [op(0, R.WIN, valor=9000, payout=0.9), op(1, R.LOSS, valor=1000, payout=0.5)]
    r = resumir(ops)
    assert r.payout_medio == pytest.approx((9000 * 0.9 + 1000 * 0.5) / 10_000)


def test_agregado_esconde_o_total_com_menos_de_5_usuarios() -> None:
    s, _, repo = servico()
    asyncio.run(repo.salvar_preferencias(A, Preferencias(consentimento_dados=True)))
    ag = asyncio.run(s.agregado_admin())
    assert ag.usuarios_consentidos is None
