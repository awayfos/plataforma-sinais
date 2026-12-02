// Parâmetros e cores dos indicadores do gráfico (salvos no layout do usuário).

export interface ConfigIndicadores {
  emaRapida: number;
  emaLenta: number;
  bbPeriodo: number;
  bbDesvios: number;
  rsiPeriodo: number;
  macdRapida: number;
  macdLenta: number;
  macdSinal: number;
  cores: { emaRapida: string; emaLenta: string; bollinger: string; vwap: string; rsi: string };
}

export const CONFIG_PADRAO: ConfigIndicadores = {
  emaRapida: 9,
  emaLenta: 21,
  bbPeriodo: 20,
  bbDesvios: 2,
  rsiPeriodo: 14,
  macdRapida: 12,
  macdLenta: 26,
  macdSinal: 9,
  cores: { emaRapida: "#d6ad5c", emaLenta: "#5aa9e6", bollinger: "#a3acba", vwap: "#b48cf2", rsi: "#b48cf2" },
};

/** Limites aceitos para cada período (inteiros) e para o desvio do Bollinger. */
export const LIMITES = {
  periodo: { min: 2, max: 400 },
  desvios: { min: 0.5, max: 5 },
} as const;

const COR = /^#[0-9a-f]{6}$/i;

function inteiro(v: unknown, padrao: number): number {
  const n = typeof v === "number" ? v : typeof v === "string" ? Number(v) : NaN;
  if (!Number.isFinite(n)) return padrao;
  return Math.min(LIMITES.periodo.max, Math.max(LIMITES.periodo.min, Math.round(n)));
}

function cor(v: unknown, padrao: string): string {
  return typeof v === "string" && COR.test(v) ? v.toLowerCase() : padrao;
}

/**
 * Completa e corrige uma configuração vinda do layout (ou do formulário): valores fora do limite são
 * presos ao limite; inválidos voltam ao padrão. A média rápida fica sempre menor que a lenta.
 */
export function normalizarConfig(entrada: unknown): ConfigIndicadores {
  const o = (entrada && typeof entrada === "object" ? entrada : {}) as Record<string, unknown>;
  const c = (o.cores && typeof o.cores === "object" ? o.cores : {}) as Record<string, unknown>;
  const p = CONFIG_PADRAO;
  let emaRapida = inteiro(o.emaRapida, p.emaRapida);
  let emaLenta = inteiro(o.emaLenta, p.emaLenta);
  if (emaRapida >= emaLenta) [emaRapida, emaLenta] = emaRapida === emaLenta ? [p.emaRapida, p.emaLenta] : [emaLenta, emaRapida];
  let macdRapida = inteiro(o.macdRapida, p.macdRapida);
  let macdLenta = inteiro(o.macdLenta, p.macdLenta);
  if (macdRapida >= macdLenta)
    [macdRapida, macdLenta] = macdRapida === macdLenta ? [p.macdRapida, p.macdLenta] : [macdLenta, macdRapida];
  const desvios = typeof o.bbDesvios === "number" && Number.isFinite(o.bbDesvios) ? o.bbDesvios : p.bbDesvios;
  return {
    emaRapida,
    emaLenta,
    bbPeriodo: inteiro(o.bbPeriodo, p.bbPeriodo),
    bbDesvios: Math.min(LIMITES.desvios.max, Math.max(LIMITES.desvios.min, Math.round(desvios * 10) / 10)),
    rsiPeriodo: inteiro(o.rsiPeriodo, p.rsiPeriodo),
    macdRapida,
    macdLenta,
    macdSinal: inteiro(o.macdSinal, p.macdSinal),
    cores: {
      emaRapida: cor(c.emaRapida, p.cores.emaRapida),
      emaLenta: cor(c.emaLenta, p.cores.emaLenta),
      bollinger: cor(c.bollinger, p.cores.bollinger),
      vwap: cor(c.vwap, p.cores.vwap),
      rsi: cor(c.rsi, p.cores.rsi),
    },
  };
}

/** Rótulos da legenda ("EMA 9", "BB 20 2", "RSI 14", "MACD 12 26 9"). */
export function rotulos(c: ConfigIndicadores) {
  const n = (x: number) => String(x).replace(".", ",");
  return {
    emaRapida: `EMA ${c.emaRapida}`,
    emaLenta: `EMA ${c.emaLenta}`,
    bollinger: `BB ${c.bbPeriodo} ${n(c.bbDesvios)}`,
    rsi: `RSI ${c.rsiPeriodo}`,
    macd: `MACD ${c.macdRapida} ${c.macdLenta} ${c.macdSinal}`,
  };
}
