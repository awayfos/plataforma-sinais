import { describe, expect, it } from "vitest";
import type { Candle } from "@/lib/api/tipos";
import { modoCursor, precoMagnetico, precoMagneticoProximo } from "@/lib/grafico/ima";
import { barraEAnterior, resumoLegenda } from "@/lib/grafico/legenda";

const k = (t: number, o: string, h: string, l: string, c: string, v = "2"): Candle => ({ t, o, h, l, c, v });

describe("ímã do cursor", () => {
  it("gruda no OHLC mais próximo", () => {
    const ohlc = { o: 100, h: 110, l: 90, c: 105 };
    expect(precoMagnetico(108, ohlc)).toBe(110);
    expect(precoMagnetico(92, ohlc)).toBe(90);
    expect(precoMagnetico(103, ohlc)).toBe(105);
    expect(precoMagnetico(102.5, ohlc)).toBe(100); // empate: o primeiro (abertura)
  });

  it("ímã fraco: só dentro do raio em pixels", () => {
    const ohlc = { o: 100, h: 110, l: 90, c: 105 };
    const paraY = (p: number) => 1000 - p * 5; // 1 de preço = 5 px
    expect(precoMagneticoProximo(108, 1000 - 108 * 5, ohlc, paraY)).toBe(110); // 10 px
    expect(precoMagneticoProximo(97, 1000 - 97 * 5, ohlc, paraY)).toBe(97); // 15 px: não gruda
    expect(precoMagneticoProximo(108, 0, ohlc, () => null)).toBe(108);
    expect(modoCursor(true)).toBe(3);
    expect(modoCursor(false)).toBe(0);
  });
});

describe("legenda", () => {
  it("variação contra o fechamento anterior, amplitude e volume", () => {
    const r = resumoLegenda(k(2, "100", "110", "95", "105"), k(1, "90", "101", "89", "100"))!;
    expect(r).toMatchObject({ o: 100, h: 110, l: 95, c: 105, v: 2, variacao: 5, alta: true, parcial: false });
    expect(r.variacaoPct).toBeCloseTo(5);
    expect(r.amplitudePct).toBeCloseTo((15 / 95) * 100);
    const sem = resumoLegenda({ ...k(2, "100", "100", "80", "80"), parcial: true })!;
    expect(sem).toMatchObject({ variacao: -20, alta: false, parcial: true });
    expect(resumoLegenda(null)).toBeNull();
  });

  it("acha a barra do cursor e a anterior por busca binária", () => {
    const lista = [k(10, "1", "1", "1", "1"), k(20, "1", "1", "1", "2"), k(30, "1", "1", "1", "3")];
    expect(barraEAnterior(lista, 20)).toEqual({ k: lista[1], anterior: lista[0] });
    expect(barraEAnterior(lista, 10)).toEqual({ k: lista[0], anterior: null });
    expect(barraEAnterior(lista, 25)).toBeNull();
    expect(barraEAnterior([], 25)).toBeNull();
  });
});
