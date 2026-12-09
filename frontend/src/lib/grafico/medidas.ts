// Medidas dos desenhos (régua, tendência, Fibonacci, posição): variação %, barras, tempo, R:R.

/** Níveis do Fibonacci (0 no segundo ponto, 1 no primeiro). */
export const NIVEIS_FIB: readonly number[] = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];

/** Variação percentual de `de` para `para`; null se `de` for 0. */
export function variacaoPct(de: number, para: number): number | null {
  return de === 0 ? null : ((para - de) / Math.abs(de)) * 100;
}

/** Barras entre dois instantes (ms), com sinal. */
export function contarBarras(t1: number, t2: number, duracao: number): number {
  return duracao > 0 ? Math.round((t2 - t1) / duracao) : 0;
}

/** "45min", "3h 20min", "1d 2h". */
export function formatarDuracao(ms: number): string {
  const min = Math.floor(Math.abs(ms) / 60_000);
  const d = Math.floor(min / 1440);
  const h = Math.floor((min % 1440) / 60);
  const m = min % 60;
  if (d > 0) return h > 0 ? `${d}d ${h}h` : `${d}d`;
  if (h > 0) return m > 0 ? `${h}h ${m}min` : `${h}h`;
  return `${m}min`;
}

const pct = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** "+1,23%" / "-0,50%". */
export function formatarPct(v: number): string {
  return `${v < 0 ? "-" : "+"}${pct.format(Math.abs(v))}%`;
}

/** Preço no nível do Fibonacci: 0 = `b`, 1 = `a`. */
export function precoFib(a: number, b: number, nivel: number): number {
  return b + (a - b) * nivel;
}

/** Relação ganho/risco (alvo ÷ stop, a partir da entrada); null se o stop for igual à entrada. */
export function razaoRR(entrada: number, stop: number, alvo: number): number | null {
  const risco = Math.abs(entrada - stop);
  return risco === 0 ? null : Math.abs(alvo - entrada) / risco;
}
