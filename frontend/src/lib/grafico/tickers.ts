// Estatísticas de 24 h por ativo (REST no início, canal `ticker:SIMB` depois). Como lib/precos.ts: os
// componentes leem com useSyncExternalStore e só o número na tela re-renderiza.
import type { Ticker24h } from "@/lib/api/tipos";

const tickers = new Map<string, Ticker24h>();
const ouvintes = new Set<() => void>();

/** Guarda o mais novo (um REST atrasado não sobrescreve o canal). */
export function publicarTicker(t: Ticker24h): void {
  const atual = tickers.get(t.simbolo);
  if (atual && atual.t > t.t) return;
  tickers.set(t.simbolo, t);
  for (const fn of [...ouvintes]) fn();
}

export function lerTicker(simbolo: string): Ticker24h | undefined {
  return tickers.get(simbolo);
}

export function assinarTickers(fn: () => void): () => void {
  ouvintes.add(fn);
  return () => ouvintes.delete(fn);
}

/** Só para testes. */
export function redefinirTickers(): void {
  tickers.clear();
}
