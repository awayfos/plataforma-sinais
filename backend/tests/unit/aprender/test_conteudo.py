"""Validação do conteúdo real dos cursos (o CI barra aula sem fonte, quiz inválido etc.)."""

import json
from pathlib import Path

import pytest

from sinais.aprender.conteudo import (
    PASTA_PADRAO,
    ErroConteudo,
    Figura,
    carregar_catalogo,
    corrigir,
    ler_aula,
)

from .apoio import cabecalho, catalogo_teste, escrever_aula

# Módulos pedidos para a área de cursos (um por aula).
AULAS_OBRIGATORIAS = {
    "opcao-binaria-e-payout",
    "leitura-de-candles",
    "padroes-de-candle",
    "suporte-e-resistencia",
    "expiracao-e-janela-de-compra",
    "gestao-de-risco-e-banca",
    "painel-e-tabela-de-sinais",
    "estrutura-de-mercado",
    "tendencia-e-forca",
    "volume-e-pressao",
    "indicadores",
    "psicologia-e-disciplina",
    "diario-e-modo-sombra",
    "price-action-e-falsos-rompimentos",
    "divergencias",
    "validacao-e-sinais-falsos",
}
# Termos do glossário do frontend (ícone "aprenda"): cada um aponta para uma aula.
TERMOS_GLOSSARIO = {
    "tendencia", "adx", "suporte", "resistencia", "distancia_atr", "estrutura",
    "volume_relativo", "pressao_compradora", "impulso", "desaceleracao", "lateral", "rsi",
    "macd", "estocastico", "bollinger", "atr", "ema", "vwap", "probabilidade", "amostra",
    "janela", "tolerancia", "invalidacao", "aguardar", "apertado", "payout", "expiracao",
}  # fmt: skip


@pytest.fixture(scope="module")
def catalogo():  # type: ignore[no-untyped-def]
    return carregar_catalogo()


def test_todas_as_aulas_pedidas_existem_nas_tres_trilhas(catalogo) -> None:  # type: ignore[no-untyped-def]
    assert set(catalogo.aulas) == AULAS_OBRIGATORIAS
    assert [t.id for t in catalogo.trilhas] == ["iniciante", "intermediario", "avancado"]
    assert all(len(t.aulas) >= 4 for t in catalogo.trilhas)


def test_cada_aula_tem_fontes_quiz_resumo_e_erros_comuns(catalogo) -> None:  # type: ignore[no-untyped-def]
    for aula in catalogo.aulas.values():
        cab = aula.cabecalho
        assert len(cab.fontes) >= 3, aula.id
        assert all(f.url.startswith("https://") for f in cab.fontes)
        assert 4 <= len(cab.quiz) <= 8, aula.id
        for p in cab.quiz:
            assert 0 <= p.correta < len(p.alternativas)
        assert "## Erros comuns" in aula.corpo
        assert len(aula.corpo.split()) >= 600, (aula.id, len(aula.corpo.split()))
        # O gabarito corrige 100% e respostas erradas não passam.
        assert corrigir(aula, [p.correta for p in cab.quiz]).nota == 1.0
        erradas = [(p.correta + 1) % len(p.alternativas) for p in cab.quiz]
        assert corrigir(aula, erradas).acertos == 0


def test_gabarito_nao_e_sempre_a_mesma_letra(catalogo) -> None:  # type: ignore[no-untyped-def]
    posicoes = [p.correta for a in catalogo.aulas.values() for p in a.cabecalho.quiz]
    contagem = {i: posicoes.count(i) for i in set(posicoes)}
    assert len(contagem) >= 3 and max(contagem.values()) < 0.5 * len(posicoes), contagem


def test_todo_termo_do_glossario_tem_uma_aula(catalogo) -> None:  # type: ignore[no-untyped-def]
    termos = [t for a in catalogo.aulas.values() for t in a.cabecalho.termos]
    assert set(termos) == TERMOS_GLOSSARIO
    assert len(termos) == len(set(termos)), "termo em mais de uma aula"


def test_figuras_usadas_existem_e_nao_ha_figura_orfa(catalogo) -> None:  # type: ignore[no-untyped-def]
    usadas = {f for a in catalogo.aulas.values() for f in a.figuras}
    assert usadas == set(catalogo.figuras)
    assert len(usadas) >= 12


def test_figuras_reais_identificam_a_fonte_e_as_didaticas_sao_ilustrativas(catalogo) -> None:  # type: ignore[no-untyped-def]
    for fig in catalogo.figuras.values():
        if fig.origem != "ilustrativo":
            assert fig.origem.fonte == "Binance" and fig.origem.simbolo.endswith("USDT")


def test_mapa_do_glossario_no_frontend_bate_com_o_conteudo(catalogo) -> None:  # type: ignore[no-untyped-def]
    mapa = Path(__file__).resolve().parents[4] / "frontend" / "src" / "lib" / "glossarioAulas.json"
    esperado = {t: a.id for a in catalogo.aulas.values() for t in a.cabecalho.termos}
    assert json.loads(mapa.read_text("utf-8")) == esperado


# ------------------------------------------------------------- erros de formato
def test_cabecalho_ausente_ou_invalido() -> None:
    with pytest.raises(ErroConteudo, match="cabeçalho"):
        ler_aula("## sem cabeçalho", "x.md")
    with pytest.raises(ErroConteudo, match="fechamento"):
        ler_aula("---\n{}", "x.md")
    with pytest.raises(ErroConteudo, match="inválido"):
        ler_aula("---\n{}\n---\ncorpo", "x.md")


def test_aula_sem_fontes_ou_com_gabarito_fora_das_alternativas(tmp_path: Path) -> None:
    catalogo_teste(tmp_path)
    cab = cabecalho("a1", "iniciante", 1)
    cab["fontes"] = cab["fontes"][:1]  # type: ignore[index]
    escrever_aula(tmp_path, cab)
    with pytest.raises(ErroConteudo, match="fontes"):
        carregar_catalogo(tmp_path)
    cab = cabecalho("a1", "iniciante", 1)
    cab["quiz"][0]["correta"] = 7  # type: ignore[index]
    escrever_aula(tmp_path, cab)
    with pytest.raises(ErroConteudo, match="alternativa correta"):
        carregar_catalogo(tmp_path)


def test_aula_sem_erros_comuns_ou_com_figura_inexistente(tmp_path: Path) -> None:
    catalogo_teste(tmp_path)
    cab = cabecalho("a1", "iniciante", 1)
    escrever_aula(tmp_path, cab, "## Texto\n\n" + "x " * 400)
    with pytest.raises(ErroConteudo, match="Erros comuns"):
        carregar_catalogo(tmp_path)
    escrever_aula(
        tmp_path, cab, "## Texto\n\n" + "x " * 400 + "\n[[figura:nao-ha]]\n## Erros comuns\n"
    )
    with pytest.raises(ErroConteudo, match="figuras inexistentes"):
        carregar_catalogo(tmp_path)


def test_trilhas_e_aulas_precisam_bater(tmp_path: Path) -> None:
    catalogo_teste(tmp_path)
    escrever_aula(tmp_path, cabecalho("extra", "avancado", 2))
    with pytest.raises(ErroConteudo, match="não bate"):
        carregar_catalogo(tmp_path)


def test_figura_incoerente_e_anotacao_fora_do_grafico() -> None:
    base = {
        "id": "f",
        "titulo": "Fig",
        "legenda": "Legenda longa o bastante",
        "origem": "ilustrativo",
    }
    with pytest.raises(ValueError, match="incoerente"):
        Figura.model_validate({**base, "candles": [[10, 9, 8, 9, 1], [9, 10, 8, 9, 1]]})
    with pytest.raises(ValueError, match="fora do gráfico"):
        Figura.model_validate(
            {
                **base,
                "candles": [[10, 11, 9, 10, 1], [10, 11, 9, 10, 1]],
                "anotacoes": [{"tipo": "seta", "i": 5, "direcao": "cima"}],
            }
        )
    with pytest.raises(ValueError, match="painel"):
        Figura.model_validate(
            {
                **base,
                "candles": [[10, 11, 9, 10, 1], [10, 11, 9, 10, 1]],
                "anotacoes": [{"tipo": "linha", "preco": 70, "painel": "rsi"}],
            }
        )


def test_pasta_padrao_e_do_pacote() -> None:
    assert PASTA_PADRAO.name == "conteudo" and (PASTA_PADRAO / "trilhas.json").exists()


def test_figuras_sao_reproduziveis_pelo_gerador(tmp_path: Path) -> None:
    from sinais.aprender.gerar_figuras import gerar

    for arq in gerar(tmp_path):
        no_repo = PASTA_PADRAO / "figuras" / arq.name
        assert arq.read_text("utf-8") == no_repo.read_text("utf-8"), arq.name
