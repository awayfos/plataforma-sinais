// Ímã do cursor: no modo ímã o cursor e os cliques de desenho grudam no OHLC da barra mais próxima.

export interface Ohlc {
  o: number;
  h: number;
  l: number;
  c: number;
}

/** Preço do OHLC mais perto de `preco` (empate: o primeiro na ordem A, M, m, F). */
export function precoMagnetico(preco: number, k: Ohlc): number {
  let melhor = k.o;
  for (const v of [k.h, k.l, k.c]) if (Math.abs(v - preco) < Math.abs(melhor - preco)) melhor = v;
  return melhor;
}

/**
 * Só gruda se o OHLC estiver a até `raioPx` pixels do cursor (como o "ímã fraco" do TradingView).
 * `paraY` converte preço em coordenada; null = fora da escala.
 */
export function precoMagneticoProximo(
  preco: number,
  y: number,
  k: Ohlc,
  paraY: (p: number) => number | null,
  raioPx = 12,
): number {
  const alvo = precoMagnetico(preco, k);
  const ya = paraY(alvo);
  return ya !== null && Math.abs(ya - y) <= raioPx ? alvo : preco;
}

/** Modo do cursor do Lightweight Charts: 0 Normal, 3 MagnetOHLC (`CrosshairMode`). */
export function modoCursor(ima: boolean): 0 | 3 {
  return ima ? 3 : 0;
}
