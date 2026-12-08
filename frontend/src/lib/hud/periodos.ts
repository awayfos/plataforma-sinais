import type { TempoGrafico } from "@/lib/api/tipos";
import { duracaoTempo } from "@/lib/candles";

export const PERIODOS = ["1D", "5D", "1M", "3M", "6M", "YTD", "1A", "Tudo"] as const;
export type Periodo = (typeof PERIODOS)[number];

const DIA = 86_400_000;
const DIAS: Partial<Record<Periodo, number>> = { "1D": 1, "5D": 5, "1M": 30, "3M": 91, "6M": 182, "1A": 365 };

/** Instante inicial (ms) da janela do preset, terminando em `fimMs`; `null` = mostrar tudo. */
export function inicioDoPeriodo(p: Periodo, fimMs: number): number | null {
  if (p === "Tudo") return null;
  if (p === "YTD") return Date.UTC(new Date(fimMs).getUTCFullYear(), 0, 1);
  return fimMs - DIAS[p]! * DIA;
}

/** Tempo gráfico sugerido para o preset caber em ~500 barras. */
export function tempoSugerido(p: Periodo): TempoGrafico {
  switch (p) {
    case "1D":
      return "5m";
    case "5D":
      return "30m";
    case "1M":
      return "4h";
    case "3M":
    case "6M":
    case "YTD":
      return "1d";
    default:
      return "1w";
  }
}

/** Faixa de barras aceitável para um preset no tempo gráfico atual (fora dela, troca para o sugerido). */
export const BARRAS_MIN = 7;
export const BARRAS_MAX = 1500;

/** Quantas barras do `tempo` cabem no preset terminando em `fimMs`; null em "Tudo". */
export function barrasDoPeriodo(p: Periodo, tempo: TempoGrafico, fimMs: number): number | null {
  const ini = inicioDoPeriodo(p, fimMs);
  return ini === null ? null : Math.ceil((fimMs - ini) / duracaoTempo(tempo));
}

/** Mantém o tempo gráfico atual quando o preset dá entre 7 e 1500 barras (1D, 1W ou intradiário); senão, o sugerido. */
export function tempoParaPeriodo(p: Periodo, atual: TempoGrafico, fimMs: number): TempoGrafico {
  if (p === "Tudo") return atual;
  const n = barrasDoPeriodo(p, atual, fimMs)!;
  return n >= BARRAS_MIN && n <= BARRAS_MAX ? atual : tempoSugerido(p);
}

/** O histórico carregado ainda não alcança o início do preset (precisa de mais páginas)? */
export function precisaMaisHistorico(p: Periodo, primeiraT: number, fimMs: number): boolean {
  const ini = inicioDoPeriodo(p, fimMs);
  return ini !== null && primeiraT > ini;
}

/**
 * Faixa lógica visível do preset. Se o histórico é mais curto que o preset, mostra tudo (`curto`: o chamador
 * avisa). `null` em "Tudo" (ajustar ao conteúdo).
 */
export function faixaDoPeriodo(p: Periodo, tempos: number[]): { from: number; to: number; curto: boolean } | null {
  const ultimo = tempos.at(-1);
  if (ultimo === undefined) return null;
  const ini = inicioDoPeriodo(p, ultimo);
  if (ini === null) return null;
  const i = tempos.findIndex((t) => t >= ini);
  const curto = tempos[0]! > ini;
  return { from: Math.max(i, 0) - 1, to: tempos.length - 1 + 6, curto };
}
