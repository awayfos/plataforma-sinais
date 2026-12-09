// Ímã e restrições do ponteiro ao desenhar: grudar no OHLC (Ctrl alterna) e Shift para horizontal.
import type { Ancora } from "@/lib/api/tipos";
import { precoMagneticoProximo, type Ohlc } from "./ima";

/** O ímã vale quando está ligado, exceto com Ctrl apertado (que o inverte, como no TradingView). */
export function imaAtivo(ligado: boolean, ctrl: boolean): boolean {
  return ligado !== ctrl;
}

/** Preço aderido ao OHLC da barra sob o cursor (se o ímã estiver ativo e o OHLC estiver perto). */
export function precoAderido(
  preco: number,
  y: number,
  k: Ohlc | undefined,
  paraY: (p: number) => number | null,
  ativo: boolean,
  raioPx = 14,
): number {
  if (!ativo || !k) return preco;
  return precoMagneticoProximo(preco, y, k, paraY, raioPx);
}

/** Shift: a âncora fica no mesmo preço da outra ponta (linha horizontal). */
export function restringirHorizontal(nova: Ancora, origem: Ancora | null, shift: boolean): Ancora {
  return shift && origem ? { t: nova.t, preco: origem.preco } : nova;
}
