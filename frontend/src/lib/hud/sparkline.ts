/** Caminho SVG (M/L) de uma série; `null` com menos de 2 pontos. Eixo Y invertido, com 2 px de folga. */
export function caminhoSparkline(valores: readonly number[], largura: number, altura: number): string | null {
  const v = valores.filter((x) => Number.isFinite(x));
  if (v.length < 2) return null;
  const min = Math.min(...v);
  const max = Math.max(...v);
  const folga = 2;
  const util = altura - 2 * folga;
  const passo = largura / (v.length - 1);
  return v
    .map((x, i) => {
      const y = max === min ? altura / 2 : folga + util * (1 - (x - min) / (max - min));
      return `${i === 0 ? "M" : "L"}${(i * passo).toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
}

/** Posição (0–1) de `valor` entre `min` e `max`, limitada; faixa sem amplitude fica no meio. */
export function posicaoNaFaixa(valor: number, min: number, max: number): number {
  if (!(max > min)) return 0.5;
  return Math.min(1, Math.max(0, (valor - min) / (max - min)));
}

/** Mínima e máxima de uma lista de candles diários (string decimal), ignorando valores inválidos. */
export function extremos(candles: readonly { h: string | number; l: string | number }[]): { min: number; max: number } | null {
  let min = Infinity;
  let max = -Infinity;
  for (const c of candles) {
    const h = Number(c.h);
    const l = Number(c.l);
    if (Number.isFinite(h) && h > max) max = h;
    if (Number.isFinite(l) && l < min) min = l;
  }
  return Number.isFinite(min) && Number.isFinite(max) ? { min, max } : null;
}
