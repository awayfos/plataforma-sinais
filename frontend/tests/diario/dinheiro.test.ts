import { describe, expect, it } from "vitest";
import { dividirLinha, lerReais, reaisTexto } from "@/lib/dinheiro";

describe("valores em reais", () => {
  it("lê os formatos comuns em centavos", () => {
    expect(lerReais("10")).toBe(1000);
    expect(lerReais("R$ 1.234,56")).toBe(123456);
    expect(lerReais("10,5")).toBe(1050);
    expect(lerReais("10.50")).toBe(1050);
    expect(lerReais("1.000")).toBe(100000);
    expect(lerReais("abc")).toBeNull();
    expect(lerReais("")).toBeNull();
    expect(reaisTexto(123456)).toBe("1234,56");
  });

  it("divide colunas como o backend", () => {
    expect(dividirLinha("a\tb\t c")).toEqual(["a", "b", "c"]);
    expect(dividirLinha("a;b")).toEqual(["a", "b"]);
    expect(dividirLinha("30/11/2026 12:00  BTC  Compra")).toEqual(["30/11/2026 12:00", "BTC", "Compra"]);
  });
});
