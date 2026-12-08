import type { TempoGrafico } from "@/lib/api/tipos";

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
