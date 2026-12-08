// Tipos e chamadas das rotas de educação (docs/fases/fase-12-educacao.md): /api/aprender/* e /api/treino/*.
import type { Analise, Candle, Ms } from "./tipos";
import { requisicao } from "./cliente";

export type Nivel = "iniciante" | "intermediario" | "avancado";
export type Cor = "alta" | "baixa" | "ouro" | "neutro" | "info" | "alerta";
export type PainelFigura = "preco" | "rsi" | "volume";

export type Anotacao =
  | { tipo: "linha"; preco: number; rotulo?: string; cor?: Cor; tracejada?: boolean; painel?: PainelFigura }
  | { tipo: "zona"; de: number; ate: number; rotulo?: string; cor?: Cor }
  | { tipo: "vertical"; i: number; rotulo?: string; cor?: Cor }
  | { tipo: "seta"; i: number; direcao: "cima" | "baixo"; rotulo?: string; cor?: Cor | null }
  | { tipo: "rotulo"; i: number; preco: number; texto: string; cor?: Cor; painel?: PainelFigura }
  | { tipo: "pivo"; i: number; lado: "topo" | "fundo"; texto?: string }
  | { tipo: "segmento"; i1: number; p1: number; i2: number; p2: number; rotulo?: string; cor?: Cor; tracejada?: boolean; painel?: PainelFigura }
  | { tipo: "quebra"; i_pivo: number; i_rompe: number; preco: number; texto: "BOS" | "CHoCH"; cor?: Cor };

export interface Indicador {
  tipo: "ema" | "bollinger" | "vwap";
  periodo?: number;
}

export type OrigemFigura = "ilustrativo" | { fonte: "Binance"; simbolo: string; tg: string; inicio_utc: string };

/** [abertura, máxima, mínima, fechamento, volume]; null = espaço vazio. */
export type VelaFigura = [number, number, number, number, number] | null;

export interface Figura {
  id: string;
  titulo: string;
  legenda: string;
  origem: OrigemFigura;
  candles: VelaFigura[];
  anotacoes?: Anotacao[];
  indicadores?: Indicador[];
  painel?: "rsi" | "volume" | null;
}

export interface ProgressoAula {
  aula_id: string;
  versao: number;
  tentativas: number;
  melhor_nota: number;
  concluida_em: Ms | null;
}

export interface Certificado {
  trilha: Nivel;
  codigo: string;
  emitido_em: Ms;
}

export interface AulaResumo {
  id: string;
  titulo: string;
  descricao: string;
  minutos: number;
  versao: number;
  concluida: boolean;
  melhor_nota: number | null;
}

export interface Trilha {
  id: Nivel;
  titulo: string;
  descricao: string;
  aulas: AulaResumo[];
  concluidas: number;
  certificado: Certificado | null;
}

export interface CatalogoCursos {
  trilhas: Trilha[];
  nota_minima: number;
}

export interface Fonte {
  titulo: string;
  editora: string;
  url: string;
}

export interface AulaPublica {
  id: string;
  trilha: Nivel;
  ordem: number;
  titulo: string;
  descricao: string;
  versao: number;
  atualizado_em: string;
  minutos: number;
  objetivos: string[];
  termos: string[];
  resumo: string[];
  fontes: Fonte[];
  corpo: string;
  figuras: Record<string, Figura>;
  quiz: { pergunta: string; alternativas: string[] }[];
  anterior: string | null;
  proxima: string | null;
  progresso: ProgressoAula | null;
}

export interface ResultadoQuiz {
  acertos: number;
  total: number;
  nota: number;
  aprovada: boolean;
  correcao: { escolhida: number; correta: number; acertou: boolean; explicacao: string }[];
  progresso: ProgressoAula;
  certificado_novo: Certificado | null;
}

export type TempoTreino = "1m" | "5m" | "15m";
export type ExpiracaoTreino = "5m" | "15m" | "30m";
export type DecisaoTreino = "COMPRA" | "VENDA" | "NAO_OPERAR";
export type ResultadoTreino = "WIN" | "LOSS" | "EMPATE" | "SEM_DADO" | "NAO_OPEROU";

export const EXPIRACOES_TREINO: ExpiracaoTreino[] = ["5m", "15m", "30m"];
export const TEMPOS_TREINO: TempoTreino[] = ["1m", "5m", "15m"];

export interface RodadaTreino {
  id: number;
  simbolo: string;
  tg: TempoTreino;
  /** Sem data: `t` relativo ao corte, preços rebaseados (entrada = 100), volume relativo. */
  preco_entrada: string;
  candles: Candle[];
  /** Distância em ms a partir do corte. */
  vencimentos: Record<ExpiracaoTreino, Ms>;
}

export interface EstatisticasTreino {
  rodadas: number;
  operadas: number;
  vitorias: number;
  derrotas: number;
  empates: number;
  sem_dado: number;
  nao_operar: number;
  taxa: number | null;
  wilson_inf: number | null;
  wilson_sup: number | null;
  payout: number;
  equilibrio: number;
  valor_esperado: number | null;
  sequencia_atual: number;
  melhor_sequencia: number;
  veredito: "sem_dados" | "amostra_pequena" | "acima" | "abaixo" | "inconclusivo";
}

export interface RevelacaoTreino {
  id: number;
  decisao: DecisaoTreino;
  expiracao: ExpiracaoTreino;
  corte_t: Ms;
  vencimento_t: Ms;
  preco_entrada: string;
  /** Contexto real (preços e datas verdadeiros), revelado só agora. */
  candles: Candle[];
  preco_vencimento: string | null;
  resultado: ResultadoTreino;
  finais: Record<ExpiracaoTreino, string | null>;
  vencimentos: Record<ExpiracaoTreino, Ms>;
  futuro: Candle[];
  analise: Analise | null;
  estatisticas: EstatisticasTreino;
}

const seguro = encodeURIComponent;

export const apiEducacao = {
  trilhas: (sinal?: AbortSignal) => requisicao<CatalogoCursos>("/api/aprender/trilhas", { sinal }),
  aula: (id: string, sinal?: AbortSignal) => requisicao<AulaPublica>(`/api/aprender/aulas/${seguro(id)}`, { sinal }),
  responderQuiz: (id: string, respostas: number[]) =>
    requisicao<ResultadoQuiz>(`/api/aprender/aulas/${seguro(id)}/quiz`, { metodo: "POST", corpo: { respostas } }),
  novaRodada: (simbolo: string, tg: TempoTreino) =>
    requisicao<RodadaTreino>("/api/treino/rodadas", { metodo: "POST", corpo: { simbolo, tg } }),
  responderRodada: (id: number, decisao: DecisaoTreino, expiracao: ExpiracaoTreino) =>
    requisicao<RevelacaoTreino>(`/api/treino/rodadas/${id}/resposta`, { metodo: "POST", corpo: { decisao, expiracao } }),
  estatisticasTreino: (sinal?: AbortSignal) => requisicao<EstatisticasTreino>("/api/treino/estatisticas", { sinal }),
};
