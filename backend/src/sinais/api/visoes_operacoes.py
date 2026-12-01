"""Conversões do domínio (sinais ao vivo, diário) para os esquemas da API."""

from __future__ import annotations

from dataclasses import asdict
from decimal import Decimal
from typing import Any

from sinais.api import esquemas as e
from sinais.api import esquemas_operacoes as eo
from sinais.core.dominio import EXPIRACAO_POR_ROTULO, ROTULOS_EXPIRACAO, Direcao, Expiracao
from sinais.dados.modelos import decimal_texto
from sinais.diario import estatisticas as est
from sinais.diario.importacao import LinhaPrevia
from sinais.diario.modelos import EDICAO_TOQUE_MS, Operacao, Preferencias, Print
from sinais.diario.risco import EstadoRisco
from sinais.operacoes.liquidacao import ResultadoOperacao
from sinais.operacoes.modelos import Alerta, SinalRegistrado
from sinais.operacoes.resumo import LinhaResumo

DIRECAO_ROTULO = {Direcao.COMPRA: "COMPRA", Direcao.VENDA: "VENDA"}
DIRECAO_DE_ROTULO = {"COMPRA": Direcao.COMPRA, "VENDA": Direcao.VENDA}


def _dec(d: Decimal | None) -> str | None:
    return None if d is None else decimal_texto(d)


def _r(r: ResultadoOperacao | None) -> Any:
    return None if r is None else r.value


def rotulo(x: Expiracao) -> Any:
    return ROTULOS_EXPIRACAO[x]


def expiracao_de(r: str) -> Expiracao:
    return EXPIRACAO_POR_ROTULO[r]


def sinal_ao_vivo(s: SinalRegistrado) -> eo.SinalAoVivo:
    return eo.SinalAoVivo(
        id=s.id, estrategia=s.estrategia, simbolo=s.simbolo, expiracao=rotulo(s.expiracao),
        direcao=DIRECAO_ROTULO[s.direcao],  # type: ignore[arg-type]
        modo=s.modo, decisao_t=s.decisao_t, janela_ate=s.janela_ate,
        preco_referencia=decimal_texto(s.preco_referencia), tolerancia=_dec(s.tolerancia),
        vencimento_t=s.vencimento_t, entrada_t=s.entrada_t,
        preco_entrada=_dec(s.preco_entrada), preco_final=_dec(s.preco_final),
        resultado=_r(s.resultado), liquidado_em=s.liquidado_em,
    )  # fmt: skip


def sinal_historico(s: SinalRegistrado) -> e.SinalHistorico:
    return e.SinalHistorico(
        id=s.id, simbolo=s.simbolo, expiracao=rotulo(s.expiracao),
        direcao=DIRECAO_ROTULO[s.direcao],  # type: ignore[arg-type]
        gerado_em=s.decisao_t, preco_referencia=decimal_texto(s.preco_referencia),
        resultado=_r(s.resultado),
        apertado=None, estrategia=s.estrategia, janela_ate=s.janela_ate,
        vencimento_t=s.vencimento_t, preco_entrada=_dec(s.preco_entrada),
        preco_final=_dec(s.preco_final),
    )  # fmt: skip


def resumo_sombra(r: LinhaResumo, ligada: bool) -> eo.LinhaResumoSombra:
    return eo.LinhaResumoSombra(**asdict(r), ligada=ligada)


def alerta_saida(a: Alerta) -> eo.AlertaAdmin:
    return eo.AlertaAdmin(
        id=a.id, t=a.t, nivel=a.nivel, estrategia=a.estrategia, simbolo=a.simbolo,
        expiracao=rotulo(a.expiracao), mensagem=a.mensagem,
    )  # fmt: skip


def operacao_saida(o: Operacao) -> eo.Operacao:
    return eo.Operacao(
        id=o.id, simbolo=o.simbolo, direcao=DIRECAO_ROTULO[o.direcao],  # type: ignore[arg-type]
        expiracao=rotulo(o.expiracao), corretora=o.corretora,  # type: ignore[arg-type]
        entrada_t=o.entrada_t, vencimento_t=o.vencimento_t, preco_entrada=_dec(o.preco_entrada),
        valor_centavos=o.valor_centavos, payout=o.payout, origem=o.origem, nota=o.nota,
        setup=o.setup, sinal_id=o.sinal_id, print_id=o.print_id,
        resultado=_r(o.resultado),
        resultado_fonte=o.resultado_fonte, preco_entrada_binance=_dec(o.preco_entrada_binance),
        preco_final=_dec(o.preco_final), lucro_centavos=o.lucro_centavos, criado_em=o.criado_em,
        editavel_ate=o.criado_em + EDICAO_TOQUE_MS if o.origem == "toque" else None,
    )  # fmt: skip


def resumo_diario(r: est.Resumo) -> eo.ResumoDiario:
    return eo.ResumoDiario.model_validate(asdict(r))


def relatorio_saida(r: est.RelatorioSemanal) -> eo.RelatorioSemanal:
    return eo.RelatorioSemanal(
        inicio=r.inicio, fim=r.fim, resumo=resumo_diario(r.resumo),
        anterior=resumo_diario(r.anterior),
    )  # fmt: skip


def risco_saida(r: EstadoRisco) -> eo.EstadoRisco:
    return eo.EstadoRisco.model_validate(asdict(r))


def preferencias_saida(p: Preferencias) -> eo.Preferencias:
    return eo.Preferencias.model_validate(asdict(p))


def previa_saida(linhas: list[LinhaPrevia], excedentes: int = 0) -> eo.Previa:
    saida = []
    for li in linhas:
        d = li.dados
        dados = None
        if d is not None:
            dados = eo.OperacaoImportada(
                simbolo=d.simbolo, direcao=DIRECAO_ROTULO[d.direcao],  # type: ignore[arg-type]
                expiracao=rotulo(d.expiracao), entrada_t=d.entrada_t,
                valor_centavos=d.valor_centavos,
                resultado=_r(d.resultado),
                payout=d.payout, preco_entrada=_dec(d.preco_entrada),
            )  # fmt: skip
        saida.append(
            eo.LinhaPrevia(
                numero=li.numero,
                colunas=li.colunas[:20],
                valida=li.valida,
                erros=li.erros,
                duplicada=li.duplicada,
                possivel_duplicada=li.possivel_duplicada,
                dados=dados,
            )  # fmt: skip
        )
    return eo.Previa(
        linhas=saida,
        validas=sum(1 for li in linhas if li.valida),
        invalidas=sum(
            1 for li in linhas if not li.valida and not li.duplicada and not li.possivel_duplicada
        ),
        duplicadas=sum(1 for li in linhas if li.duplicada),
        possiveis_duplicadas=sum(1 for li in linhas if li.possivel_duplicada),
        excedentes=excedentes,
    )


def print_saida(p: Print) -> eo.Print:
    return eo.Print(id=p.id, tipo=p.tipo, tamanho=p.tamanho, criado_em=p.criado_em)  # type: ignore[arg-type]
