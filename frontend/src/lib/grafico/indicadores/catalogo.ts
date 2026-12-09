// Catálogo de indicadores do gráfico (estilo TradingView): entradas, linhas, painel e cálculo incremental.
// Cada indicador é uma função `passo(barras, i, saídas)` que só depende da barra i e do estado da barra i-1,
// então o motor recalcula só a última barra a cada tick (ou dali até o fim, se chegar uma barra atrasada).
import type { CandleNumerico, Serie } from "@/lib/indicadores";

export type TipoIndicador =
  | "ema"
  | "sma"
  | "bollinger"
  | "vwap"
  | "rsi"
  | "macd"
  | "stochrsi"
  | "atr"
  | "obv"
  | "volume"
  | "ichimoku"
  | "supertrend";

export type Fonte = "close" | "high" | "low" | "hl2" | "hlc3";
export const FONTES: Fonte[] = ["close", "high", "low", "hl2", "hlc3"];
export type Entradas = Record<string, number | string>;
export type Saidas = Record<string, Serie>;
export type Categoria = "Tendência" | "Momento" | "Volatilidade" | "Volume";

export interface DefEntrada {
  chave: string;
  rotulo: string;
  padrao: number | string;
  min?: number;
  max?: number;
  passo?: number;
  /** Lista fechada de valores (fonte). */
  opcoes?: readonly string[];
}
export interface DefSaida {
  chave: string;
  rotulo: string;
  cor: string;
  tipo: "linha" | "histograma";
  /** Série deslocada para trás (ex.: Chikou): reescrita inteira quando chega barra nova. */
  deslocada?: boolean;
  /** Tem pontos nas barras futuras (Senkou): reescrita inteira a cada atualização. */
  projetada?: boolean;
  estilo?: "solida" | "tracejada" | "pontilhada";
}
export interface Calculador {
  passo(k: CandleNumerico[], i: number, out: Saidas): void;
  /** Valores para as barras futuras (índices n, n+1, …): Senkou A/B do Ichimoku. */
  projecao?(): Saidas;
}
export interface DefIndicador {
  tipo: TipoIndicador;
  nome: string;
  descricao: string;
  categoria: Categoria;
  /** "preco": sobre as velas; "proprio": painel separado (osciladores). */
  painel: "preco" | "proprio";
  /** Só faz sentido em tempos intradiários (VWAP reinicia às 00:00 UTC). */
  soIntradiario?: boolean;
  entradas: DefEntrada[];
  saidas: DefSaida[];
  /** Linhas de nível editáveis (RSI 30/70). */
  niveis?: number[];
  criar(e: Entradas): Calculador;
}

const per = (rotulo = "Período", padrao = 14): DefEntrada => ({ chave: "periodo", rotulo, padrao, min: 1, max: 400, passo: 1 });
const fonteEntrada = (padrao: Fonte = "close"): DefEntrada => ({ chave: "fonte", rotulo: "Fonte", padrao, opcoes: FONTES });

export function valorFonte(k: CandleNumerico, f: string): number {
  switch (f) {
    case "high":
      return k.h;
    case "low":
      return k.l;
    case "hl2":
      return (k.h + k.l) / 2;
    case "hlc3":
      return (k.h + k.l + k.c) / 3;
    default:
      return k.c;
  }
}

const n = (e: Entradas, c: string, p: number): number => {
  const v = e[c];
  return typeof v === "number" && Number.isFinite(v) ? v : p;
};
const s = (e: Entradas, c: string, p: string): string => (typeof e[c] === "string" ? (e[c] as string) : p);

/** Garante o array da saída. */
const arr = (out: Saidas, c: string): Serie => (out[c] ??= []);

/** EMA recursiva semeada pela média simples; `v(j)` dá o valor, `inicio` é o primeiro índice com valor. */
function emaPasso(dest: Serie, i: number, periodo: number, v: (j: number) => number, inicio = 0): void {
  const j = i - inicio;
  if (j < periodo - 1) {
    dest[i] = null;
    return;
  }
  if (j === periodo - 1) {
    let t = 0;
    for (let x = inicio; x <= i; x++) t += v(x);
    dest[i] = t / periodo;
    return;
  }
  const k = 2 / (periodo + 1);
  dest[i] = v(i) * k + (dest[i - 1] as number) * (1 - k);
}

/** Média de Wilder (RMA) semeada pela média simples dos `periodo` primeiros valores. */
function rmaPasso(dest: Serie, i: number, periodo: number, v: (j: number) => number): void {
  if (i < periodo - 1) {
    dest[i] = null;
    return;
  }
  if (i === periodo - 1) {
    let t = 0;
    for (let x = 0; x <= i; x++) t += v(x);
    dest[i] = t / periodo;
    return;
  }
  dest[i] = ((dest[i - 1] as number) * (periodo - 1) + v(i)) / periodo;
}

function smaPasso(dest: Serie, i: number, periodo: number, v: (j: number) => number | null, inicio = 0): void {
  if (i - inicio < periodo - 1) {
    dest[i] = null;
    return;
  }
  let t = 0;
  for (let j = i - periodo + 1; j <= i; j++) {
    const x = v(j);
    if (x === null) {
      dest[i] = null;
      return;
    }
    t += x;
  }
  dest[i] = t / periodo;
}

const trueRange = (k: CandleNumerico[], i: number): number =>
  i === 0 ? k[0]!.h - k[0]!.l : Math.max(k[i]!.h - k[i]!.l, Math.abs(k[i]!.h - k[i - 1]!.c), Math.abs(k[i]!.l - k[i - 1]!.c));

/** RSI de Wilder em `fonte`, com estado de ganho/perda médios. */
function criarRsi(periodo: number, f: string) {
  const ganho: Serie = [];
  const perda: Serie = [];
  return (k: CandleNumerico[], dest: Serie, i: number): void => {
    const fonte = (j: number) => valorFonte(k[j]!, f);
    if (i < periodo) {
      ganho[i] = perda[i] = dest[i] = null;
      return;
    }
    let g: number;
    let p: number;
    if (i === periodo) {
      g = 0;
      p = 0;
      for (let j = 1; j <= periodo; j++) {
        const d = fonte(j) - fonte(j - 1);
        if (d > 0) g += d;
        else p -= d;
      }
      g /= periodo;
      p /= periodo;
    } else {
      const d = fonte(i) - fonte(i - 1);
      g = ((ganho[i - 1] as number) * (periodo - 1) + Math.max(d, 0)) / periodo;
      p = ((perda[i - 1] as number) * (periodo - 1) + Math.max(-d, 0)) / periodo;
    }
    ganho[i] = g;
    perda[i] = p;
    dest[i] = p === 0 ? (g === 0 ? 50 : 100) : g === 0 ? 0 : 100 - 100 / (1 + g / p);
  };
}

function extremo(k: CandleNumerico[], i: number, periodo: number, campo: "h" | "l"): number | null {
  if (i < periodo - 1) return null;
  let r = k[i]![campo];
  for (let j = i - periodo + 1; j < i; j++) r = campo === "h" ? Math.max(r, k[j]![campo]) : Math.min(r, k[j]![campo]);
  return r;
}

const COR = { ouro: "#d6ad5c", azul: "#5aa9e6", roxo: "#b48cf2", cinza: "#a3acba", verde: "#26b58c", vermelho: "#f0616d", laranja: "#f5a524" };

export const CATALOGO: DefIndicador[] = [
  {
    tipo: "ema",
    nome: "Média móvel exponencial (EMA)",
    descricao: "Média que pesa mais as barras recentes.",
    categoria: "Tendência",
    painel: "preco",
    entradas: [per("Período", 21), fonteEntrada()],
    saidas: [{ chave: "ema", rotulo: "EMA", cor: COR.ouro, tipo: "linha" }],
    criar: (e) => {
      const p = n(e, "periodo", 21);
      const f = s(e, "fonte", "close");
      return { passo: (k, i, out) => emaPasso(arr(out, "ema"), i, p, (j) => valorFonte(k[j]!, f)) };
    },
  },
  {
    tipo: "sma",
    nome: "Média móvel simples (SMA)",
    descricao: "Média aritmética das últimas barras.",
    categoria: "Tendência",
    painel: "preco",
    entradas: [per("Período", 20), fonteEntrada()],
    saidas: [{ chave: "sma", rotulo: "SMA", cor: COR.azul, tipo: "linha" }],
    criar: (e) => {
      const p = n(e, "periodo", 20);
      const f = s(e, "fonte", "close");
      return { passo: (k, i, out) => smaPasso(arr(out, "sma"), i, p, (j) => valorFonte(k[j]!, f)) };
    },
  },
  {
    tipo: "bollinger",
    nome: "Bandas de Bollinger",
    descricao: "Média e bandas a N desvios-padrão.",
    categoria: "Volatilidade",
    painel: "preco",
    entradas: [per("Período", 20), { chave: "desvios", rotulo: "Desvios", padrao: 2, min: 0.5, max: 5, passo: 0.1 }, fonteEntrada()],
    saidas: [
      { chave: "sup", rotulo: "Superior", cor: COR.cinza, tipo: "linha" },
      { chave: "media", rotulo: "Média", cor: COR.cinza, tipo: "linha", estilo: "tracejada" },
      { chave: "inf", rotulo: "Inferior", cor: COR.cinza, tipo: "linha" },
    ],
    criar: (e) => {
      const p = n(e, "periodo", 20);
      const m = n(e, "desvios", 2);
      const f = s(e, "fonte", "close");
      return {
        passo: (k, i, out) => {
          if (i < p - 1) {
            arr(out, "sup")[i] = arr(out, "media")[i] = arr(out, "inf")[i] = null;
            return;
          }
          let t = 0;
          for (let j = i - p + 1; j <= i; j++) t += valorFonte(k[j]!, f);
          const media = t / p;
          let q = 0;
          for (let j = i - p + 1; j <= i; j++) q += (valorFonte(k[j]!, f) - media) ** 2;
          const d = Math.sqrt(q / p);
          arr(out, "media")[i] = media;
          arr(out, "sup")[i] = media + m * d;
          arr(out, "inf")[i] = media - m * d;
        },
      };
    },
  },
  {
    tipo: "vwap",
    nome: "VWAP (preço médio ponderado por volume)",
    descricao: "Reinicia às 00:00 UTC; só em tempos intradiários.",
    categoria: "Volume",
    painel: "preco",
    soIntradiario: true,
    entradas: [],
    saidas: [{ chave: "vwap", rotulo: "VWAP", cor: COR.roxo, tipo: "linha", estilo: "pontilhada" }],
    criar: () => {
      const pv: number[] = [];
      const vv: number[] = [];
      return {
        passo: (k, i, out) => {
          const c = k[i]!;
          const mesmoDia = i > 0 && Math.floor(k[i - 1]!.t / 86_400_000) === Math.floor(c.t / 86_400_000);
          pv[i] = (mesmoDia ? pv[i - 1]! : 0) + ((c.h + c.l + c.c) / 3) * c.v;
          vv[i] = (mesmoDia ? vv[i - 1]! : 0) + c.v;
          arr(out, "vwap")[i] = vv[i]! > 0 ? pv[i]! / vv[i]! : null;
        },
      };
    },
  },
  {
    tipo: "rsi",
    nome: "Índice de força relativa (RSI)",
    descricao: "Oscilador de 0 a 100 (Wilder).",
    categoria: "Momento",
    painel: "proprio",
    niveis: [30, 70],
    entradas: [per("Período", 14), fonteEntrada()],
    saidas: [{ chave: "rsi", rotulo: "RSI", cor: COR.roxo, tipo: "linha" }],
    criar: (e) => {
      const p = n(e, "periodo", 14);
      const f = s(e, "fonte", "close");
      const passoRsi = criarRsi(p, f);
      return { passo: (k, i, out) => passoRsi(k, arr(out, "rsi"), i) };
    },
  },
  {
    tipo: "macd",
    nome: "MACD",
    descricao: "Convergência e divergência de médias móveis.",
    categoria: "Momento",
    painel: "proprio",
    entradas: [
      { chave: "rapida", rotulo: "Média rápida", padrao: 12, min: 1, max: 400, passo: 1 },
      { chave: "lenta", rotulo: "Média lenta", padrao: 26, min: 2, max: 400, passo: 1 },
      { chave: "sinal", rotulo: "Sinal", padrao: 9, min: 1, max: 400, passo: 1 },
      fonteEntrada(),
    ],
    saidas: [
      { chave: "hist", rotulo: "Histograma", cor: COR.verde, tipo: "histograma" },
      { chave: "macd", rotulo: "MACD", cor: COR.azul, tipo: "linha" },
      { chave: "sinal", rotulo: "Sinal", cor: COR.laranja, tipo: "linha" },
    ],
    criar: (e) => {
      const r = n(e, "rapida", 12);
      const l = n(e, "lenta", 26);
      const sg = n(e, "sinal", 9);
      const f = s(e, "fonte", "close");
      const er: Serie = [];
      const el: Serie = [];
      let inicio = -1;
      return {
        passo: (k, i, out) => {
          const v = (j: number) => valorFonte(k[j]!, f);
          emaPasso(er, i, r, v);
          emaPasso(el, i, l, v);
          const linha = er[i] !== null && el[i] !== null && er[i] !== undefined && el[i] !== undefined ? (er[i] as number) - (el[i] as number) : null;
          const m = arr(out, "macd");
          m[i] = linha;
          if (i === 0) inicio = -1;
          if (linha !== null && (inicio < 0 || i < inicio)) inicio = i;
          const sig = arr(out, "sinal");
          if (linha === null || inicio < 0) sig[i] = null;
          else emaPasso(sig, i, sg, (j) => m[j] as number, inicio);
          arr(out, "hist")[i] = linha !== null && sig[i] !== null ? linha - (sig[i] as number) : null;
        },
      };
    },
  },
  {
    tipo: "stochrsi",
    nome: "RSI Estocástico",
    descricao: "Estocástico aplicado ao RSI (0 a 100).",
    categoria: "Momento",
    painel: "proprio",
    niveis: [20, 80],
    entradas: [
      { chave: "rsi", rotulo: "Período do RSI", padrao: 14, min: 1, max: 400, passo: 1 },
      { chave: "estoc", rotulo: "Período do estocástico", padrao: 14, min: 1, max: 400, passo: 1 },
      { chave: "k", rotulo: "Suavização %K", padrao: 3, min: 1, max: 100, passo: 1 },
      { chave: "d", rotulo: "Suavização %D", padrao: 3, min: 1, max: 100, passo: 1 },
      fonteEntrada(),
    ],
    saidas: [
      { chave: "k", rotulo: "%K", cor: COR.azul, tipo: "linha" },
      { chave: "d", rotulo: "%D", cor: COR.laranja, tipo: "linha" },
    ],
    criar: (e) => {
      const pr = n(e, "rsi", 14);
      const pe = n(e, "estoc", 14);
      const pk = n(e, "k", 3);
      const pd = n(e, "d", 3);
      const f = s(e, "fonte", "close");
      const rsi: Serie = [];
      const bruto: Serie = [];
      const passoRsi = criarRsi(pr, f);
      return {
        passo: (k, i, out) => {
          passoRsi(k, rsi, i);
          // %K bruto: posição do RSI na faixa das últimas `pe` leituras.
          const ini = i - pe + 1;
          let ok = ini >= 0;
          let mn = Infinity;
          let mx = -Infinity;
          for (let j = Math.max(ini, 0); ok && j <= i; j++) {
            const v = rsi[j];
            if (v === null || v === undefined) ok = false;
            else {
              mn = Math.min(mn, v);
              mx = Math.max(mx, v);
            }
          }
          bruto[i] = ok ? (mx === mn ? 0 : (((rsi[i] as number) - mn) / (mx - mn)) * 100) : null;
          const kk = arr(out, "k");
          smaPasso(kk, i, pk, (j) => bruto[j] ?? null);
          smaPasso(arr(out, "d"), i, pd, (j) => kk[j] ?? null);
        },
      };
    },
  },
  {
    tipo: "atr",
    nome: "Faixa média real (ATR)",
    descricao: "Volatilidade média (Wilder).",
    categoria: "Volatilidade",
    painel: "proprio",
    entradas: [per("Período", 14)],
    saidas: [{ chave: "atr", rotulo: "ATR", cor: COR.laranja, tipo: "linha" }],
    criar: (e) => {
      const p = n(e, "periodo", 14);
      return { passo: (k, i, out) => rmaPasso(arr(out, "atr"), i, p, (j) => trueRange(k, j)) };
    },
  },
  {
    tipo: "obv",
    nome: "Volume em balanço (OBV)",
    descricao: "Soma o volume nas altas e subtrai nas baixas.",
    categoria: "Volume",
    painel: "proprio",
    entradas: [],
    saidas: [{ chave: "obv", rotulo: "OBV", cor: COR.azul, tipo: "linha" }],
    criar: () => ({
      passo: (k, i, out) => {
        const o = arr(out, "obv");
        if (i === 0) {
          o[0] = 0;
          return;
        }
        const d = k[i]!.c - k[i - 1]!.c;
        o[i] = (o[i - 1] as number) + (d > 0 ? k[i]!.v : d < 0 ? -k[i]!.v : 0);
      },
    }),
  },
  {
    tipo: "volume",
    nome: "Volume com média",
    descricao: "Volume por barra e sua média móvel.",
    categoria: "Volume",
    painel: "proprio",
    entradas: [per("Período da média", 20)],
    saidas: [
      { chave: "volume", rotulo: "Volume", cor: COR.verde, tipo: "histograma" },
      { chave: "media", rotulo: "Média", cor: COR.ouro, tipo: "linha" },
    ],
    criar: (e) => {
      const p = n(e, "periodo", 20);
      return {
        passo: (k, i, out) => {
          arr(out, "volume")[i] = k[i]!.v;
          smaPasso(arr(out, "media"), i, p, (j) => k[j]!.v);
        },
      };
    },
  },
  {
    tipo: "ichimoku",
    nome: "Nuvem de Ichimoku",
    descricao: "Tenkan, Kijun, Senkou A/B (deslocadas) e Chikou.",
    categoria: "Tendência",
    painel: "preco",
    entradas: [
      { chave: "tenkan", rotulo: "Tenkan", padrao: 9, min: 1, max: 400, passo: 1 },
      { chave: "kijun", rotulo: "Kijun", padrao: 26, min: 1, max: 400, passo: 1 },
      { chave: "senkouB", rotulo: "Senkou B", padrao: 52, min: 1, max: 400, passo: 1 },
      { chave: "deslocamento", rotulo: "Deslocamento", padrao: 26, min: 1, max: 100, passo: 1 },
    ],
    saidas: [
      { chave: "tenkan", rotulo: "Tenkan", cor: COR.azul, tipo: "linha" },
      { chave: "kijun", rotulo: "Kijun", cor: COR.vermelho, tipo: "linha" },
      { chave: "senkouA", rotulo: "Senkou A", cor: COR.verde, tipo: "linha", projetada: true },
      { chave: "senkouB", rotulo: "Senkou B", cor: COR.laranja, tipo: "linha", projetada: true },
      { chave: "chikou", rotulo: "Chikou", cor: COR.roxo, tipo: "linha", deslocada: true },
    ],
    criar: (e) => {
      const pt = n(e, "tenkan", 9);
      const pk = n(e, "kijun", 26);
      const pb = n(e, "senkouB", 52);
      const d = n(e, "deslocamento", 26);
      const meio = (k: CandleNumerico[], i: number, p: number) => {
        const h = extremo(k, i, p, "h");
        const l = extremo(k, i, p, "l");
        return h === null || l === null ? null : (h + l) / 2;
      };
      const a: Serie = [];
      const b: Serie = [];
      return {
        projecao: () => {
          const n = a.length;
          const fut = (src: Serie): Serie => Array.from({ length: d }, (_, j) => (n - d + j >= 0 ? (src[n - d + j] ?? null) : null));
          return { senkouA: fut(a), senkouB: fut(b) };
        },
        passo: (k, i, out) => {
          const t = meio(k, i, pt);
          const kj = meio(k, i, pk);
          arr(out, "tenkan")[i] = t;
          arr(out, "kijun")[i] = kj;
          a[i] = t !== null && kj !== null ? (t + kj) / 2 : null;
          b[i] = meio(k, i, pb);
          // Senkou: calculadas em i, desenhadas `d` barras à frente (aqui, no índice i da série deslocada).
          arr(out, "senkouA")[i] = i - d >= 0 ? (a[i - d] ?? null) : null;
          arr(out, "senkouB")[i] = i - d >= 0 ? (b[i - d] ?? null) : null;
          // Chikou: o fechamento de agora desenhado `d` barras atrás.
          const ch = arr(out, "chikou");
          ch[i] = null;
          if (i - d >= 0) ch[i - d] = k[i]!.c;
        },
      };
    },
  },
  {
    tipo: "supertrend",
    nome: "SuperTrend",
    descricao: "Linha de tendência baseada no ATR.",
    categoria: "Tendência",
    painel: "preco",
    entradas: [per("Período do ATR", 10), { chave: "mult", rotulo: "Multiplicador", padrao: 3, min: 0.5, max: 20, passo: 0.1 }],
    saidas: [
      { chave: "alta", rotulo: "Alta", cor: COR.verde, tipo: "linha" },
      { chave: "baixa", rotulo: "Baixa", cor: COR.vermelho, tipo: "linha" },
    ],
    criar: (e) => {
      const p = n(e, "periodo", 10);
      const m = n(e, "mult", 3);
      const atr: Serie = [];
      const fu: number[] = [];
      const fl: number[] = [];
      const dir: number[] = [];
      return {
        passo: (k, i, out) => {
          rmaPasso(atr, i, p, (j) => trueRange(k, j));
          const alta = arr(out, "alta");
          const baixa = arr(out, "baixa");
          if (atr[i] === null) {
            alta[i] = baixa[i] = null;
            return;
          }
          const hl2 = (k[i]!.h + k[i]!.l) / 2;
          const bu = hl2 + m * (atr[i] as number);
          const bl = hl2 - m * (atr[i] as number);
          if (atr[i - 1] === null || atr[i - 1] === undefined) {
            fu[i] = bu;
            fl[i] = bl;
            dir[i] = 1;
          } else {
            const pc = k[i - 1]!.c;
            fu[i] = bu < fu[i - 1]! || pc > fu[i - 1]! ? bu : fu[i - 1]!;
            fl[i] = bl > fl[i - 1]! || pc < fl[i - 1]! ? bl : fl[i - 1]!;
            dir[i] = dir[i - 1]! === 1 ? (k[i]!.c < fl[i]! ? -1 : 1) : k[i]!.c > fu[i]! ? 1 : -1;
          }
          alta[i] = dir[i] === 1 ? fl[i]! : null;
          baixa[i] = dir[i] === -1 ? fu[i]! : null;
        },
      };
    },
  },
];

export const DEF: Record<TipoIndicador, DefIndicador> = Object.fromEntries(CATALOGO.map((d) => [d.tipo, d])) as Record<TipoIndicador, DefIndicador>;
export const CATEGORIAS: Categoria[] = ["Tendência", "Momento", "Volatilidade", "Volume"];

/** Cálculo em lote (testes e carga inicial): equivale a aplicar as barras uma a uma. */
export function calcular(tipo: TipoIndicador, entradas: Entradas, candles: CandleNumerico[]): Saidas {
  const calc = DEF[tipo].criar(entradas);
  const out: Saidas = {};
  for (let i = 0; i < candles.length; i++) calc.passo(candles, i, out);
  return out;
}
