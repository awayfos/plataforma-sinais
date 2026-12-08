// Formatação de preço e volume para o gráfico, igual ao cabeçalho (pt-BR: milhar ".", decimal ",").
// Usada por série (priceFormat custom), não no `localization.priceFormatter` global, que formataria também
// as escalas do RSI (0–100) e do volume.

/** Casas decimais de um tick em texto ("0.01" → 2, "1" → 0, "0.00001" → 5). */
export function casasDoTick(tick: string | null | undefined): number | null {
  if (!tick) return null;
  const m = /^\d+(?:\.(\d+))?$/.exec(tick.trim());
  if (!m) return null;
  return (m[1] ?? "").replace(/0+$/, "").length;
}

const cacheFormatadores = new Map<number, Intl.NumberFormat>();

function formatador(casas: number): Intl.NumberFormat {
  let f = cacheFormatadores.get(casas);
  if (!f) {
    f = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas, useGrouping: true });
    cacheFormatadores.set(casas, f);
  }
  return f;
}

/** Formatador de preço com `casas` decimais fixas: 60620.54 → "60.620,54". */
export function criarFormatadorPreco(casas: number): (preco: number) => string {
  const c = Math.min(12, Math.max(0, Math.round(casas)));
  const f = formatador(c);
  return (preco: number) => (Number.isFinite(preco) ? f.format(preco) : "—");
}

/** `priceFormat` de uma série de preço (velas, médias, linhas de desenho). */
export function formatoPrecoSerie(casas: number) {
  const c = Math.min(12, Math.max(0, Math.round(casas)));
  return { type: "custom" as const, formatter: criarFormatadorPreco(c), minMove: Number((10 ** -c).toFixed(c)) };
}

const compacto = new Intl.NumberFormat("pt-BR", { notation: "compact", maximumFractionDigits: 2 });
const pequeno = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 4 });

/** Volume para eixo e legenda: "0,1234", "12,5", "1,23 mil", "4,5 mi". */
export function formatarVolume(v: number): string {
  if (!Number.isFinite(v)) return "—";
  return Math.abs(v) < 1000 ? pequeno.format(v) : compacto.format(v);
}

/** `priceFormat` da série de volume. */
export function formatoVolumeSerie() {
  return { type: "custom" as const, formatter: formatarVolume, minMove: 0.0001 };
}

/** Variação com sinal explícito: "+1,25%" / "−0,40%" (sinal de menos tipográfico, como no eixo). */
export function formatarVariacaoPct(pct: number, casas = 2): string {
  if (!Number.isFinite(pct)) return "—";
  const texto = formatador(casas).format(Math.abs(pct));
  return `${pct > 0 ? "+" : pct < 0 ? "−" : ""}${texto}%`;
}
