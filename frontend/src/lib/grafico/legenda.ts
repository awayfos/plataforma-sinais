// Legenda do gráfico como no TradingView: A M m F, variação contra o fechamento anterior, amplitude e volume.
import type { Candle } from "@/lib/api/tipos";
import { numero } from "@/lib/candles";

export interface ResumoLegenda {
  o: number;
  h: number;
  l: number;
  c: number;
  v: number;
  /** Fechamento − fechamento da barra anterior (sem anterior: − abertura). */
  variacao: number;
  variacaoPct: number;
  /** (máxima − mínima) / mínima, em %. */
  amplitudePct: number;
  alta: boolean;
  parcial: boolean;
}

export function resumoLegenda(k: Candle | null | undefined, anterior?: Candle | null): ResumoLegenda | null {
  if (!k) return null;
  const o = numero(k.o);
  const h = numero(k.h);
  const l = numero(k.l);
  const c = numero(k.c);
  const base = anterior ? numero(anterior.c) : o;
  const variacao = c - base;
  return {
    o,
    h,
    l,
    c,
    v: numero(k.v),
    variacao,
    variacaoPct: base ? (variacao / base) * 100 : 0,
    amplitudePct: l ? ((h - l) / l) * 100 : 0,
    alta: c >= o,
    parcial: k.parcial === true,
  };
}

/** Barra de mesmo t e a anterior a ela, por busca binária (série em ordem de t). */
export function barraEAnterior<T extends Candle>(lista: readonly T[], t: number): { k: T; anterior: T | null } | null {
  let lo = 0;
  let hi = lista.length - 1;
  while (lo <= hi) {
    const meio = (lo + hi) >> 1;
    const x = lista[meio]!.t;
    if (x === t) return { k: lista[meio]!, anterior: meio > 0 ? lista[meio - 1]! : null };
    if (x < t) lo = meio + 1;
    else hi = meio - 1;
  }
  return null;
}
