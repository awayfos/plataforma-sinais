import { describe, expect, it } from "vitest";
import { aberturaBarra, duracaoTempo, legendaVisivel, mesclarCandle, tempoDoGrafico } from "@/lib/candles";

const c = (t: number, close: string) => ({ t, o: "1", h: "2", l: "0.5", c: close, v: "10" });

describe("mesclarCandle", () => {
  it("substitui o candle em formação de mesmo t", () => {
    const r = mesclarCandle([c(1, "1"), c(2, "1.5")], c(2, "1.7"));
    expect(r.map((x) => x.c)).toEqual(["1", "1.7"]);
  });

  it("anexa um candle novo", () => {
    expect(mesclarCandle([c(1, "1")], c(2, "1.2")).map((x) => x.t)).toEqual([1, 2]);
  });

  it("ignora candle mais antigo que o último (mensagem atrasada)", () => {
    const base = [c(5, "1"), c(6, "1")];
    expect(mesclarCandle(base, c(3, "9"))).toBe(base);
  });

  it("lista vazia recebe o candle", () => {
    expect(mesclarCandle([], c(1, "1"))).toHaveLength(1);
  });
});

describe("tempoDoGrafico", () => {
  const meiaNoite = Date.parse("2026-11-25T00:00:00Z");
  it("UTC em todos os tempos gráficos: o fuso fica só nos rótulos (B11)", () => {
    for (const tg of ["1m", "4h", "1d", "1w"] as const) expect(tempoDoGrafico(meiaNoite, tg)).toBe(meiaNoite / 1000);
  });
});

describe("aberturaBarra", () => {
  const t = Date.parse("2026-11-27T05:31:20Z"); // sexta-feira
  it("alinha como a Binance: 4h em UTC, dia 00:00 UTC, semana na segunda", () => {
    expect(aberturaBarra(t, "15m")).toBe(Date.parse("2026-11-27T05:30:00Z"));
    expect(aberturaBarra(t, "4h")).toBe(Date.parse("2026-11-27T04:00:00Z"));
    expect(aberturaBarra(t, "1d")).toBe(Date.parse("2026-11-27T00:00:00Z"));
    expect(aberturaBarra(t, "1w")).toBe(Date.parse("2026-11-23T00:00:00Z"));
  });
});

describe("duracaoTempo", () => {
  it("duração de cada tempo gráfico em ms", () => {
    expect(duracaoTempo("1m")).toBe(60_000);
    expect(duracaoTempo("4h")).toBe(4 * 3_600_000);
    expect(duracaoTempo("1w")).toBe(7 * 86_400_000);
  });
});

describe("legendaVisivel", () => {
  const serie = [c(1, "1"), c(2, "2")];
  it("usa o candle em foco só se for da mesma série", () => {
    expect(legendaVisivel({ chave: "BTCUSDT:1m", candle: c(1, "1") }, "BTCUSDT:1m", serie)?.c).toBe("1");
    expect(legendaVisivel({ chave: "ETHUSDT:1m", candle: c(9, "9") }, "BTCUSDT:1m", serie)?.c).toBe("2");
    expect(legendaVisivel(null, "BTCUSDT:1m", serie)?.c).toBe("2");
    expect(legendaVisivel(null, "BTCUSDT:1m", [])).toBeNull();
  });
});
