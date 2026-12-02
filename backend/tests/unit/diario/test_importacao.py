from pathlib import Path

import pytest

from sinais.core.dominio import Direcao, Expiracao
from sinais.diario.importacao import (
    PARSERS,
    Mapeamento,
    dividir_linha,
    ler_direcao,
    ler_expiracao,
    ler_horario,
    ler_resultado,
    ler_valor_centavos,
    previa,
)
from sinais.operacoes.liquidacao import ResultadoOperacao

from .apoio import SEG_12H, op

FIXTURES = Path(__file__).parent / "fixtures"
R = ResultadoOperacao
MAP = Mapeamento(
    colunas={"horario": 0, "ativo": 1, "direcao": 2, "valor": 3, "expiracao": 4, "resultado": 5},
    cabecalho=True,
    resultado_tipo="lucro_liquido",
)


def test_dividir_por_tab_ponto_e_virgula_ou_dois_espacos() -> None:
    assert dividir_linha("a\tb\t c ") == ["a", "b", "c"]
    assert dividir_linha("a;b;c") == ["a", "b", "c"]
    assert dividir_linha("30/11/2026 12:00  BTC  Compra") == ["30/11/2026 12:00", "BTC", "Compra"]


@pytest.mark.parametrize(
    ("texto", "centavos"),
    [
        ("R$ 10,00", 1000),
        ("$10.50", 1050),
        ("10", 1000),
        ("1.234,56", 123456),
        ("1,234.56", 123456),
    ],
)
def test_valor(texto: str, centavos: int) -> None:
    assert ler_valor_centavos(texto) == centavos


def test_horario_em_brasilia_e_formatos() -> None:
    assert ler_horario("30/11/2026 12:00:00") == SEG_12H
    assert ler_horario("2026-11-30 12:00") == SEG_12H
    assert ler_horario("30.11.2026 12:00:00") == SEG_12H
    assert ler_horario("31/11/2026 12:00") is None


def test_direcao_expiracao_e_resultado() -> None:
    assert ler_direcao("CALL") is Direcao.COMPRA and ler_direcao("Baixa") is Direcao.VENDA
    assert ler_direcao("lado") is None
    assert ler_expiracao("5 min") is Expiracao.M5 and ler_expiracao("00:15:00") is Expiracao.M15
    assert ler_expiracao("M1") is Expiracao.M1 and ler_expiracao("1 h") is Expiracao.H1
    assert ler_expiracao("7 min") is None
    assert ler_resultado("+8,60", "lucro_liquido") is R.WIN
    assert ler_resultado("-10", "lucro_liquido") is R.LOSS
    assert ler_resultado("0", "lucro_liquido") is R.EMPATE and ler_resultado("Ganho") is R.WIN
    assert ler_resultado("devolvido") is R.EMPATE and ler_resultado("?") is None


def test_previa_valida_cada_linha_e_marca_duplicados() -> None:
    texto = (FIXTURES / "generico_tab.txt").read_text()
    existentes = [op(0, t=SEG_12H + 10 * 60_000)]  # 12:10 Brasília, mas BTC compra 10,00
    linhas = previa(texto, MAP, existentes)
    assert [li.numero for li in linhas] == [2, 3, 4, 6, 7]
    a, b, c, d, e = linhas
    assert a.valida and a.dados is not None and a.dados.simbolo == "BTCUSDT"
    assert a.dados.entrada_t == SEG_12H + 5000 and a.dados.resultado is R.WIN
    assert a.dados.valor_centavos == 1000 and a.dados.expiracao is Expiracao.M5
    assert (
        b.valida and b.dados and b.dados.direcao is Direcao.VENDA and b.dados.simbolo == "ETHUSDT"
    )
    assert not c.valida and any("ativo" in x.lower() for x in c.erros)
    assert not d.valida and len(d.erros) >= 4
    assert e.duplicada and not e.valida  # repetida dentro do próprio texto
    # a mesma do diário já salvo também é duplicada
    dup = previa(
        "30/11/2026 12:10:00\tBTCUSDT\tcompra\t10\t5m\t+1", MAP.sem_cabecalho(), existentes
    )
    assert dup[0].duplicada


def test_previa_sem_coluna_obrigatoria_no_mapeamento_e_expiracao_padrao() -> None:
    with pytest.raises(ValueError, match="horario"):
        Mapeamento(colunas={"ativo": 0, "direcao": 1, "valor": 2})
    m = Mapeamento(colunas={"horario": 0, "ativo": 1, "direcao": 2, "valor": 3},
                   expiracao_padrao="15m")  # fmt: skip
    [li] = previa("30/11/2026 12:00\tBTCUSDT\tvenda\t5", m, [])
    assert (
        li.valida
        and li.dados
        and li.dados.expiracao is Expiracao.M15
        and li.dados.resultado is None
    )
    [li] = previa("30/11/2026 12:00\tBTCUSDT\tvenda", m, [])
    assert not li.valida and any("coluna" in x for x in li.erros)


def test_parsers_por_corretora() -> None:
    assert set(PARSERS) == {"generico", "exnova", "polarium"}


@pytest.mark.skip(reason="TODO(exnova): aguardando amostra real do histórico da Exnova")
def test_formato_exato_da_exnova() -> None:  # pragma: no cover
    texto = (FIXTURES / "exnova_historico.txt").read_text()
    assert previa(texto, PARSERS["exnova"].mapeamento_padrao(), [])  # type: ignore[arg-type]
