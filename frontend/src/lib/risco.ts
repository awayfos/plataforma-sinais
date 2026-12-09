// Gestão de risco: cálculos puros (equilíbrio, valor esperado, tamanho de posição, Wilson).
// Sem martingale: o tamanho da posição é sempre um % fixo da banca atual.

/** Payout operacional padrão (fração), espelho de PAYOUT_PADRAO do backend: vale até a tabela do admin ser cadastrada. */
export const PAYOUT_PADRAO = 0.86;

/** Taxa de acerto mínima para empatar com o payout (fração): 1 / (1 + payout). */
export function equilibrio(payout: number): number | null {
  if (!Number.isFinite(payout) || payout <= 0 || payout > 1) return null;
  return 1 / (1 + payout);
}

/** Resultado médio por operação, em fração do valor apostado: p × payout − (1 − p). */
export function valorEsperado(taxa: number, payout: number): number {
  return taxa * payout - (1 - taxa);
}

/** Valor sugerido (centavos) = banca × risco%. Nunca negativo, nunca dobrado após perda. */
export function tamanhoPosicao(bancaCentavos: number, riscoPct: number): number {
  if (!Number.isFinite(bancaCentavos) || bancaCentavos <= 0 || !Number.isFinite(riscoPct) || riscoPct <= 0) return 0;
  return Math.round((bancaCentavos * riscoPct) / 100);
}

/** Intervalo de Wilson 95% (z = 1,96), o mesmo do backend. */
export function wilson(acertos: number, n: number, z = 1.959963984540054): [number, number] | null {
  if (n <= 0) return null;
  const p = acertos / n;
  const den = 1 + (z * z) / n;
  const centro = (p + (z * z) / (2 * n)) / den;
  const margem = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n))) / den;
  return [centro - margem, centro + margem];
}

export const AVISO_MARTINGALE =
  "Não use martingale (dobrar o valor depois de uma perda). Com taxa de acerto abaixo do equilíbrio, dobrar só acelera a perda da banca, e uma sequência normal de derrotas pode zerá-la.";
