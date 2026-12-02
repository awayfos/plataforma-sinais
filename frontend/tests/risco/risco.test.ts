import { describe, expect, it } from "vitest";
import { equilibrio, tamanhoPosicao, valorEsperado, wilson } from "@/lib/risco";

describe("gestão de risco (cálculos puros)", () => {
  it("equilíbrio = 1 / (1 + payout)", () => {
    expect(equilibrio(0.86)).toBeCloseTo(0.537634, 5);
    expect(equilibrio(0.89)).toBeCloseTo(0.529101, 5);
    expect(equilibrio(0)).toBeNull();
    expect(equilibrio(1.5)).toBeNull();
  });

  it("valor esperado por operação, em fração do valor", () => {
    expect(valorEsperado(0.5, 0.86)).toBeCloseTo(-0.07, 5);
    expect(valorEsperado(0.6, 0.86)).toBeCloseTo(0.116, 5);
  });

  it("tamanho da posição = % fixo da banca, nunca aumentando depois de perda", () => {
    expect(tamanhoPosicao(100_000, 2)).toBe(2000);
    expect(tamanhoPosicao(100_000, 0)).toBe(0);
    expect(tamanhoPosicao(-5, 2)).toBe(0);
    expect(tamanhoPosicao(99_999, 1)).toBe(1000);
  });

  it("Wilson 95% igual ao do backend", () => {
    const [inf, sup] = wilson(55, 100)!;
    expect(inf).toBeCloseTo(0.4524, 3);
    expect(sup).toBeCloseTo(0.6438, 3);
    expect(wilson(0, 0)).toBeNull();
  });
});
