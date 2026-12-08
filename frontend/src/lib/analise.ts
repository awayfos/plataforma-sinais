import type { Analise } from "@/lib/api/tipos";

export type LadoPressao = "compradores" | "vendedores" | "equilibrio";

/** Faixa em volta de 50% tratada como equilíbrio (±5 p.p.). */
export const EQUILIBRIO_PRESSAO = 0.05;

/**
 * Parcela compradora do volume agressor, de 0 a 1 (0,5 = equilíbrio). Usa o campo novo do
 * contrato; em payloads antigos converte o saldo (-1..1) de `pressao_compradora`.
 */
export function parcelaCompradora(volume: Analise["volume"]): number | null {
  const parcela = volume.parcela_compradora;
  if (parcela !== undefined && parcela !== null && Number.isFinite(parcela)) return parcela;
  const saldo = volume.pressao_compradora;
  if (saldo === null || saldo === undefined || !Number.isFinite(saldo)) return null;
  return (Math.max(-1, Math.min(1, saldo)) + 1) / 2;
}

export function ladoDaPressao(parcela: number): LadoPressao {
  if (parcela > 0.5 + EQUILIBRIO_PRESSAO) return "compradores";
  if (parcela < 0.5 - EQUILIBRIO_PRESSAO) return "vendedores";
  return "equilibrio";
}

export const ROTULO_PRESSAO: Record<LadoPressao, string> = {
  compradores: "compradores dominando",
  vendedores: "vendedores dominando",
  equilibrio: "equilíbrio",
};

const IMPULSO_FORTE = 0.5;

/** Impulso e desaceleração numa frase só (mesma regra do backend; `desaceleracao` < 0 = perdendo força). */
export function fasePriceAction(pa: Analise["price_action"]): string | null {
  if (pa.fase) return pa.fase;
  if (pa.impulso === null || !Number.isFinite(pa.impulso)) return null;
  const forte = pa.impulso >= IMPULSO_FORTE;
  const perdendo = pa.desaceleracao !== null && pa.desaceleracao < 0;
  if (forte) return perdendo ? "Impulso forte perdendo força" : "Impulso forte";
  return perdendo ? "Impulso fraco perdendo força" : "Impulso fraco";
}
