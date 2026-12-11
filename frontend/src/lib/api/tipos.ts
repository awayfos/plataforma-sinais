// Tipos do contrato da API v1 (docs/api/contrato-v1.md).
// Campos marcados "fora do contrato v1" são opcionais: a tela só os usa se o backend enviar.

export type Id = number | string;
/** Instante em milissegundos UTC. */
export type Ms = number;
/** Preço como string decimal (precisão preservada). */
export type Decimal = string;

export type Papel = "cliente" | "admin";
export type Modo = "essencial" | "avancado";
export type StatusAssinatura = "ativa" | "vencida" | "bloqueada";

export interface Assinatura {
  /** null quando o usuário não tem assinatura. */
  plano: string | null;
  status: StatusAssinatura;
  vence_em: Ms | null;
}

export const TEMPOS_GRAFICOS = ["1m", "3m", "5m", "15m", "30m", "1h", "4h", "1d", "1w"] as const;
export type TempoGrafico = (typeof TEMPOS_GRAFICOS)[number];

export const EXPIRACOES = ["1m", "5m", "15m", "30m", "60m"] as const;
export type Expiracao = (typeof EXPIRACOES)[number];

/** Ponto de um desenho: instante (ms UTC, abertura da barra) e preço. */
export interface Ancora {
  t: Ms;
  preco: number;
}

export type EstiloLinha = "solida" | "tracejada" | "pontilhada";

/** Aparência opcional de um desenho (ausente = padrão da ferramenta). */
export interface EstiloDesenho {
  cor?: string;
  espessura?: number;
  linha?: EstiloLinha;
  /** Estende a reta para a esquerda/direita (raio = só direita; reta = os dois lados). */
  estenderEsq?: boolean;
  estenderDir?: boolean;
}

interface BaseDesenho {
  id: string;
  oculto?: boolean;
  bloqueado?: boolean;
  estilo?: EstiloDesenho;
}

export type Desenho = BaseDesenho &
  (
    | { tipo: "linha"; preco: number }
    | { tipo: "zona"; de: number; ate: number }
    | { tipo: "tendencia"; a: Ancora; b: Ancora }
    | { tipo: "raio"; a: Ancora; b: Ancora }
    | { tipo: "raioH"; a: Ancora }
    | { tipo: "reta"; a: Ancora; b: Ancora }
    | { tipo: "vertical"; t: Ms }
    | { tipo: "canal"; a: Ancora; b: Ancora; c: Ancora }
    | { tipo: "retangulo"; a: Ancora; b: Ancora }
    | { tipo: "fib"; a: Ancora; b: Ancora }
    | { tipo: "texto"; a: Ancora; texto: string }
    | { tipo: "regua"; a: Ancora; b: Ancora }
    | { tipo: "posicao"; lado: "long" | "short"; a: Ancora; b: Ancora; stop: number }
  );

export interface IndicadoresGrafico {
  ema: boolean;
  bollinger: boolean;
  vwap: boolean;
  rsi: boolean;
  macd: boolean;
}

/** Conteúdo livre de `layout` em PATCH /api/eu/preferencias (definido pelo frontend). */
export interface LayoutUsuario {
  desenhos?: Record<string, Desenho[]>;
  indicadores?: Partial<IndicadoresGrafico>;
  /** Períodos e cores dos indicadores (lib/grafico/configIndicadores.ts, normalizado ao ler). */
  configIndicadores?: unknown;
  /** Indicadores por instância (lib/grafico/indicadores/instancias.ts, validado ao ler). */
  instanciasIndicadores?: unknown;
  /** true: os interruptores legados (`indicadores`/`configIndicadores`) já viraram instâncias. */
  indicadoresMigrados?: boolean;
  /** Cursor com ímã (gruda no OHLC da barra). */
  ima?: boolean;
  /** Ativos favoritos na lista. */
  favoritos?: string[];
  tempo?: TempoGrafico;
  simbolo?: string;
  /** Estado do HUD (camadas, painéis, tema); normalizado ao ler (lib/hud/layout.ts). */
  hud?: unknown;
  /** Modo Simples ligado (false/ausente = Completo, com Essencial/Avançado). */
  simples?: boolean;
  /** Modo Simples: avisar quando aparecer COMPRAR ou VENDER (aviso na tela e Notification API). */
  avisarSinais?: boolean;
}

export interface Usuario {
  id: Id;
  email: string;
  nome: string;
  papel: Papel;
  modo: Modo;
  assinatura: Assinatura;
  /** Layout salvo com PATCH /api/eu/preferencias (o backend devolve `{}` quando vazio). */
  layout?: LayoutUsuario | null;
}

export interface Ativo {
  simbolo: string;
  nome: string;
  classe: string;
  aberto: boolean;
  /** Casas decimais do preço e menor variação (string decimal). Ausentes em servidores antigos. */
  precisao_preco?: number;
  tick?: Decimal;
}

/** GET /api/ticker24h e canal `ticker:SIMB`: janela móvel de 1440 minutos. */
export interface Ticker24h {
  simbolo: string;
  t: Ms;
  preco: Decimal;
  abertura: Decimal;
  maxima: Decimal;
  minima: Decimal;
  volume: Decimal;
  variacao: Decimal;
  /** Com 2 casas e sinal ("-1.25"). */
  variacao_pct: Decimal;
}

export interface Candle {
  t: Ms;
  o: Decimal;
  h: Decimal;
  l: Decimal;
  c: Decimal;
  v: Decimal | number;
  /** Minutos de 1m na barra (REST e `fechado: true`). */
  n?: number;
  /** Faltou algum minuto (lacuna na coleta). */
  parcial?: boolean;
}

export interface CandleAoVivo extends Candle {
  fechado: boolean;
}

export type TempoTendencia = "1m" | "5m" | "15m" | "1h";
export type Direcao3 = -1 | 0 | 1;

export interface Regiao {
  preco: number;
  distancia_atr: number;
  toques: number;
}

export type EventoEstrutura = "BOS_ALTA" | "BOS_BAIXA" | "CHOCH_ALTA" | "CHOCH_BAIXA";

export interface FaixaConsolidacao {
  inferior: number;
  superior: number;
  largura_atr_15m: number;
  toques_inferior: number;
  toques_superior: number;
}

export type EstadoCondicao = "condicao_de_alta" | "condicao_de_baixa" | "esperar" | "sem_condicao";

/** Preço dentro da faixa suporte–resistência, em % da largura da barra (geometria de exibição). */
export interface FaixaPreco {
  suporte: number | null;
  resistencia: number | null;
  suporte_toques: number | null;
  resistencia_toques: number | null;
  preco_pct: number;
  suporte_pct: number | null;
  resistencia_pct: number | null;
  situacao: "dentro" | "acima" | "abaixo" | "sem_regioes";
}

export interface TempoRegua {
  tempo: "1m" | "5m" | "15m" | "1h" | "4h" | "1D";
  direcao: "alta" | "baixa" | "lateral" | "sem_dados";
  /** 4h e 1D são o contexto maior: pesam mais. */
  peso: "maior" | "menor";
}

export interface ItemChecklist {
  id: "contexto_maior" | "tendencia_15m" | "rompimento" | "volume" | "cinco_alinhado";
  rotulo: string;
  /** `null` = sem dados (nunca ✓ nem ✗). */
  ok: boolean | null;
}

/** Nível de estrutura (descritivo; não é sinal nem garantia). Faixa de preços quando há `ate`. */
export interface NivelReferencia {
  papel: "zona" | "confirmacao" | "invalidacao" | "acima" | "abaixo";
  rotulo: string;
  de: number;
  ate: number | null;
  origem: string;
  texto: string;
  distancia: number;
  distancia_atr: number | null;
  toques: number | null;
  /** Minutos desde o BOS/CHoCH que rompeu o nível; `null` = sem dados do último toque. */
  rompido_ha_min: number | null;
}

export interface NiveisReferencia {
  itens: NivelReferencia[];
  sem_dados: boolean;
  aviso: string;
}

/** Semáforo de condição calculado no backend (`analise/condicao.py`). O painel só o exibe. */
export interface Condicao {
  estado: EstadoCondicao;
  rotulo: string;
  subtitulo: string;
  motivo: string;
  o_que_esperar: string;
  faixa_preco: FaixaPreco | null;
  regua: TempoRegua[];
  expiracao: { faixa: string; estado: EstadoCondicao; texto: string };
  checklist: ItemChecklist[];
  falta: string[];
  niveis: NiveisReferencia;
  nota: string;
  detalhes: { regioes: string; estrutura: string; volume_fluxo: string; pullback: string };
  aviso: string;
}

/** Quantis (10, 25, 50, 75 e 90%) de uma magnitude, em preço. `q50` é a amplitude esperada. */
export interface QuantisAmplitude {
  q10: number;
  q25: number;
  q50: number;
  q75: number;
  q90: number;
}

export interface CoberturaAmplitude {
  amostras: number;
  /** Fração (0..1) de acertos do intervalo de 80% nos últimos 30 dias; `null` sem amostras. */
  acerto: number | null;
  acerto_faixa: number | null;
  /** `false` com poucas amostras ("calibrando (n<300)"). */
  calibrado: boolean;
  janela_dias: number;
  minimo_amostras: number;
  texto: string;
}

export interface AmplitudeTempo {
  tempo: "1m" | "5m" | "15m";
  /** |fechamento − abertura| esperado. */
  amplitude: QuantisAmplitude;
  /** máxima − mínima esperada. */
  faixa: QuantisAmplitude;
  regime: "baixa" | "normal" | "alta";
  percentil_volatilidade: number;
  cobertura: CoberturaAmplitude;
  texto: string;
}

/** Magnitude esperada do próximo candle. Só magnitude: nunca direção nem probabilidade. */
export interface AmplitudeProximoCandle {
  itens: AmplitudeTempo[];
  limiar_empate: number | null;
  aviso: string;
}

/** Estado real de aprovação das estratégias (só em GET /api/analise). */
export interface SinalValidado {
  aprovada: boolean;
  estrategias: string[];
}

/** Síntese descritiva da análise. Não é sinal nem probabilidade de acerto. */
export interface Leitura {
  vies: "comprador" | "vendedor" | "neutro";
  forca: "fraco" | "moderado" | "forte";
  contexto: "tendencia" | "lateral" | "zona_de_decisao" | "exaustao";
  pontuacao: number;
  pontos_a_favor: string[];
  pontos_contra: string[];
  o_que_esperar: string;
  nivel_de_confianca_da_leitura: "baixa" | "media" | "alta";
  sinais_concordantes: number;
  sinais_considerados: number;
  aviso: string;
  /** Viés da leitura em relação ao 4h/1D; `null` sem dados de 4h/1D (ausente em servidores antigos). */
  alinhamento?: "a_favor" | "contra" | "neutro" | null;
  /** A leitura aponta contra o 4h/1D: a pontuação foi reduzida. */
  contra_tendencia_maior?: boolean;
  /** Semáforo de condição; ausente em servidores antigos. */
  condicao?: Condicao | null;
}

/** Viés descritivo do 4h/1D. Não é probabilidade nem sinal. */
export interface ContextoMaior {
  vies: "alta" | "baixa" | "neutro" | "sem_dados";
  pontuacao: number;
  aviso: string;
}

export interface Analise {
  simbolo: string;
  /** Abertura (não o fechamento) do último candle de 1m fechado. */
  t: Ms;
  preco: number | Decimal;
  tendencia: Record<TempoTendencia, Direcao3>;
  forca_tendencia: number | null;
  /** Tempo gráfico do ADX de `forca_tendencia` (ausente em payloads antigos: 1m). */
  forca_tendencia_tempo?: TempoTendencia;
  regioes: { resistencia: Regiao | null; suporte: Regiao | null; faixa?: FaixaConsolidacao | null };
  estrutura: {
    ultimo_evento: EventoEstrutura | null;
    topo: number | null;
    fundo: number | null;
    evento_ha_min?: number | null;
  };
  /**
   * `pressao_compradora` é o SALDO da agressão, de -1 a +1 (nome histórico). Para exibir use
   * `parcela_compradora` (0 a 1, 0,5 = equilíbrio).
   */
  volume: { relativo: number | null; pressao_compradora: number | null; parcela_compradora?: number | null };
  indicadores: {
    rsi: number | null;
    macd_hist: number | null;
    estoc_k: number | null;
    bb_pct: number | null;
    atr: number | null;
    atr_15m?: number | null;
  };
  price_action: { impulso: number | null; desaceleracao: number | null; lateral: boolean; fase?: string | null };
  resumo: string[];
  /** Camadas do gráfico (HUD): pivôs, BOS/CHoCH, zonas e regimes. Ausente em servidores antigos. */
  camadas?: import("@/lib/hud/camadas").CamadasAnalise | null;
  leitura?: Leitura | null;
  /** Aprovação real das estratégias; ausente = sem dados. */
  sinal_validado?: SinalValidado | null;
  /** Amplitude esperada do próximo candle; ausente/`null` = sem dados. */
  amplitude?: AmplitudeProximoCandle | null;
  contexto_maior?: ContextoMaior | null;
}

export interface HistoricoSituacao {
  rotulo: string;
  expiracao: string;
  n: number;
  taxa: number;
  wilson_inf: number;
  wilson_sup: number;
  ponto_equilibrio: number;
  elegivel: boolean;
}

export interface SituacaoAtiva {
  variacao: string;
  nome: string;
  aponta_para: "alta" | "baixa";
  fundamento: string;
  decisao_t: Ms;
  ha_min: number;
  nivel: number | null;
  conflito: boolean;
  confluencias: number;
  historico: HistoricoSituacao | null;
}

export interface SituacoesAgora {
  simbolo: string;
  t: Ms;
  itens: SituacaoAtiva[];
  aviso: string;
}

/** `GET /api/derivativos`: cada bloco é null quando não há dado recente da Binance Futures. */
export interface FundingFuturos {
  /** Fração (0,0001 = 0,01%). */
  taxa: number;
  proximo_ms: Ms;
  faltam_s: number;
  atualizado_ms: Ms;
  atualizado_ha_s: number;
}
export interface LiquidacaoFuturos {
  t: Ms;
  /** Posição liquidada. */
  lado: "long" | "short";
  preco: number;
  qtd: number;
  valor_usd: number;
}
export interface TotalLiquidacoes {
  long_usd: number;
  short_usd: number;
  n_long: number;
  n_short: number;
  /** Janela pedida e quanto dela a coleta cobre (cobertura < janela = total parcial). */
  janela_s: number;
  cobertura_s: number;
}
export interface LiquidacoesFuturos {
  itens: LiquidacaoFuturos[];
  h1: TotalLiquidacoes;
  h24: TotalLiquidacoes;
  atualizado_ms: Ms;
  atualizado_ha_s: number;
}
export interface OpenInterestFuturos {
  valor: number;
  variacao_1h_pct: number | null;
  variacao_24h_pct: number | null;
  atualizado_ms: Ms;
  atualizado_ha_s: number;
}
export interface LongShortFuturos {
  top_posicoes: number;
  contas: number;
  taker_compra_venda: number;
  carimbo_ms: Ms;
  atualizado_ms: Ms;
  atualizado_ha_s: number;
}
export interface DerivativosFuturos {
  simbolo: string;
  t: Ms;
  funding: FundingFuturos | null;
  liquidacoes: LiquidacoesFuturos | null;
  open_interest: OpenInterestFuturos | null;
  long_short: LongShortFuturos | null;
  aviso: string;
}

/** Canal `livro:SIMB`: até 20 níveis por lado, [preço, quantidade] em texto; bids do maior ao menor. */
export interface LivroAoVivo {
  t: Ms;
  bids: [string, string][];
  asks: [string, string][];
}

/** Canal `negocios:SIMB`: lista (a foto traz os últimos 50; depois, lotes de 250 ms). `lado` é o do agressor. */
export interface NegocioAoVivo {
  id: number;
  t: Ms;
  p: string;
  q: string;
  lado: "compra" | "venda";
}

export type TipoAlerta = "preco" | "situacao" | "regiao" | "rompimento";

export interface AlertaUsuario {
  id: string;
  simbolo: string;
  tipo: TipoAlerta;
  parametros: Record<string, unknown>;
  ativo: boolean;
  criado_em: Ms;
  disparado_em: Ms | null;
}

export interface RazaoIA {
  id: string;
  texto: string;
  sinal: number;
  forca: number;
  peso?: number | null;
  contribuicao?: number | null;
}

export interface PensamentoIA {
  t: Ms;
  simbolo: string;
  decisao: "opera" | "observa" | "veta";
  direcao: number;
  pontuacao: number;
  limiar: number;
  pesos_versao: number;
  contexto: string;
  razoes: RazaoIA[];
  texto: string;
}

export interface OperacaoIA {
  id: string;
  simbolo: string;
  direcao: number;
  expiracao: string;
  decisao_t: Ms;
  entrada_t: Ms;
  vencimento_t: Ms;
  preco_referencia: string;
  preco_entrada_tick: string | null;
  resultado: string | null;
  preco_final: string | null;
  pontuacao: number;
  p_prevista: number;
  pesos_versao: number;
  razoes: RazaoIA[];
  texto: string;
}

export interface EstatisticasIA {
  n: number;
  wins: number;
  taxa: number | null;
  wilson_inf: number | null;
  wilson_sup: number | null;
  equilibrio: number;
  brier: number | null;
  abertas: number;
  empates: number;
  por_razao: { razao: string; n: number; wins: number; taxa: number | null }[];
  por_combinacao: { razoes: string[]; n: number; wins: number; taxa: number | null }[];
  aviso: string;
}

export interface PesosIA {
  versao: number;
  criado_em: Ms;
  motivo: string;
  limiar: number;
  valores: Record<string, number>;
  n: Record<string, number>;
}

export type Direcao = "COMPRA" | "VENDA" | "AGUARDAR";

export interface Sinal {
  expiracao: Expiracao;
  direcao: Direcao;
  probabilidade: number | null;
  n_validacao: number | null;
  motivo: string;
  janela_ate: Ms | null;
  invalidacao: string | null;
  modelo: string | null;
  /** Tolerância de preço da entrada, em unidades de preço (número). */
  tolerancia_preco?: number | null;
  /** Fora do contrato v1: preço de referência no momento da decisão. */
  preco_referencia?: Decimal | null;
  /** Instante do vencimento (relógio do servidor); nulo/ausente em AGUARDAR e em servidores antigos. */
  vencimento_t?: Ms | null;
}

/** "TIE" só por compatibilidade com a primeira versão do contrato; o backend envia "EMPATE". */
export type Resultado = "WIN" | "LOSS" | "EMPATE" | "TIE" | "SEM_DADO" | "FORA_DA_JANELA" | "FORA_DA_TOLERANCIA";

export interface SinalHistorico {
  id: Id;
  simbolo: string;
  expiracao: Expiracao;
  direcao: Direcao;
  gerado_em: Ms;
  preco_referencia: Decimal;
  resultado: Resultado | null;
  apertado: boolean | null;
  estrategia?: string | null;
  janela_ate?: Ms | null;
  vencimento_t?: Ms | null;
  preco_entrada?: Decimal | null;
  preco_final?: Decimal | null;
}

export interface RecursosPlano {
  ativos: string[];
  expiracoes: string[];
  modo_avancado: boolean;
  cursos: boolean;
}

export interface Plano {
  id: Id;
  nome: string;
  duracao_dias: number;
  preco_centavos: number;
  recursos: RecursosPlano;
  ativo: boolean;
}

export type StatusUsuario = "ativo" | "bloqueado" | "desativado";

/** Item de GET /api/admin/usuarios. O contrato não fixa o formato; campos extras são opcionais. */
export interface UsuarioAdmin {
  id: Id;
  email: string;
  nome: string;
  papel?: Papel;
  status?: StatusUsuario;
  assinatura?: Assinatura | null;
  /** Id da assinatura vigente (para encerrar); null sem assinatura. */
  assinatura_id?: Id | null;
  criado_em?: Ms;
}

export interface EdicaoUsuario {
  email?: string;
  nome?: string;
  status?: StatusUsuario;
  /** Redefine a senha (≥ 10 caracteres). */
  senha_temporaria?: string;
}

export interface NovoUsuario {
  email: string;
  nome: string;
  senha_temporaria: string;
  /** id numérico do plano. */
  plano: number;
  vence_em: Ms;
}

export interface NovaAssinatura {
  usuario_id: Id;
  plano_id: Id;
  inicio: Ms;
  fim: Ms;
}

export interface PayoutExnova {
  simbolo: string;
  expiracao: Expiracao;
  /** Fração (0,86 = 86%). */
  payout: number;
}

/** Formatos dos logs não fixados no contrato v1: campos opcionais. */
export interface EventoAcesso {
  id?: Id;
  usuario_id?: Id;
  email?: string;
  ts: Ms;
  evento: string;
  ip?: string | null;
  user_agent?: string | null;
}

export interface EventoAuditoria {
  id?: Id;
  admin_id?: Id;
  admin_email?: string;
  acao: string;
  alvo?: string | null;
  antes?: unknown;
  depois?: unknown;
  ts: Ms;
}

export interface EventoQualidade {
  id?: Id;
  simbolo?: string;
  intervalo?: string;
  inicio?: Ms;
  fim?: Ms | null;
  tipo: string;
  detalhes?: unknown;
}

/** Quadro de erro do WebSocket: `{canal, erro}` sem `dados`. */
export interface ErroCanal {
  codigo: string;
  mensagem: string;
}

export interface CorpoErro {
  erro: { codigo: string; mensagem: string };
}

// ---------------------------------------------------------------- sinais ao vivo
export type DirecaoOperacao = "COMPRA" | "VENDA";
export type ResultadoOperacao = "WIN" | "LOSS" | "EMPATE" | "SEM_DADO";
/** Sinais ao vivo também podem ser recusados pelas regras pré-registradas (fora da taxa). */
export type ResultadoSinal = ResultadoOperacao | "FORA_DA_JANELA" | "FORA_DA_TOLERANCIA";
export type Corretora = "exnova" | "polarium";
export const CORRETORAS: { id: Corretora; nome: string; hipotese: boolean }[] = [
  { id: "exnova", nome: "Exnova", hipotese: false },
  { id: "polarium", nome: "Polarium", hipotese: true },
];

/** Sinal gravado pelo motor ao vivo (área de sinais; modo sombra no admin). */
export interface SinalAoVivo {
  id: string;
  estrategia: string;
  simbolo: string;
  expiracao: Expiracao;
  direcao: DirecaoOperacao;
  modo: "sombra" | "publico";
  decisao_t: Ms;
  janela_ate: Ms;
  preco_referencia: Decimal;
  tolerancia: Decimal | null;
  vencimento_t: Ms;
  /** Entrada simulada (decisão + 2..10 s) usada na liquidação. */
  entrada_t: Ms;
  preco_entrada: Decimal | null;
  preco_final: Decimal | null;
  resultado: ResultadoSinal | null;
  liquidado_em: Ms | null;
}

export interface LinhaResumoSombra {
  estrategia: string;
  simbolo: string;
  expiracao: Expiracao;
  modo: "sombra" | "publico";
  n: number;
  win: number;
  loss: number;
  empate: number;
  sem_dado: number;
  fora_da_janela: number;
  fora_da_tolerancia: number;
  pendentes: number;
  taxa: number | null;
  wilson_inf: number | null;
  wilson_sup: number | null;
  n_100: number;
  taxa_100: number | null;
  wilson_inf_100: number | null;
  wilson_sup_100: number | null;
  p_estrela: number;
  ligada: boolean;
}

export interface AlertaAdmin {
  id: Id;
  t: Ms;
  nivel: "aviso" | "desligamento";
  estrategia: string;
  simbolo: string;
  expiracao: Expiracao;
  mensagem: string;
}

// ---------------------------------------------------------------------- diário
export interface Operacao {
  id: number;
  simbolo: string;
  direcao: DirecaoOperacao;
  expiracao: Expiracao;
  corretora: Corretora;
  entrada_t: Ms;
  vencimento_t: Ms;
  preco_entrada: Decimal | null;
  valor_centavos: number;
  payout: number;
  origem: "toque" | "manual" | "importado";
  nota: string;
  setup: string;
  sinal_id: string | null;
  print_id: number | null;
  resultado: ResultadoOperacao | null;
  resultado_fonte: "binance" | "manual" | null;
  preco_entrada_binance: Decimal | null;
  preco_final: Decimal | null;
  lucro_centavos: number;
  criado_em: Ms;
  /** Toque: até quando pode ser editado (5 min). Manual/importado: null (sempre). */
  editavel_ate: Ms | null;
}

export interface NovaOperacao {
  simbolo: string;
  direcao: DirecaoOperacao;
  expiracao: Expiracao;
  corretora: Corretora;
  entrada_t: Ms;
  valor_centavos: number;
  payout: number;
  preco_entrada?: string | null;
  resultado?: ResultadoOperacao | null;
  nota?: string;
  setup?: string;
  print_id?: number | null;
  sinal_id?: string | null;
}

export type EdicaoOperacao = Partial<Omit<NovaOperacao, "sinal_id">>;

export interface GrupoEstatistica {
  chave: string;
  n: number;
  win: number;
  loss: number;
  taxa: number | null;
  wilson_inf: number | null;
  wilson_sup: number | null;
  lucro_centavos: number;
}

export interface ResumoDiario {
  n: number;
  win: number;
  loss: number;
  empate: number;
  sem_dado: number;
  pendentes: number;
  taxa: number | null;
  wilson_inf: number | null;
  wilson_sup: number | null;
  lucro_centavos: number;
  apostado_centavos: number;
  payout_medio: number | null;
  equilibrio: number | null;
  acima_do_equilibrio: boolean | null;
  maior_seq_win: number;
  maior_seq_loss: number;
  seq_atual: number;
  por_expiracao: GrupoEstatistica[];
  por_hora: GrupoEstatistica[];
  por_dia_semana: GrupoEstatistica[];
  por_setup: GrupoEstatistica[];
}

export interface RelatorioSemanal {
  inicio: Ms;
  fim: Ms;
  resumo: ResumoDiario;
  anterior: ResumoDiario;
}

export interface EstadoRisco {
  dia_inicio: Ms;
  operacoes_dia: number;
  resultado_dia_centavos: number;
  perdas_seguidas: number;
  stop_perda_atingido: boolean;
  stop_ganho_atingido: boolean;
  pare_por_hoje: boolean;
  mensagens: string[];
}

export interface MapeamentoColunas {
  colunas: Partial<Record<CampoImportacao, number>>;
  cabecalho: boolean;
  expiracao_padrao: Expiracao | null;
  /** Coluna de resultado numérica: lucro líquido ou retorno bruto (sem isso, só palavras). */
  resultado_tipo?: "lucro_liquido" | "retorno_bruto" | null;
}

export const CAMPOS_IMPORTACAO = ["horario", "ativo", "direcao", "valor", "expiracao", "resultado", "payout", "preco_entrada"] as const;
export type CampoImportacao = (typeof CAMPOS_IMPORTACAO)[number];

export interface PreferenciasDiario {
  corretora: Corretora;
  payout: number | null;
  valor_centavos: number | null;
  banca_centavos: number | null;
  risco_pct: number;
  stop_perda_centavos: number | null;
  stop_ganho_centavos: number | null;
  max_perdas_seguidas: number;
  consentimento_dados: boolean;
  consentimento_em?: Ms | null;
  mapeamentos?: Record<string, MapeamentoColunas>;
}

export interface LinhaPrevia {
  numero: number;
  colunas: string[];
  valida: boolean;
  erros: string[];
  duplicada: boolean;
  possivel_duplicada: boolean;
  dados: {
    simbolo: string;
    direcao: DirecaoOperacao;
    expiracao: Expiracao;
    entrada_t: Ms;
    valor_centavos: number;
    resultado: ResultadoOperacao | null;
    payout: number | null;
    preco_entrada: Decimal | null;
  } | null;
}

export interface PreviaImportacao {
  linhas: LinhaPrevia[];
  validas: number;
  invalidas: number;
  duplicadas: number;
  possiveis_duplicadas: number;
  excedentes: number;
}

export interface PrintDiario {
  id: number;
  tipo: "image/png" | "image/jpeg";
  tamanho: number;
  criado_em: Ms;
}

export interface AgregadoDiario {
  /** null com menos de 5 usuários (não revela um total pequeno). */
  usuarios_consentidos: number | null;
  minimo_usuarios: number;
  grupos: { simbolo: string; expiracao: Expiracao; usuarios: number; n: number; win: number; loss: number; taxa: number | null; wilson_inf: number | null; wilson_sup: number | null }[];
  ocultos: number;
}
