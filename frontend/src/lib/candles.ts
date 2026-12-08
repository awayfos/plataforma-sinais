import type { Candle, TempoGrafico } from "./api/tipos";

/** Junta um candle ao vivo à série: substitui o de mesmo t, anexa um novo, ignora um atrasado. */
export function mesclarCandle<T extends Candle>(lista: T[], novo: T): T[] {
  const ultimo = lista.at(-1);
  if (!ultimo) return [novo];
  if (novo.t === ultimo.t) return [...lista.slice(0, -1), novo];
  if (novo.t > ultimo.t) return [...lista, novo];
  return lista;
}

export function numero(v: string | number): number {
  return typeof v === "number" ? v : Number(v);
}

/** Tempos gráficos cujas barras representam um dia ou mais (abrem 00:00 UTC). */
export const TEMPOS_DIARIOS: readonly TempoGrafico[] = ["1d", "1w"];

/**
 * Instante (s) usado no eixo do gráfico: o próprio UTC, em todos os tempos gráficos. O fuso (Brasília no
 * intradiário, a data UTC no diário/semanal, como a Binance) fica só nos rótulos (lib/grafico/fuso.ts), então
 * dados, marcações de sinais e desenhos usam o mesmo instante sem deslocar nada (B11).
 * `tempo` fica na assinatura para os chamadores não dependerem dessa regra.
 */
export function tempoDoGrafico(ms: number, tempo?: TempoGrafico): number {
  void tempo;
  return Math.floor(ms / 1000);
}

/** Segunda-feira 1970-01-05 00:00 UTC: a semana da Binance começa na segunda. */
const SEGUNDA_MS = 4 * 86_400_000;

/** Abertura da barra que contém `ms` (semana na segunda 00:00 UTC; os demais múltiplos da duração). */
export function aberturaBarra(ms: number, tempo: TempoGrafico): number {
  const d = DURACAO[tempo];
  const base = tempo === "1w" ? SEGUNDA_MS : 0;
  return ms - ((((ms - base) % d) + d) % d);
}

/** Candle da legenda: o do cursor se for da série exibida; senão, o último. */
export function legendaVisivel<T extends Candle>(foco: { chave: string; candle: T } | null, chave: string, candles: T[]): T | null {
  if (foco && foco.chave === chave) return foco.candle;
  return candles.at(-1) ?? null;
}

const MINUTO = 60_000;
const DURACAO: Record<TempoGrafico, number> = {
  "1m": MINUTO,
  "3m": 3 * MINUTO,
  "5m": 5 * MINUTO,
  "15m": 15 * MINUTO,
  "30m": 30 * MINUTO,
  "1h": 60 * MINUTO,
  "4h": 240 * MINUTO,
  "1d": 1_440 * MINUTO,
  "1w": 10_080 * MINUTO,
};

/** Duração de uma barra do tempo gráfico, em ms (a barra de t fecha em t + duração). */
export function duracaoTempo(tempo: TempoGrafico): number {
  return DURACAO[tempo];
}

/**
 * Próximo fechamento de barra depois de `agora`, a partir da barra mais recente (de abertura `t`). Sem tick
 * novo (mercado parado, oficial atrasado), a contagem avança sozinha para o próximo período pelo relógio,
 * em vez de parar em 00:00.
 */
export function proximoFechamento(t: number, duracao: number, agora: number): number {
  const fecha = t + duracao;
  if (agora < fecha) return fecha;
  return fecha + (Math.floor((agora - fecha) / duracao) + 1) * duracao;
}
