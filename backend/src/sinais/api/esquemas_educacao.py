"""Esquemas das rotas de educação (``/api/aprender/*`` e ``/api/treino/*``)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from sinais.api.esquemas import Analise, CandleSaida


class _Saida(BaseModel):
    model_config = ConfigDict(frozen=True)


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


type Nivel = Literal["iniciante", "intermediario", "avancado"]


# ---------------------------------------------------------------- aprender
class ProgressoAula(_Saida):
    aula_id: str
    versao: int
    tentativas: int
    melhor_nota: float
    concluida_em: int | None


class CertificadoSaida(_Saida):
    trilha: Nivel
    codigo: str
    emitido_em: int


class Progresso(_Saida):
    aulas: list[ProgressoAula]
    certificados: list[CertificadoSaida]


class AulaResumo(_Saida):
    id: str
    titulo: str
    descricao: str
    minutos: int
    versao: int
    concluida: bool
    melhor_nota: float | None


class TrilhaSaida(_Saida):
    id: Nivel
    titulo: str
    descricao: str
    aulas: list[AulaResumo]
    concluidas: int
    certificado: CertificadoSaida | None


class Catalogo(_Saida):
    trilhas: list[TrilhaSaida]
    nota_minima: float


class FonteSaida(_Saida):
    titulo: str
    editora: str
    url: str


class PerguntaPublica(_Saida):
    pergunta: str
    alternativas: list[str]


class AulaPublica(_Saida):
    """A aula sem o gabarito do quiz."""

    id: str
    trilha: Nivel
    ordem: int
    titulo: str
    descricao: str
    versao: int
    atualizado_em: str
    minutos: int
    objetivos: list[str]
    termos: list[str]
    resumo: list[str]
    fontes: list[FonteSaida]
    corpo: str
    figuras: dict[str, dict[str, Any]]
    quiz: list[PerguntaPublica]
    anterior: str | None
    proxima: str | None
    progresso: ProgressoAula | None


class RespostaQuiz(_Entrada):
    respostas: list[int] = Field(min_length=1, max_length=20)


class CorrecaoPergunta(_Saida):
    escolhida: int
    correta: int
    acertou: bool
    explicacao: str


class ResultadoQuiz(_Saida):
    acertos: int
    total: int
    nota: float
    aprovada: bool
    correcao: list[CorrecaoPergunta]
    progresso: ProgressoAula
    certificado_novo: CertificadoSaida | None


# ------------------------------------------------------------------- treino
type TempoTreino = Literal["1m", "5m", "15m"]
type ExpiracaoTreino = Literal["5m", "15m", "30m"]
type DecisaoTreino = Literal["COMPRA", "VENDA", "NAO_OPERAR"]
type ResultadoTreino = Literal["WIN", "LOSS", "EMPATE", "SEM_DADO", "NAO_OPEROU"]


class NovaRodadaEntrada(_Entrada):
    simbolo: str = Field(min_length=1, max_length=32)
    tg: TempoTreino = "1m"


class RodadaTreino(_Saida):
    id: int
    simbolo: str
    tg: TempoTreino
    # Antes da resposta nada identifica a data: ``t`` é relativo ao corte (negativo), os preços
    # estão rebaseados (entrada = 100), o volume é relativo à média e ``vencimentos`` são
    # distâncias em ms a partir do corte.
    preco_entrada: str
    candles: list[CandleSaida]
    vencimentos: dict[ExpiracaoTreino, int]


class RespostaTreino(_Entrada):
    decisao: DecisaoTreino
    expiracao: ExpiracaoTreino


class EstatisticasTreino(_Saida):
    rodadas: int
    operadas: int
    vitorias: int
    derrotas: int
    empates: int
    sem_dado: int
    nao_operar: int
    taxa: float | None
    wilson_inf: float | None
    wilson_sup: float | None
    payout: float
    equilibrio: float
    valor_esperado: float | None
    sequencia_atual: int
    melhor_sequencia: int
    veredito: Literal["sem_dados", "amostra_pequena", "acima", "abaixo", "inconclusivo"]


class RevelacaoTreino(_Saida):
    id: int
    decisao: DecisaoTreino
    expiracao: ExpiracaoTreino
    corte_t: int
    vencimento_t: int
    preco_entrada: str
    candles: list[CandleSaida]
    preco_vencimento: str | None
    resultado: ResultadoTreino
    finais: dict[ExpiracaoTreino, str | None]
    vencimentos: dict[ExpiracaoTreino, int]
    futuro: list[CandleSaida]
    analise: Analise | None
    estatisticas: EstatisticasTreino
