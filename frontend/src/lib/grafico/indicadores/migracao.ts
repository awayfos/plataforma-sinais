// Indicadores do layout: perfil padrão 15m para quem não tem nada salvo e migração dos interruptores
// legados (`layout.indicadores` + `layout.configIndicadores`) para instâncias. Funções puras: nunca gravam,
// nunca sobrescrevem instâncias salvas.
import type { IndicadoresGrafico, LayoutUsuario } from "@/lib/api/tipos";
import { normalizarConfig, type ConfigIndicadores } from "../configIndicadores";
import { novaInstancia, validarInstancias, MAX_INSTANCIAS, type InstanciaIndicador } from "./instancias";

/**
 * Perfil "15m" (padrão para todos): pensado para expirações binárias de 15 minutos. O cliente não
 * especificou a lista (ver docs/fases/fase-17-grafico-fase-b.md); a escolha é editável pelo usuário.
 * Bollinger vem oculto (disponível no olho da legenda).
 */
export function perfilPadrao15m(): InstanciaIndicador[] {
  const ema = (id: string, periodo: number, cor: string) => {
    const i = novaInstancia("ema", id);
    i.entradas.periodo = periodo;
    i.estilo.cores.ema = cor;
    return i;
  };
  const boll = novaInstancia("bollinger", "p15-bb");
  boll.oculto = true;
  return [ema("p15-ema9", 9, "#d6ad5c"), ema("p15-ema21", 21, "#5aa9e6"), novaInstancia("vwap", "p15-vwap"), novaInstancia("rsi", "p15-rsi"), boll];
}

export const PERFIL_15M: InstanciaIndicador[] = perfilPadrao15m();

/** Padrão que os interruptores legados tinham quando nada estava salvo. */
const LEGADO_PADRAO: IndicadoresGrafico = { ema: true, bollinger: false, vwap: false, rsi: true, macd: false };

/** Converte o estado legado (interruptores + períodos/cores) em instâncias. */
export function migrarLegado(indicadores: unknown, configuracao: unknown): InstanciaIndicador[] {
  const ind = { ...LEGADO_PADRAO, ...(indicadores && typeof indicadores === "object" ? (indicadores as Partial<IndicadoresGrafico>) : {}) };
  const c: ConfigIndicadores = normalizarConfig(configuracao);
  const r: InstanciaIndicador[] = [];
  if (ind.ema === true) {
    for (const [id, periodo, cor] of [["leg-ema-rapida", c.emaRapida, c.cores.emaRapida], ["leg-ema-lenta", c.emaLenta, c.cores.emaLenta]] as const) {
      const i = novaInstancia("ema", id);
      i.entradas.periodo = periodo;
      i.estilo.cores.ema = cor;
      r.push(i);
    }
  }
  if (ind.bollinger === true) {
    const i = novaInstancia("bollinger", "leg-bb");
    i.entradas.periodo = c.bbPeriodo;
    i.entradas.desvios = c.bbDesvios;
    for (const k of Object.keys(i.estilo.cores)) i.estilo.cores[k] = c.cores.bollinger;
    r.push(i);
  }
  if (ind.vwap === true) {
    const i = novaInstancia("vwap", "leg-vwap");
    i.estilo.cores.vwap = c.cores.vwap;
    r.push(i);
  }
  if (ind.rsi === true) {
    const i = novaInstancia("rsi", "leg-rsi");
    i.entradas.periodo = c.rsiPeriodo;
    i.estilo.cores.rsi = c.cores.rsi;
    r.push(i);
  }
  if (ind.macd === true) {
    const i = novaInstancia("macd", "leg-macd");
    i.entradas.rapida = c.macdRapida;
    i.entradas.lenta = c.macdLenta;
    i.entradas.sinal = c.macdSinal;
    r.push(i);
  }
  return validarInstancias(r);
}

export type OrigemIndicadores = "perfil15m" | "legado" | "salvo" | "salvo+legado";

export interface IndicadoresResolvidos {
  instancias: InstanciaIndicador[];
  origem: OrigemIndicadores;
  /** Indicadores legados que não couberam no limite de instâncias: o layout mantém as chaves legadas até haver espaço. */
  pendentes: number;
}

const mesma = (a: InstanciaIndicador, b: InstanciaIndicador) => a.tipo === b.tipo && JSON.stringify(a.entradas) === JSON.stringify(b.entradas);

/**
 * Decide as instâncias a exibir:
 * - há `instanciasIndicadores` salvas (mesmo vazias) e a migração ainda não foi marcada: valem, mais o estado legado
 *   efetivo (padrões antigos EMA e RSI + `indicadores` + `configIndicadores`, como a versão anterior exibia), sem duplicar;
 * - só há estado legado salvo: é migrado;
 * - nada salvo (usuário novo ou sem layout de indicadores): perfil 15m.
 * Nunca descarta dado do usuário: o que não cabe no limite fica em `pendentes`.
 */
export function resolverIndicadores(layout: LayoutUsuario): IndicadoresResolvidos {
  const temLegado = layout.indicadores !== undefined || layout.configIndicadores !== undefined;
  if (Array.isArray(layout.instanciasIndicadores)) {
    const salvas = validarInstancias(layout.instanciasIndicadores);
    if (layout.indicadoresMigrados === true) return { instancias: salvas, origem: "salvo", pendentes: 0 };
    const ids = new Set(salvas.map((s) => s.id));
    const novas = migrarLegado(layout.indicadores, layout.configIndicadores).filter((n) => !ids.has(n.id) && !salvas.some((s) => mesma(s, n)));
    if (novas.length === 0) return { instancias: salvas, origem: "salvo", pendentes: 0 };
    const vaga = Math.max(0, MAX_INSTANCIAS - salvas.length);
    return { instancias: [...salvas, ...novas.slice(0, vaga)], origem: "salvo+legado", pendentes: Math.max(0, novas.length - vaga) };
  }
  if (temLegado) {
    const todas = migrarLegado(layout.indicadores, layout.configIndicadores);
    return { instancias: todas.slice(0, MAX_INSTANCIAS), origem: "legado", pendentes: Math.max(0, todas.length - MAX_INSTANCIAS) };
  }
  return { instancias: perfilPadrao15m(), origem: "perfil15m", pendentes: 0 };
}
