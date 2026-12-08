import { describe, expect, it } from "vitest";
import { CONFIG_PADRAO, normalizarConfig, rotulos } from "@/lib/grafico/configIndicadores";
import { bollinger, ema, rsi } from "@/lib/indicadores";
import { IndicadoresIncrementais } from "@/lib/indicadoresIncrementais";

describe("configuração dos indicadores", () => {
  it("completa, prende aos limites e corrige a ordem rápida < lenta", () => {
    expect(normalizarConfig(undefined)).toEqual(CONFIG_PADRAO);
    const c = normalizarConfig({ emaRapida: 50, emaLenta: 20, bbPeriodo: 9999, bbDesvios: 0.1, rsiPeriodo: "7", cores: { emaRapida: "#ABCDEF", vwap: "red" } });
    expect([c.emaRapida, c.emaLenta]).toEqual([20, 50]);
    expect(c.bbPeriodo).toBe(400);
    expect(c.bbDesvios).toBe(0.5);
    expect(c.rsiPeriodo).toBe(7);
    expect(c.cores.emaRapida).toBe("#abcdef");
    expect(c.cores.vwap).toBe(CONFIG_PADRAO.cores.vwap);
    expect(normalizarConfig({ macdRapida: 26, macdLenta: 26 })).toMatchObject({ macdRapida: 12, macdLenta: 26 });
    expect(rotulos(normalizarConfig({ bbDesvios: 2.5 })).bollinger).toBe("BB 20 2,5");
  });

  it("o cálculo incremental usa os períodos configurados", () => {
    const fech = Array.from({ length: 120 }, (_, i) => 100 + Math.sin(i / 5) * 3 + i * 0.05);
    const velas = fech.map((c, i) => ({ t: i * 60_000, h: c + 1, l: c - 1, c, v: 1 }));
    const inc = new IndicadoresIncrementais(normalizarConfig({ emaRapida: 5, emaLenta: 30, bbPeriodo: 10, bbDesvios: 1.5, rsiPeriodo: 7 }));
    inc.carregar(velas);
    const s = inc.series();
    const perto = (a: (number | null)[], b: (number | null)[]) =>
      a.forEach((v, i) => (b[i] === null ? expect(v).toBeNull() : expect(v).toBeCloseTo(b[i]!, 8)));
    perto(s.ema9, ema(fech, 5));
    perto(s.ema21, ema(fech, 30));
    perto(s.bbSup, bollinger(fech, 10, 1.5).superior);
    perto(s.rsi, rsi(fech, 7));
    inc.configurar(CONFIG_PADRAO);
    perto(inc.series().ema9, ema(fech, 9));
  });
});
