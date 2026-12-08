// Lacunas de coleta no gráfico: o REST não manda períodos sem nenhum minuto; o eixo do Lightweight Charts é
// por índice e colaria as barras vizinhas (o "degrau"). Aqui se acham os buracos para desenhar a marcação.
import type { Candle } from "@/lib/api/tipos";

export interface Lacuna {
  /** Abertura da última barra antes do buraco. */
  depois: number;
  /** Abertura da primeira barra depois do buraco. */
  antes: number;
  /** Quantos períodos faltam. */
  periodos: number;
}

/** Buracos entre barras consecutivas (diferença de t maior que a duração). 1w: semanas inteiras. */
export function acharLacunas(candles: readonly Candle[], duracao: number): Lacuna[] {
  const saida: Lacuna[] = [];
  for (let i = 1; i < candles.length; i++) {
    const a = candles[i - 1]!.t;
    const b = candles[i]!.t;
    const periodos = Math.round((b - a) / duracao) - 1;
    if (periodos >= 1) saida.push({ depois: a, antes: b, periodos });
  }
  return saida;
}

/** Barra montada com menos minutos que o período (campo `parcial` do REST/WS). */
export function ehParcial(k: Candle): boolean {
  return k.parcial === true;
}
