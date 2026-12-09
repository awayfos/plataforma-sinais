// Instâncias de indicadores no gráfico (várias do mesmo tipo, cada uma com entradas, estilo e visibilidade
// próprios), salvas no layout do usuário.
import type { TempoGrafico } from "@/lib/api/tipos";
import { TEMPOS_GRAFICOS } from "@/lib/api/tipos";
import { DEF, FONTES, type DefIndicador, type Entradas, type TipoIndicador } from "./catalogo";

export interface EstiloInstancia {
  cores: Record<string, string>;
  espessuras: Record<string, number>;
  /** Linha ligada/desligada por saída. */
  visiveis: Record<string, boolean>;
  /** Níveis editáveis (RSI 30/70). */
  niveis?: number[];
}
export interface InstanciaIndicador {
  id: string;
  tipo: TipoIndicador;
  entradas: Entradas;
  estilo: EstiloInstancia;
  /** Oculta no gráfico sem remover (olho da legenda). */
  oculto?: boolean;
  /** Só aparece nestes tempos gráficos (ausente = todos). */
  tempos?: TempoGrafico[];
}

export const MAX_INSTANCIAS = 20;
const COR = /^#[0-9a-f]{6}$/i;

export function entradasPadrao(def: DefIndicador): Entradas {
  return Object.fromEntries(def.entradas.map((e) => [e.chave, e.padrao]));
}

export function estiloPadrao(def: DefIndicador): EstiloInstancia {
  return {
    cores: Object.fromEntries(def.saidas.map((s) => [s.chave, s.cor])),
    espessuras: Object.fromEntries(def.saidas.map((s) => [s.chave, 1])),
    visiveis: Object.fromEntries(def.saidas.map((s) => [s.chave, true])),
    ...(def.niveis ? { niveis: [...def.niveis] } : {}),
  };
}

export function novaInstancia(tipo: TipoIndicador, id: string): InstanciaIndicador {
  const def = DEF[tipo];
  return { id, tipo, entradas: entradasPadrao(def), estilo: estiloPadrao(def) };
}

/** Corrige entradas fora do limite (preso ao limite) ou inválidas (padrão); MACD/Ichimoku mantêm a ordem. */
export function normalizarEntradas(tipo: TipoIndicador, bruto: unknown): Entradas {
  const def = DEF[tipo];
  const o = (bruto && typeof bruto === "object" ? bruto : {}) as Record<string, unknown>;
  const r: Entradas = {};
  for (const e of def.entradas) {
    const v = o[e.chave];
    if (e.opcoes) r[e.chave] = typeof v === "string" && e.opcoes.includes(v) ? v : (e.padrao as string);
    else {
      const x = typeof v === "number" ? v : typeof v === "string" && v.trim() !== "" ? Number(v) : NaN;
      let n = Number.isFinite(x) ? x : (e.padrao as number);
      n = Math.min(e.max ?? Infinity, Math.max(e.min ?? -Infinity, n));
      r[e.chave] = e.passo && e.passo >= 1 ? Math.round(n) : Math.round(n * 10) / 10;
    }
  }
  if (tipo === "macd") {
    const rapida = r.rapida as number;
    const lenta = r.lenta as number;
    if (rapida >= lenta) {
      r.rapida = Math.min(rapida, lenta);
      r.lenta = rapida === lenta ? lenta + 1 : rapida;
      if (rapida > lenta) r.rapida = lenta;
    }
  }
  return r;
}

function normalizarEstilo(def: DefIndicador, bruto: unknown): EstiloInstancia {
  const base = estiloPadrao(def);
  const o = (bruto && typeof bruto === "object" ? bruto : {}) as Record<string, unknown>;
  const mapa = (v: unknown) => (v && typeof v === "object" ? (v as Record<string, unknown>) : {});
  for (const s of def.saidas) {
    const c = mapa(o.cores)[s.chave];
    if (typeof c === "string" && COR.test(c)) base.cores[s.chave] = c.toLowerCase();
    const w = mapa(o.espessuras)[s.chave];
    if (typeof w === "number" && w >= 1 && w <= 4) base.espessuras[s.chave] = Math.round(w);
    const v = mapa(o.visiveis)[s.chave];
    if (typeof v === "boolean") base.visiveis[s.chave] = v;
  }
  if (def.niveis && Array.isArray(o.niveis) && o.niveis.length === def.niveis.length && o.niveis.every((x) => typeof x === "number" && Number.isFinite(x))) {
    base.niveis = (o.niveis as number[]).map((x) => Math.min(1e9, Math.max(-1e9, x)));
  }
  return base;
}

/** Lê as instâncias do layout (livre no servidor): descarta o inválido, completa o que falta. */
export function validarInstancias(entrada: unknown): InstanciaIndicador[] {
  if (!Array.isArray(entrada)) return [];
  const ids = new Set<string>();
  const saida: InstanciaIndicador[] = [];
  for (const x of entrada) {
    if (!x || typeof x !== "object") continue;
    const o = x as Record<string, unknown>;
    if (typeof o.id !== "string" || !o.id || ids.has(o.id) || typeof o.tipo !== "string" || !(o.tipo in DEF)) continue;
    const tipo = o.tipo as TipoIndicador;
    const def = DEF[tipo];
    const inst: InstanciaIndicador = { id: o.id, tipo, entradas: normalizarEntradas(tipo, o.entradas), estilo: normalizarEstilo(def, o.estilo) };
    if (o.oculto === true) inst.oculto = true;
    if (Array.isArray(o.tempos)) {
      const t = o.tempos.filter((v): v is TempoGrafico => typeof v === "string" && (TEMPOS_GRAFICOS as readonly string[]).includes(v));
      if (t.length > 0 && t.length < TEMPOS_GRAFICOS.length) inst.tempos = t;
    }
    ids.add(o.id);
    saida.push(inst);
    if (saida.length >= MAX_INSTANCIAS) break;
  }
  return saida;
}

/** "EMA 21 close", "Bollinger 20 2 close", "RSI 14 close", "VWAP". */
export function rotuloInstancia(i: InstanciaIndicador): string {
  const nome: Record<TipoIndicador, string> = {
    ema: "EMA",
    sma: "SMA",
    bollinger: "BB",
    vwap: "VWAP",
    rsi: "RSI",
    macd: "MACD",
    stochrsi: "StochRSI",
    atr: "ATR",
    obv: "OBV",
    volume: "Volume",
    ichimoku: "Ichimoku",
    supertrend: "SuperTrend",
  };
  const partes = DEF[i.tipo].entradas.map((e) => String(i.entradas[e.chave] ?? e.padrao).replace(".", ","));
  return [nome[i.tipo], ...partes].join(" ");
}

/** Aparece no tempo gráfico atual? (visibilidade por tempo e VWAP só intradiário). */
export function visivelNoTempo(i: InstanciaIndicador, tempo: TempoGrafico, diario: boolean): boolean {
  if (DEF[i.tipo].soIntradiario && diario) return false;
  return !i.tempos || i.tempos.includes(tempo);
}

/** Troca a posição de dois osciladores na ordem dos painéis (mover para cima/baixo). Só mexe entre os de painel próprio. */
export function moverPainel(lista: InstanciaIndicador[], id: string, delta: -1 | 1): InstanciaIndicador[] {
  const proprios = lista.map((x, idx) => ({ x, idx })).filter((p) => DEF[p.x.tipo].painel === "proprio");
  const pos = proprios.findIndex((p) => p.x.id === id);
  const alvo = pos + delta;
  if (pos < 0 || alvo < 0 || alvo >= proprios.length) return lista;
  const copia = [...lista];
  const a = proprios[pos]!.idx;
  const b = proprios[alvo]!.idx;
  [copia[a], copia[b]] = [copia[b]!, copia[a]!];
  return copia;
}

export { FONTES };
