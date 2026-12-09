import { describe, expect, it } from "vitest";
import { calcularLivro, juntarNegocios, MAX_NEGOCIOS_TELA } from "@/lib/livro";

describe("livro de ofertas", () => {
  it("acumula a profundidade na mesma escala e calcula o spread", () => {
    const c = calcularLivro({
      t: 1,
      bids: [["100", "1"], ["99", "3"]],
      asks: [["101", "2"], ["102", "2"]],
    });
    expect(c.spread).toBe(1);
    expect(c.bids.map((n) => n.acumulada)).toEqual([1, 4]);
    expect(c.bids[1].fracao).toBe(1);
    expect(c.asks[1].fracao).toBe(1);
    expect(c.asks[0].fracao).toBe(0.5);
    expect(c.spreadPct).toBeCloseTo(0.990099, 5);
  });

  it("livro vazio não quebra", () => {
    const c = calcularLivro({ t: 1, bids: [], asks: [] });
    expect(c.spread).toBeNull();
    expect(c.bids).toEqual([]);
  });
});

describe("negócios", () => {
  const n = (id: number) => ({ id, t: id, p: "1", q: "1", lado: "compra" as const });
  it("mais recente primeiro, sem repetidos e limitado", () => {
    expect(juntarNegocios([n(2), n(1)], [n(3), n(2)]).map((x) => x.id)).toEqual([3, 2, 1]);
    const muitos = Array.from({ length: 80 }, (_, i) => n(i));
    expect(juntarNegocios([], muitos)).toHaveLength(MAX_NEGOCIOS_TELA);
  });
});
