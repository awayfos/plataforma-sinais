import { describe, expect, it } from "vitest";
import { caminhoSparkline, extremos, posicaoNaFaixa } from "@/lib/hud/sparkline";

describe("sparkline", () => {
  it("sem dados suficientes não desenha", () => {
    expect(caminhoSparkline([], 60, 20)).toBeNull();
    expect(caminhoSparkline([1], 60, 20)).toBeNull();
  });
  it("o menor valor fica embaixo e o maior em cima", () => {
    expect(caminhoSparkline([1, 3], 60, 20)).toBe("M0.0,18.0 L60.0,2.0");
  });
  it("série constante fica no meio", () => {
    expect(caminhoSparkline([5, 5, 5], 60, 20)).toBe("M0.0,10.0 L30.0,10.0 L60.0,10.0");
  });
  it("posição na faixa é limitada a 0–1", () => {
    expect(posicaoNaFaixa(15, 10, 20)).toBe(0.5);
    expect(posicaoNaFaixa(25, 10, 20)).toBe(1);
    expect(posicaoNaFaixa(5, 10, 20)).toBe(0);
    expect(posicaoNaFaixa(5, 10, 10)).toBe(0.5);
  });
  it("extremos de 52 semanas usam máxima e mínima das barras", () => {
    expect(extremos([{ h: "10", l: "5" }, { h: 12, l: "7" }])).toEqual({ min: 5, max: 12 });
    expect(extremos([])).toBeNull();
  });
});
