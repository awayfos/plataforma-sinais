"""Esquemas do "Mente da IA" (admin) e dos alertas do usuário. Ver ``docs/api/contrato-v1.md``."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class _Saida(BaseModel):
    model_config = ConfigDict(frozen=True)


class AlertaSaida(_Saida):
    id: str
    simbolo: str
    tipo: str
    parametros: dict[str, Any]
    ativo: bool
    criado_em: int
    disparado_em: int | None


class RazaoIA(_Saida):
    id: str
    texto: str
    sinal: int
    forca: float
    peso: float | None = None
    contribuicao: float | None = None


class PensamentoIA(_Saida):
    t: int
    simbolo: str
    decisao: str
    direcao: int
    pontuacao: float
    limiar: float
    pesos_versao: int
    contexto: str
    razoes: list[RazaoIA]
    texto: str


class OperacaoIASaida(_Saida):
    id: str
    simbolo: str
    direcao: int
    expiracao: str
    decisao_t: int
    entrada_t: int
    vencimento_t: int
    preco_referencia: str
    preco_entrada_tick: str | None
    resultado: str | None
    preco_final: str | None
    pontuacao: float
    p_prevista: float
    pesos_versao: int
    razoes: list[RazaoIA]
    texto: str


class LinhaRazaoIA(_Saida):
    razao: str
    n: int
    wins: int
    taxa: float | None


class LinhaCombinacaoIA(_Saida):
    razoes: list[str]
    n: int
    wins: int
    taxa: float | None


class EstatisticasIA(_Saida):
    """Prequencial: cada operação foi pontuada pelos pesos de antes dela (fora da amostra)."""

    n: int
    wins: int
    taxa: float | None
    wilson_inf: float | None
    wilson_sup: float | None
    equilibrio: float
    brier: float | None
    abertas: int
    empates: int
    por_razao: list[LinhaRazaoIA]
    por_combinacao: list[LinhaCombinacaoIA]
    aviso: str


class PesosIA(_Saida):
    versao: int
    criado_em: int
    motivo: str
    limiar: float
    valores: dict[str, float]
    n: dict[str, int]
