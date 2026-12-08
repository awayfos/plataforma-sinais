import { describe, expect, it } from "vitest";
import {
  casasDoTick,
  criarFormatadorPreco,
  formatarVariacaoPct,
  formatarVolume,
  formatoPrecoSerie,
} from "@/lib/grafico/formatoPreco";
import { formatarPreco } from "@/lib/formato";

describe("formato de preço do gráfico (B2)", () => {
  it("casas a partir do tick", () => {
    expect(casasDoTick("0.01")).toBe(2);
    expect(casasDoTick("0.00001")).toBe(5);
    expect(casasDoTick("0.10")).toBe(1);
    expect(casasDoTick("1")).toBe(0);
    expect(casasDoTick("abc")).toBeNull();
    expect(casasDoTick(undefined)).toBeNull();
  });

  it("eixo igual ao cabeçalho: milhar com ponto e decimal com vírgula", () => {
    const f = criarFormatadorPreco(2);
    expect(f(60620.54)).toBe("60.620,54");
    expect(f(60620.54)).toBe(formatarPreco("60620.54"));
    expect(f(0.5)).toBe("0,50");
    expect(f(1234567.891)).toBe("1.234.567,89");
    expect(criarFormatadorPreco(5)(1.08345)).toBe("1,08345");
    expect(criarFormatadorPreco(0)(60620.54)).toBe("60.621");
    expect(f(Number.NaN)).toBe("—");
  });

  it("priceFormat custom por série com minMove do tick", () => {
    const pf = formatoPrecoSerie(2);
    expect(pf.type).toBe("custom");
    expect(pf.minMove).toBe(0.01);
    expect(pf.formatter(58750)).toBe("58.750,00");
    expect(formatoPrecoSerie(5).minMove).toBe(0.00001);
  });

  it("volume compacto em pt-BR e variação com sinal", () => {
    expect(formatarVolume(0.1234)).toBe("0,1234");
    expect(formatarVolume(12.5)).toBe("12,5");
    expect(formatarVolume(1234)).toMatch(/^1,23\smil$/);
    expect(formatarVolume(4_500_000)).toMatch(/^4,5\smi$/);
    expect(formatarVariacaoPct(1.25)).toBe("+1,25%");
    expect(formatarVariacaoPct(-0.4)).toBe("−0,40%");
    expect(formatarVariacaoPct(0)).toBe("0,00%");
  });
});
