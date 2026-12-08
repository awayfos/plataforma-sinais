import { describe, expect, it } from "vitest";
import { fasePriceAction, ladoDaPressao, parcelaCompradora, ROTULO_PRESSAO } from "@/lib/analise";

describe("parcelaCompradora", () => {
  it("usa o campo novo do contrato", () => {
    expect(parcelaCompradora({ relativo: 1, pressao_compradora: -0.17, parcela_compradora: 0.415 })).toBe(0.415);
  });
  it("converte o saldo antigo (-1..1) em 0..1: -17% vira 41,5%, nunca negativo", () => {
    const p = parcelaCompradora({ relativo: 1, pressao_compradora: -0.17 });
    expect(p).toBeCloseTo(0.415);
    expect(p).toBeGreaterThanOrEqual(0);
  });
  it("sem dado é null e nunca passa de 0..1", () => {
    expect(parcelaCompradora({ relativo: 1, pressao_compradora: null })).toBeNull();
    expect(parcelaCompradora({ relativo: 1, pressao_compradora: 5 })).toBe(1);
    expect(parcelaCompradora({ relativo: 1, pressao_compradora: -5 })).toBe(0);
  });
});

describe("ladoDaPressao", () => {
  it("rótulos", () => {
    expect(ROTULO_PRESSAO[ladoDaPressao(0.415)]).toBe("vendedores dominando");
    expect(ROTULO_PRESSAO[ladoDaPressao(0.62)]).toBe("compradores dominando");
    expect(ROTULO_PRESSAO[ladoDaPressao(0.52)]).toBe("equilíbrio");
  });
});

describe("fasePriceAction", () => {
  it("impulso forte + desaceleração vira uma frase só", () => {
    expect(fasePriceAction({ impulso: 0.9, desaceleracao: -0.3, lateral: false })).toBe("Impulso forte perdendo força");
  });
  it("prefere a frase do backend", () => {
    expect(fasePriceAction({ impulso: 0.1, desaceleracao: 0, lateral: false, fase: "X" })).toBe("X");
  });
  it("sem impulso, sem frase", () => {
    expect(fasePriceAction({ impulso: null, desaceleracao: null, lateral: false })).toBeNull();
  });
});
