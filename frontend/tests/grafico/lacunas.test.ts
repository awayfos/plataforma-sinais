import { describe, expect, it } from "vitest";
import type { Candle } from "@/lib/api/tipos";
import { acharLacunas, ehParcial } from "@/lib/grafico/lacunas";

const M15 = 15 * 60_000;
const k = (i: number, parcial?: boolean): Candle => ({ t: i * M15, o: "1", h: "1", l: "1", c: "1", v: "1", parcial });

describe("lacunas de coleta (B3)", () => {
  it("acha períodos que faltam entre barras", () => {
    expect(acharLacunas([k(0), k(1), k(4), k(5), k(7)], M15)).toEqual([
      { depois: M15, antes: 4 * M15, periodos: 2 },
      { depois: 5 * M15, antes: 7 * M15, periodos: 1 },
    ]);
    expect(acharLacunas([k(0), k(1)], M15)).toEqual([]);
    expect(acharLacunas([], M15)).toEqual([]);
  });

  it("barra parcial vem marcada do servidor", () => {
    expect(ehParcial(k(0, true))).toBe(true);
    expect(ehParcial(k(0))).toBe(false);
  });
});
