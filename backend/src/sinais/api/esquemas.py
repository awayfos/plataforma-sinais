"""Esquemas do contrato da API v1 (``docs/api/contrato-v1.md``). Só Pydantic, sem FastAPI.

Instantes em ms UTC (``int``); preços de candle como string decimal; valores de análise como
``number`` (``null`` quando ainda não há histórico suficiente para calculá-los).
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from sinais.dados.modelos import decimal_texto

__all__ = ["decimal_texto"]

type TempoTendencia = Literal["1m", "5m", "15m", "1h"]
type ExpiracaoRotulo = Literal["1m", "5m", "15m", "30m", "60m"]
type EventoEstrutura = Literal["BOS_ALTA", "BOS_BAIXA", "CHOCH_ALTA", "CHOCH_BAIXA"]
type TempoGraficoRotulo = Literal["1m", "3m", "5m", "15m", "30m", "1h", "4h", "1d", "1w"]


class _Saida(BaseModel):
    model_config = ConfigDict(frozen=True)


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ------------------------------------------------------------------- erros
class CorpoErro(_Saida):
    codigo: str
    mensagem: str


class RespostaErro(_Saida):
    erro: CorpoErro


# ------------------------------------------------------- autenticação e conta
class AssinaturaUsuario(_Saida):
    plano: str | None
    status: Literal["ativa", "vencida", "bloqueada"]
    vence_em: int | None


class Usuario(_Saida):
    id: int
    email: str
    nome: str
    papel: Literal["cliente", "admin"]
    modo: Literal["essencial", "avancado"]
    layout: dict[str, Any] = Field(default_factory=dict)
    assinatura: AssinaturaUsuario


class RespostaLogin(_Saida):
    usuario: Usuario


class LoginEntrada(_Entrada):
    email: str = Field(max_length=254)
    senha: str = Field(max_length=256)
    totp: str | None = Field(default=None, max_length=10)


class SenhaEntrada(_Entrada):
    senha_atual: str = Field(max_length=256)
    senha_nova: str = Field(min_length=10, max_length=256)


class PreferenciasEntrada(_Entrada):
    modo: Literal["essencial", "avancado"] | None = None
    layout: dict[str, Any] | None = None


# ------------------------------------------------------------------ mercado
class Ativo(_Saida):
    simbolo: str
    nome: str
    classe: str
    aberto: bool
    # Casas decimais do preço e menor variação (string decimal), para o eixo do gráfico.
    precisao_preco: int
    tick: str


class CandleSaida(_Saida):
    t: int
    o: str
    h: str
    l: str  # noqa: E741 - nome fixado pelo contrato
    c: str
    v: str
    # Minutos de 1m que compõem a barra; parcial = faltou algum (lacuna na coleta).
    n: int = 1
    parcial: bool = False


class CandleWs(CandleSaida):
    fechado: bool


class Ticker24h(_Saida):
    """Janela móvel dos últimos 1440 minutos (inclui o minuto atual)."""

    simbolo: str
    t: int
    preco: str
    abertura: str
    maxima: str
    minima: str
    volume: str
    variacao: str
    variacao_pct: str


class Regiao(_Saida):
    preco: float
    distancia_atr: float
    toques: int


class FaixaConsolidacao(_Saida):
    """Suporte e resistência a menos de 0,5 ATR(15m) um do outro: uma faixa só, não dois níveis."""

    inferior: float
    superior: float
    largura_atr_15m: float
    toques_inferior: int
    toques_superior: int


class Regioes(_Saida):
    resistencia: Regiao | None
    suporte: Regiao | None
    faixa: FaixaConsolidacao | None = None


class Estrutura(_Saida):
    ultimo_evento: EventoEstrutura | None
    topo: float | None
    fundo: float | None
    # Minutos (de 1m) desde o último BOS/CHoCH; null sem evento.
    evento_ha_min: int | None = None


class VolumeAnalise(_Saida):
    relativo: float | None
    # Saldo da agressão, de -1 (só vendedora) a +1 (só compradora). O nome é histórico: NÃO é uma
    # parcela. Para exibir use ``parcela_compradora``.
    pressao_compradora: float | None
    # Parcela do volume agressor que é compradora, de 0 a 1 (0,5 = equilíbrio) = (saldo + 1) / 2.
    parcela_compradora: float | None = None


class Indicadores(_Saida):
    rsi: float | None
    macd_hist: float | None
    estoc_k: float | None
    bb_pct: float | None
    atr: float | None
    atr_15m: float | None = None  # ATR(14) do 15m, em preço (escala da faixa de consolidação)


class PriceAction(_Saida):
    impulso: float | None
    desaceleracao: float | None
    lateral: bool
    # Impulso e desaceleração numa frase só ("Impulso forte perdendo força"); null sem dado.
    fase: str | None = None


class QuantisAmplitude(_Saida):
    """Quantis (10, 25, 50, 75 e 90%) de uma magnitude, em preço. Intervalo de 50% = [q25, q75];
    de 80% = [q10, q90]; ``q50`` é a amplitude esperada."""

    q10: float
    q25: float
    q50: float
    q75: float
    q90: float


class CoberturaAmplitude(_Saida):
    """Calibração ao vivo: fração dos candles dos últimos 30 dias cuja amplitude caiu no
    intervalo de 80% previsto. Com poucas amostras, ``calibrado = false`` e ``texto`` diz
    "calibrando (n<300)"."""

    amostras: int
    acerto: float | None  # 0..1; null sem amostras
    acerto_faixa: float | None  # idem para máxima − mínima
    calibrado: bool
    janela_dias: int
    minimo_amostras: int
    texto: str


class AmplitudeTempo(_Saida):
    tempo: Literal["1m", "5m", "15m"]
    amplitude: QuantisAmplitude  # |fechamento − abertura| esperado
    faixa: QuantisAmplitude  # máxima − mínima esperada
    regime: Literal["baixa", "normal", "alta"]
    percentil_volatilidade: float
    cobertura: CoberturaAmplitude
    texto: str


class AmplitudeProximoCandle(_Saida):
    """Magnitude esperada do próximo candle (``analise.amplitude``). **Só magnitude**: sem direção
    nem probabilidade de acerto de operação."""

    itens: list[AmplitudeTempo]
    limiar_empate: float | None  # empate próximo em US$ (BTC 5, ETH 0,50); null em outros ativos
    aviso: str


class FaixaPreco(_Saida):
    """Preço dentro da faixa suporte–resistência, em % da largura da barra (0 a 100). Só geometria
    de exibição: a barra tem uma folga em volta dos níveis e se estende para conter o preço."""

    suporte: float | None
    resistencia: float | None
    suporte_toques: int | None
    resistencia_toques: int | None
    preco_pct: float
    suporte_pct: float | None
    resistencia_pct: float | None
    situacao: Literal["dentro", "acima", "abaixo", "sem_regioes"]


class TempoRegua(_Saida):
    tempo: Literal["1m", "5m", "15m", "1h", "4h", "1D"]
    direcao: Literal["alta", "baixa", "lateral", "sem_dados"]
    peso: Literal["maior", "menor"]  # 4h e 1D são o contexto maior: pesam mais na leitura


class ItemChecklist(_Saida):
    id: Literal["contexto_maior", "tendencia_15m", "rompimento", "volume", "cinco_alinhado"]
    rotulo: str
    # True = ✓; False = ✗; None = "sem dados" (nunca vira ✓ nem ✗ inventado).
    ok: bool | None


class ExpiracaoCondicao(_Saida):
    faixa: str  # "5–15 min"
    estado: Literal["condicao_de_alta", "condicao_de_baixa", "esperar", "sem_condicao"]
    texto: str


class DetalhesLeitura(_Saida):
    regioes: str
    estrutura: str
    volume_fluxo: str
    pullback: str


class NivelReferencia(_Saida):
    """Nível de estrutura (região, caixa, BOS, Fibonacci do pullback) arredondado ao tick do ativo.
    Descritivo: não é sinal nem garantia. Faixa de preços quando ``ate`` não é null."""

    papel: Literal["zona", "confirmacao", "invalidacao", "acima", "abaixo"]
    rotulo: str
    de: float
    ate: float | None = None
    origem: str
    texto: str
    distancia: float  # do preço atual à borda mais próxima, em preço
    distancia_atr: float | None  # em ATR(1m); null sem ATR
    toques: int | None = None
    # Minutos desde o BOS/CHoCH que rompeu este nível; null quando a API não tem o instante do
    # último toque (regiões e Fibonacci): o painel mostra "sem dados".
    rompido_ha_min: int | None = None


class NiveisReferencia(_Saida):
    itens: list[NivelReferencia]  # nível ausente é omitido, nunca inventado
    sem_dados: bool  # True = nenhum nível disponível
    aviso: str  # "Níveis de estrutura — não são sinal nem garantia"


class Condicao(_Saida):
    """Semáforo de condição (``sinais.analise.condicao``). Descritivo: não é sinal, não traz
    probabilidade nem taxa de acerto. ESPERAR é um resultado válido."""

    estado: Literal["condicao_de_alta", "condicao_de_baixa", "esperar", "sem_condicao"]
    rotulo: str  # "CONDIÇÃO DE ALTA" | "CONDIÇÃO DE BAIXA" | "ESPERAR" | "SEM CONDIÇÃO"
    subtitulo: str
    motivo: str  # uma linha
    o_que_esperar: str
    faixa_preco: FaixaPreco | None  # null = sem dados de regiões
    regua: list[TempoRegua]
    expiracao: ExpiracaoCondicao
    checklist: list[ItemChecklist]
    falta: list[str]  # rótulos dos itens que não estão ✓ (vazio = nada falta)
    niveis: NiveisReferencia
    nota: str
    detalhes: DetalhesLeitura
    aviso: str


class SinalValidado(_Saida):
    """Estado real de aprovação das estratégias (registro de modelos), preenchido por
    ``GET /api/analise``. ``aprovada = false`` até existir um campeão aprovado."""

    aprovada: bool
    estrategias: list[str]


class Leitura(_Saida):
    """Síntese descritiva da ``Analise`` (``sinais.analise.leitura``). Não é sinal nem
    probabilidade: o nível de confiança mede só a concordância dos sinais da própria leitura."""

    vies: Literal["comprador", "vendedor", "neutro"]
    forca: Literal["fraco", "moderado", "forte"]
    contexto: Literal["tendencia", "lateral", "zona_de_decisao", "exaustao"]
    pontuacao: float  # confluência de -1 a +1 (documentada em leitura.py)
    pontos_a_favor: list[str]
    pontos_contra: list[str]
    o_que_esperar: str
    nivel_de_confianca_da_leitura: Literal["baixa", "media", "alta"]
    sinais_concordantes: int
    sinais_considerados: int
    aviso: str
    # Viés da leitura em relação ao 4h/1D (``analise.mtf``); null sem dados de 4h/1D.
    alinhamento: Literal["a_favor", "contra", "neutro"] | None = None
    # True quando a leitura aponta contra o 4h/1D: a pontuação foi reduzida (peso menor).
    contra_tendencia_maior: bool = False
    # Semáforo de condição (``analise.condicao``); null só em análises antigas em cache.
    condicao: Condicao | None = None


class PivoCamada(_Saida):
    t: int
    preco: float
    rotulo: Literal["HH", "HL", "LH", "LL"]


class EventoCamada(_Saida):
    """BOS/CHoCH: linha do nível rompido, de ``t_origem`` (pivô) até ``t`` (rompimento)."""

    tipo: Literal["BOS", "CHOCH"]
    sentido: Literal[-1, 1]
    preco: float
    t_origem: int
    t: int


class ZonaCamada(_Saida):
    tipo: Literal["oferta", "demanda"]
    de: float
    ate: float
    toques: int
    forca: Literal["fraca", "moderada", "forte"]
    t_inicio: int


class RegimeCamada(_Saida):
    t_ini: int
    t_fim: int
    tendencia: Literal[-1, 1]


class ConsolidacaoCamada(_Saida):
    """Caixa de consolidação (``analise.consolidacao``). Os cinco primeiros campos são o formato
    que o frontend do gráfico já espera (``ConsolidacaoAnalise``); o resto é descritivo."""

    tipo: Literal["consolidacao"] = "consolidacao"
    topo: float
    base: float
    t_inicio: int
    status: Literal["ativa", "rompida"]
    tempo: Literal["5m", "15m"]
    duracao_candles: int
    toques_topo: int
    toques_base: int
    largura_atr: float
    contracao_atr: float | None
    comprimida: bool
    rompimento: Literal["alta", "baixa"] | None = None
    t_rompimento: int | None = None


class Camadas(_Saida):
    """Dados para as camadas do gráfico (HUD); listas curtas, ordenadas no tempo."""

    consolidacoes: list[ConsolidacaoCamada] = Field(default_factory=list)
    pivos: list[PivoCamada] = Field(default_factory=list)
    eventos: list[EventoCamada] = Field(default_factory=list)
    zonas: list[ZonaCamada] = Field(default_factory=list)
    regimes: list[RegimeCamada] = Field(default_factory=list)


class ViesMaiorTempo(_Saida):
    tempo: Literal["4h", "1d"]
    vies: Literal["alta", "baixa", "neutro"] | None  # null = candles insuficientes
    estrutura: Literal[-1, 0, 1]
    medias: Literal[-1, 0, 1]
    inclinacao_atr: float
    candles: int


class ContextoMaior(_Saida):
    """Viés descritivo do 4h/1D (``analise.mtf``). Não é probabilidade nem sinal."""

    vies: Literal["alta", "baixa", "neutro", "sem_dados"]
    pontuacao: float  # -1..1 (4h pesa 0,6; 1D, 0,4)
    h4: ViesMaiorTempo | None = None
    d1: ViesMaiorTempo | None = None
    # True quando faltam períodos de 4h/1D nos agregados: o viés sai de dados incompletos.
    incompleto: bool = False
    aviso: str = "Contexto descritivo (4h/1D) — não é sinal"


class PullbackAnalise(_Saida):
    """Recuo dentro de uma perna de impulso (``analise.pullback``). Descritivo, não é sinal."""

    tempo: Literal["1m", "5m", "15m"]
    direcao: Literal["alta", "baixa"]  # direção do impulso
    t_inicio: int
    t_fim: int
    preco_inicio: float
    preco_fim: float
    tamanho_atr: float
    retracao: float  # fração da perna devolvida agora (0..1)
    retracao_max: float
    fib_proxima: float
    fib_distancia: float
    estado: Literal["impulso", "em_pullback", "gatilho", "retomou"]
    t_gatilho: int | None = None
    rotulo: str  # ex.: "pullback 38% de alta"
    alinhamento: Literal["a_favor", "contra", "neutro"] | None = None


class Analise(_Saida):
    simbolo: str
    t: int
    preco: str
    tendencia: dict[TempoTendencia, Literal[-1, 0, 1]]
    forca_tendencia: float | None
    # Tempo gráfico do ADX de ``forca_tendencia`` (hoje sempre o 1m, a base do snapshot).
    forca_tendencia_tempo: TempoTendencia = "1m"
    regioes: Regioes
    estrutura: Estrutura
    volume: VolumeAnalise
    indicadores: Indicadores
    price_action: PriceAction
    resumo: list[str]
    camadas: Camadas | None = None
    leitura: Leitura | None = None
    # Aprovação real das estratégias; preenchido por GET /api/analise (null = sem dados).
    sinal_validado: SinalValidado | None = None
    # Amplitude esperada do próximo candle (só magnitude); null sem 2 dias de histórico.
    amplitude: AmplitudeProximoCandle | None = None
    contexto_maior: ContextoMaior | None = None
    pullbacks: list[PullbackAnalise] = Field(default_factory=list)


class HistoricoSituacao(_Saida):
    """Resultado fora da amostra da Fase 6c (15 min, camada A) da mesma situação, ativo e espelho.
    Histórico de pesquisa, não validado: nenhuma situação passou nos critérios."""

    rotulo: str
    expiracao: str
    n: int
    taxa: float
    wilson_inf: float
    wilson_sup: float
    ponto_equilibrio: float
    elegivel: bool


class SituacaoAtiva(_Saida):
    variacao: str
    nome: str
    aponta_para: Literal["alta", "baixa"]
    fundamento: str
    decisao_t: int
    ha_min: int
    nivel: float | None
    conflito: bool
    confluencias: int
    historico: HistoricoSituacao | None


class SituacoesAgora(_Saida):
    simbolo: str
    t: int
    itens: list[SituacaoAtiva]
    aviso: str


class Sinal(_Saida):
    expiracao: ExpiracaoRotulo
    direcao: Literal["COMPRA", "VENDA", "AGUARDAR"]
    probabilidade: float | None
    n_validacao: int | None
    motivo: str
    janela_ate: int | None
    invalidacao: str | None
    modelo: str | None
    # Janela de entrada (design §12.6): tolerância de preço (k × ATR, em preço) e preço de
    # referência (string decimal). Nulos enquanto a direção for AGUARDAR.
    tolerancia_preco: float | None = None
    preco_referencia: str | None = None
    # Instante do vencimento do sinal (ms, relógio do servidor); nulo enquanto for AGUARDAR.
    vencimento_t: int | None = None


class SinalHistorico(_Saida):
    id: str
    simbolo: str
    expiracao: ExpiracaoRotulo
    direcao: Literal["COMPRA", "VENDA", "AGUARDAR"]
    gerado_em: int
    preco_referencia: str
    resultado: (
        Literal["WIN", "LOSS", "EMPATE", "SEM_DADO", "FORA_DA_JANELA", "FORA_DA_TOLERANCIA"] | None
    )
    apertado: bool | None
    # Acréscimos (área de sinais): estratégia, janela, vencimento, entrada e preço final.
    estrategia: str | None = None
    janela_ate: int | None = None
    vencimento_t: int | None = None
    preco_entrada: str | None = None
    preco_final: str | None = None


# -------------------------------------------------------------------- admin
class UsuarioAdmin(Usuario):
    status: Literal["ativo", "bloqueado", "desativado"]
    criado_em: int
    # Id da assinatura vigente (para POST /api/admin/assinaturas/{id}/encerrar); None sem ela.
    assinatura_id: int | None = None


class NovoUsuarioEntrada(_Entrada):
    email: str = Field(max_length=254)
    nome: str = Field(min_length=1, max_length=120)
    senha_temporaria: str = Field(min_length=10, max_length=256)
    plano: int | str
    vence_em: int | None = Field(default=None, ge=0)


class EdicaoUsuarioEntrada(_Entrada):
    nome: str | None = Field(default=None, min_length=1, max_length=120)
    email: str | None = Field(default=None, max_length=254)
    status: Literal["ativo", "bloqueado", "desativado"] | None = None
    senha_temporaria: str | None = Field(default=None, min_length=10, max_length=256)


class RecursosPlano(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ativos: list[str]
    expiracoes: list[ExpiracaoRotulo]
    modo_avancado: bool
    cursos: bool


class Plano(_Saida):
    id: int
    nome: str
    duracao_dias: int
    preco_centavos: int
    recursos: RecursosPlano
    ativo: bool


class PlanoEntrada(_Entrada):
    nome: str = Field(min_length=1, max_length=80)
    duracao_dias: int = Field(gt=0, le=3660)
    preco_centavos: int = Field(ge=0)
    recursos: RecursosPlano
    ativo: bool = True


class PlanoEdicao(_Entrada):
    id: int | None = None  # aceito no corpo de PATCH /api/admin/planos (plano inteiro)
    nome: str | None = Field(default=None, min_length=1, max_length=80)
    duracao_dias: int | None = Field(default=None, gt=0, le=3660)
    preco_centavos: int | None = Field(default=None, ge=0)
    recursos: RecursosPlano | None = None
    ativo: bool | None = None


class AssinaturaEntrada(_Entrada):
    usuario_id: int
    plano_id: int
    inicio: int = Field(ge=0)
    fim: int = Field(ge=0)


class Assinatura(_Saida):
    id: int
    usuario_id: int
    plano_id: int
    inicio: int
    fim: int
    origem: str


class Acesso(_Saida):
    id: int
    usuario_id: int | None
    email: str | None
    evento: str
    ip: str
    user_agent: str
    t: int
    ts: int  # o mesmo instante de ``t`` (nome usado pelo frontend)


class RegistroAuditoria(_Saida):
    id: int
    admin_id: int
    admin_email: str | None
    acao: str
    alvo: str
    antes: dict[str, Any] | None
    depois: dict[str, Any] | None
    t: int
    ts: int


class Payout(BaseModel):
    model_config = ConfigDict(extra="forbid")

    simbolo: str
    expiracao: ExpiracaoRotulo
    payout: float = Field(gt=0, le=1)


class EventoQualidade(_Saida):
    simbolo: str
    intervalo: str
    inicio: int
    fim: int
    tipo: str
    detalhes: dict[str, Any] | None = None


# ------------------------------------------------------------------ público
class EstatisticaPublica(_Saida):
    simbolo: str
    expiracao: ExpiracaoRotulo
    n: int
    taxa: float | None
    inicio: int | None
    fim: int | None
