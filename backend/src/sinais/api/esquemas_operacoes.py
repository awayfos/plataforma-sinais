"""Esquemas dos acréscimos ao contrato v1: sinais ao vivo (área de sinais e modo sombra) e
diário de operações. Só Pydantic, sem FastAPI."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from sinais.api.esquemas import ExpiracaoRotulo

type DirecaoOperacao = Literal["COMPRA", "VENDA"]
type ResultadoRotulo = Literal["WIN", "LOSS", "EMPATE", "SEM_DADO"]
type ResultadoSinal = Literal[
    "WIN", "LOSS", "EMPATE", "SEM_DADO", "FORA_DA_JANELA", "FORA_DA_TOLERANCIA"
]
ID_MAXIMO = 2**63 - 1
type CorretoraRotulo = Literal["exnova", "polarium"]


class _Saida(BaseModel):
    model_config = ConfigDict(frozen=True)


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ----------------------------------------------------------- sinais ao vivo
class SinalAoVivo(_Saida):
    id: str
    estrategia: str
    simbolo: str
    expiracao: ExpiracaoRotulo
    direcao: DirecaoOperacao
    modo: Literal["sombra", "publico"]
    decisao_t: int
    janela_ate: int
    preco_referencia: str
    tolerancia: str | None
    vencimento_t: int
    entrada_t: int  # entrada simulada (decisão + 2..10 s) usada na liquidação
    preco_entrada: str | None
    preco_final: str | None
    resultado: ResultadoSinal | None
    liquidado_em: int | None


class LinhaResumoSombra(_Saida):
    estrategia: str
    simbolo: str
    expiracao: ExpiracaoRotulo
    modo: Literal["sombra", "publico"]
    n: int
    win: int
    loss: int
    empate: int
    sem_dado: int
    fora_da_janela: int
    fora_da_tolerancia: int
    pendentes: int
    taxa: float | None
    wilson_inf: float | None
    wilson_sup: float | None
    n_100: int
    taxa_100: float | None
    wilson_inf_100: float | None
    wilson_sup_100: float | None
    p_estrela: float
    ligada: bool


class AlertaAdmin(_Saida):
    id: int
    t: int
    nivel: Literal["aviso", "desligamento"]
    estrategia: str
    simbolo: str
    expiracao: ExpiracaoRotulo
    mensagem: str


class GrupoAgregado(_Saida):
    simbolo: str
    expiracao: ExpiracaoRotulo
    usuarios: int
    n: int
    win: int
    loss: int
    taxa: float | None
    wilson_inf: float | None
    wilson_sup: float | None


class AgregadoDiario(_Saida):
    usuarios_consentidos: int | None  # null com menos de 5
    minimo_usuarios: int
    grupos: list[GrupoAgregado]
    ocultos: int


# ------------------------------------------------------------------ diário
class Operacao(_Saida):
    id: int
    simbolo: str
    direcao: DirecaoOperacao
    expiracao: ExpiracaoRotulo
    corretora: CorretoraRotulo
    entrada_t: int
    vencimento_t: int
    preco_entrada: str | None
    valor_centavos: int
    payout: float
    origem: Literal["toque", "manual", "importado"]
    nota: str
    setup: str
    sinal_id: str | None
    print_id: int | None
    resultado: ResultadoRotulo | None
    resultado_fonte: Literal["binance", "manual"] | None
    preco_entrada_binance: str | None
    preco_final: str | None
    lucro_centavos: int
    criado_em: int
    editavel_ate: int | None  # toque: criado_em + 5 min; manual/importado: null (sempre)


class EntreiEntrada(_Entrada):
    simbolo: str = Field(min_length=1, max_length=32)
    direcao: DirecaoOperacao
    expiracao: ExpiracaoRotulo
    sinal_id: str | None = Field(default=None, max_length=36)


class Rearme(_Entrada):
    estrategia: str = Field(min_length=1, max_length=80)
    simbolo: str = Field(min_length=1, max_length=32)
    expiracao: ExpiracaoRotulo


class OperacaoEntrada(_Entrada):
    simbolo: str = Field(min_length=1, max_length=32)
    direcao: DirecaoOperacao
    expiracao: ExpiracaoRotulo
    corretora: CorretoraRotulo
    entrada_t: int = Field(ge=0)
    valor_centavos: int = Field(ge=0)
    payout: float = Field(gt=0, le=1)
    preco_entrada: str | None = Field(default=None, max_length=40, pattern=r"^\d+(\.\d+)?$")
    resultado: ResultadoRotulo | None = None
    nota: str = Field(default="", max_length=500)
    setup: str = Field(default="", max_length=60)
    print_id: int | None = Field(default=None, ge=1, le=ID_MAXIMO)
    sinal_id: str | None = Field(default=None, max_length=36)


class OperacaoEdicao(_Entrada):
    """Só os campos enviados mudam. ``resultado: null`` devolve à liquidação automática."""

    simbolo: str | None = Field(default=None, min_length=1, max_length=32)
    direcao: DirecaoOperacao | None = None
    expiracao: ExpiracaoRotulo | None = None
    corretora: CorretoraRotulo | None = None
    entrada_t: int | None = Field(default=None, ge=0)
    valor_centavos: int | None = Field(default=None, ge=0)
    payout: float | None = Field(default=None, gt=0, le=1)
    preco_entrada: str | None = Field(default=None, max_length=40, pattern=r"^\d+(\.\d+)?$")
    resultado: ResultadoRotulo | None = None
    nota: str | None = Field(default=None, max_length=500)
    setup: str | None = Field(default=None, max_length=60)
    print_id: int | None = Field(default=None, ge=1, le=ID_MAXIMO)


class Grupo(_Saida):
    chave: str
    n: int
    win: int
    loss: int
    taxa: float | None
    wilson_inf: float | None
    wilson_sup: float | None
    lucro_centavos: int


class ResumoDiario(_Saida):
    n: int
    win: int
    loss: int
    empate: int
    sem_dado: int
    pendentes: int
    taxa: float | None
    wilson_inf: float | None
    wilson_sup: float | None
    lucro_centavos: int
    apostado_centavos: int
    payout_medio: float | None
    equilibrio: float | None
    acima_do_equilibrio: bool | None
    maior_seq_win: int
    maior_seq_loss: int
    seq_atual: int
    por_expiracao: list[Grupo]
    por_hora: list[Grupo]
    por_dia_semana: list[Grupo]
    por_setup: list[Grupo]


class RelatorioSemanal(_Saida):
    inicio: int
    fim: int
    resumo: ResumoDiario
    anterior: ResumoDiario


class EstadoRisco(_Saida):
    dia_inicio: int
    operacoes_dia: int
    resultado_dia_centavos: int
    perdas_seguidas: int
    stop_perda_atingido: bool
    stop_ganho_atingido: bool
    pare_por_hoje: bool
    mensagens: list[str]


class MapeamentoColunas(_Entrada):
    colunas: dict[str, int] = Field(max_length=8)
    cabecalho: bool = False
    expiracao_padrao: ExpiracaoRotulo | None = None
    # Coluna de resultado numérica: lucro líquido ou retorno bruto (sem isso, só palavras).
    resultado_tipo: Literal["lucro_liquido", "retorno_bruto"] | None = None


class Preferencias(_Saida):
    corretora: CorretoraRotulo
    payout: float | None
    valor_centavos: int | None
    banca_centavos: int | None
    risco_pct: float
    stop_perda_centavos: int | None
    stop_ganho_centavos: int | None
    max_perdas_seguidas: int
    consentimento_dados: bool
    consentimento_em: int | None
    mapeamentos: dict[str, Any]


class PreferenciasEntrada(_Entrada):
    corretora: CorretoraRotulo = "exnova"
    payout: float | None = Field(default=None, gt=0, le=1)
    valor_centavos: int | None = Field(default=None, ge=0)
    banca_centavos: int | None = Field(default=None, ge=0)
    risco_pct: float = Field(default=1.0, gt=0, le=10)
    stop_perda_centavos: int | None = Field(default=None, ge=0)
    stop_ganho_centavos: int | None = Field(default=None, ge=0)
    max_perdas_seguidas: int = Field(default=3, ge=0, le=20)
    consentimento_dados: bool = False


class ImportacaoEntrada(_Entrada):
    corretora: CorretoraRotulo
    texto: str = Field(max_length=200_000)
    mapeamento: MapeamentoColunas
    print_id: int | None = Field(default=None, ge=1, le=ID_MAXIMO)
    # Linhas "possível duplicada" que o usuário confirmou.
    confirmar: list[int] = Field(default_factory=list, max_length=2000)


class OperacaoImportada(_Saida):
    simbolo: str
    direcao: DirecaoOperacao
    expiracao: ExpiracaoRotulo
    entrada_t: int
    valor_centavos: int
    resultado: ResultadoRotulo | None
    payout: float | None
    preco_entrada: str | None


class LinhaPrevia(_Saida):
    numero: int
    colunas: list[str]
    valida: bool
    erros: list[str]
    duplicada: bool
    possivel_duplicada: bool
    dados: OperacaoImportada | None


class Previa(_Saida):
    linhas: list[LinhaPrevia]
    validas: int
    invalidas: int
    duplicadas: int
    possiveis_duplicadas: int
    excedentes: int  # linhas além do limite de 2.000 (ignoradas)


class ResultadoImportacao(_Saida):
    importadas: int
    ignoradas: int


class Print(_Saida):
    id: int
    tipo: Literal["image/png", "image/jpeg"]
    tamanho: int
    criado_em: int


class Apagadas(_Saida):
    apagadas: int
