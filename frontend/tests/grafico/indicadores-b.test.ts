import { describe, expect, it } from "vitest";
import { CATALOGO, DEF, calcular, type TipoIndicador } from "@/lib/grafico/indicadores/catalogo";
import { MAX_INSTANCIAS, moverPainel, normalizarEntradas, novaInstancia, rotuloInstancia, validarInstancias, visivelNoTempo } from "@/lib/grafico/indicadores/instancias";
import { MotorIndicador } from "@/lib/grafico/indicadores/motor";
import { IndicadoresIncrementais } from "@/lib/indicadoresIncrementais";
import { bollinger, ema, macd, rsi, sma, vwap, type CandleNumerico } from "@/lib/indicadores";

const k = (c: number, h = c + 1, l = c - 1, v = 10, t = 0): CandleNumerico => ({ t, h, l, c, v });
const serie = (closes: number[], v = 10): CandleNumerico[] => closes.map((c, i) => k(c, c + 1, c - 1, v, 1_700_000_000_000 + i * 60_000));

/** Série pseudo-aleatória determinística (passeio com tendência e ruído). */
function passeio(n: number): CandleNumerico[] {
  let x = 100;
  let s = 42;
  const r = () => ((s = (s * 1103515245 + 12345) % 2147483648) / 2147483648) - 0.5;
  return Array.from({ length: n }, (_, i) => {
    x += r() * 4 + 0.05;
    const h = x + Math.abs(r()) * 2;
    const l = x - Math.abs(r()) * 2;
    return { t: 1_700_000_000_000 + i * 60_000, h, l, c: x, v: 50 + Math.abs(r()) * 100 };
  });
}
const perto = (a: (number | null | undefined)[], b: (number | null)[], d = 8) => {
  expect(a.length).toBe(b.length);
  a.forEach((v, i) => {
    if (b[i] === null) expect(v ?? null).toBeNull();
    else expect(v ?? NaN).toBeCloseTo(b[i]!, d);
  });
};

describe("valores de referência", () => {
  it("SMA e EMA", () => {
    const c = serie([1, 2, 3, 4, 5]);
    expect(calcular("sma", { periodo: 3, fonte: "close" }, c).sma).toEqual([null, null, 2, 3, 4]);
    expect(calcular("ema", { periodo: 3, fonte: "close" }, c).ema).toEqual([null, null, 2, 3, 4]);
  });

  it("RSI de Wilder: série clássica do StockCharts (período 14)", () => {
    const c = serie([44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.1, 45.42, 45.84, 46.08, 45.89, 46.03, 45.61, 46.28, 46.28, 46.0, 46.03, 46.41, 46.22, 45.64]);
    const r = calcular("rsi", { periodo: 14, fonte: "close" }, c).rsi!;
    expect(r.slice(0, 14).every((v) => v === null)).toBe(true);
    expect(r[14]!).toBeCloseTo(70.5, 0); // valores do StockCharts usam preços sem arredondar
    expect(r[15]!).toBeCloseTo(66.3, 0);
    expect(r[19]!).toBeCloseTo(58, 0);
  });

  it("ATR: barras de amplitude 2 sem gaps dão ATR 2", () => {
    const c = serie(Array(10).fill(10)); // h=11, l=9
    const a = calcular("atr", { periodo: 4 }, c).atr!;
    expect(a.slice(0, 3).every((v) => v === null)).toBe(true);
    expect(a[3]).toBe(2);
    expect(a[9]).toBe(2);
  });

  it("ATR considera o gap (true range)", () => {
    const c = [k(10, 11, 9), k(20, 21, 19)]; // TR[1] = max(2, |21-10|, |19-10|) = 11
    expect(calcular("atr", { periodo: 2 }, c).atr![1]).toBeCloseTo((2 + 11) / 2, 8);
  });

  it("OBV soma e subtrai o volume", () => {
    const c = [k(10, 11, 9, 5), k(11, 12, 10, 7), k(10, 11, 9, 3), k(10, 11, 9, 4), k(12, 13, 11, 6)];
    expect(calcular("obv", {}, c).obv).toEqual([0, 7, 4, 4, 10]);
  });

  it("Volume com média", () => {
    const c = [k(1, 2, 0, 10), k(1, 2, 0, 20), k(1, 2, 0, 30)];
    const o = calcular("volume", { periodo: 2 }, c);
    expect(o.volume).toEqual([10, 20, 30]);
    expect(o.media).toEqual([null, 15, 25]);
  });

  it("Ichimoku com períodos pequenos", () => {
    const c = [10, 11, 12, 13, 14, 15].map((x, i) => k(x, x + 2, x - 2, 10, i + 1));
    const o = calcular("ichimoku", { tenkan: 2, kijun: 3, senkouB: 4, deslocamento: 2 }, c);
    // tenkan(i=2) = (max h[1..2] + min l[1..2]) / 2 = (14 + 9) / 2
    expect(o.tenkan![2]).toBe(11.5);
    expect(o.kijun![2]).toBe(11); // (14 + 8) / 2
    expect(o.tenkan![0]).toBeNull();
    // senkouA no índice 4 = (tenkan + kijun) calculados em 2, divididos por 2
    expect(o.senkouA![4]).toBe((11.5 + 11) / 2);
    expect(o.senkouA![3]).toBeNull();
    // chikou: o fechamento do índice 5 aparece em 3
    expect(o.chikou![3]).toBe(15);
    expect(o.chikou![5]).toBeNull();
  });

  it("Ichimoku projeta Senkou A/B `deslocamento` barras à frente", () => {
    const c = [10, 11, 12, 13, 14, 15].map((x, i) => k(x, x + 2, x - 2, 10, i + 1));
    const e = { tenkan: 2, kijun: 3, senkouB: 4, deslocamento: 2 };
    const m = new MotorIndicador("ichimoku", e);
    m.carregar(c);
    const proj = m.projecao();
    // Barra futura n+j recebe o valor calculado em n+j−d: j=0 → índice 4, j=1 → índice 5.
    const o = calcular("ichimoku", e, c);
    const tk = o.tenkan!;
    const kj = o.kijun!;
    expect(proj.senkouA).toHaveLength(2);
    expect(proj.senkouA![0]).toBe((tk[4]! + kj[4]!) / 2);
    expect(proj.senkouA![1]).toBe((tk[5]! + kj[5]!) / 2);
    expect(proj.senkouB).toHaveLength(2);
    expect(proj.senkouB![1]).not.toBeNull();
    // Indicadores sem deslocamento não projetam nada.
    const r = new MotorIndicador("rsi", { periodo: 14, fonte: "close" });
    r.carregar(c);
    expect(r.projecao()).toEqual({});
  });

  it("SuperTrend: acompanha a alta por baixo e vira na queda por cima", () => {
    const sobe = Array.from({ length: 25 }, (_, i) => 100 + i * 2);
    const queda = Array.from({ length: 12 }, (_, i) => 148 - i * 10);
    const c = serie([...sobe, ...queda]);
    const o = calcular("supertrend", { periodo: 5, mult: 2 }, c);
    expect(o.alta![20]!).toBeLessThan(c[20]!.c);
    expect(o.baixa![20]).toBeNull();
    const fim = c.length - 1;
    expect(o.baixa![fim]!).toBeGreaterThan(c[fim]!.c);
    expect(o.alta![fim]).toBeNull();
  });

  it("RSI Estocástico fica entre 0 e 100 e tem %K e %D", () => {
    const o = calcular("stochrsi", { rsi: 5, estoc: 5, k: 3, d: 3, fonte: "close" }, passeio(80));
    const vals = [...o.k!, ...o.d!].filter((v): v is number => v !== null);
    expect(vals.length).toBeGreaterThan(50);
    expect(vals.every((v) => v >= 0 && v <= 100)).toBe(true);
    expect(o.k!.findIndex((v) => v !== null)).toBeLessThan(o.d!.findIndex((v) => v !== null));
  });
});

describe("consistência com as funções existentes", () => {
  const c = passeio(150);
  const cl = c.map((x) => x.c);
  it("SMA, EMA, Bollinger, RSI, MACD e VWAP batem com lib/indicadores", () => {
    perto(calcular("sma", { periodo: 20, fonte: "close" }, c).sma!, sma(cl, 20));
    perto(calcular("ema", { periodo: 21, fonte: "close" }, c).ema!, ema(cl, 21));
    const b = bollinger(cl, 20, 2);
    const bb = calcular("bollinger", { periodo: 20, desvios: 2, fonte: "close" }, c);
    perto(bb.media!, b.media);
    perto(bb.sup!, b.superior);
    perto(bb.inf!, b.inferior);
    perto(calcular("rsi", { periodo: 14, fonte: "close" }, c).rsi!, rsi(cl, 14));
    const m = macd(cl, 12, 26, 9);
    const mm = calcular("macd", { rapida: 12, lenta: 26, sinal: 9, fonte: "close" }, c);
    perto(mm.macd!, m.macd);
    perto(mm.sinal!, m.sinal);
    perto(mm.hist!, m.histograma);
    perto(calcular("vwap", {}, c).vwap!, vwap(c));
  });

  it("bate com IndicadoresIncrementais (parâmetros padrão)", () => {
    const inc = new IndicadoresIncrementais();
    inc.carregar(c);
    const s = inc.series();
    perto(calcular("ema", { periodo: 9, fonte: "close" }, c).ema!, s.ema9);
    perto(calcular("rsi", { periodo: 14, fonte: "close" }, c).rsi!, s.rsi);
    perto(calcular("macd", { rapida: 12, lenta: 26, sinal: 9, fonte: "close" }, c).hist!, s.macdHist);
  });
});

describe("motor incremental", () => {
  const c = passeio(120);
  const padroes = (t: TipoIndicador) => Object.fromEntries(DEF[t].entradas.map((e) => [e.chave, e.padrao]));
  const tipos = CATALOGO.map((d) => d.tipo);

  it("barra a barra dá o mesmo que o lote, para todos os indicadores", () => {
    for (const t of tipos) {
      const lote = calcular(t, padroes(t), c);
      const m = new MotorIndicador(t, padroes(t));
      for (const x of c) m.aplicar(x);
      for (const chave of Object.keys(lote)) perto(m.series()[chave]!, lote[chave]!, 9);
    }
  });

  it("ticks na última barra (atualizações sucessivas) não deixam resíduo", () => {
    for (const t of tipos) {
      const m = new MotorIndicador(t, padroes(t));
      for (const x of c.slice(0, -1)) m.aplicar(x);
      const ult = c.at(-1)!;
      m.aplicar({ ...ult, c: ult.c + 3, h: ult.h + 3 });
      m.aplicar({ ...ult, c: ult.c - 2, l: ult.l - 2 });
      const r = m.aplicar(ult);
      expect(r.nova).toBe(false);
      const lote = calcular(t, padroes(t), c);
      for (const chave of Object.keys(lote)) perto(m.series()[chave]!, lote[chave]!, 9);
    }
  });

  it("barra atrasada recalcula dali até o fim", () => {
    for (const t of ["ema", "rsi", "macd", "supertrend", "atr"] as TipoIndicador[]) {
      const m = new MotorIndicador(t, padroes(t));
      for (const x of c) m.aplicar(x);
      const j = c.length - 5;
      const r = m.aplicar({ ...c[j]!, c: c[j]!.c + 1, h: c[j]!.h + 1 });
      expect(r.desde).toBe(j);
      m.aplicar(c[j]!);
      const lote = calcular(t, padroes(t), c);
      for (const chave of Object.keys(lote)) perto(m.series()[chave]!, lote[chave]!, 9);
    }
  });

  it("configurar troca o período e recalcula", () => {
    const m = new MotorIndicador("rsi", { periodo: 14, fonte: "close" });
    m.carregar(c);
    const antes = m.series().rsi![60]!;
    m.configurar({ periodo: 7, fonte: "close" });
    expect(m.series().rsi![60]).not.toBe(antes);
    perto(m.series().rsi!, rsi(c.map((x) => x.c), 7));
  });

  it("ponto(i) devolve todas as linhas", () => {
    const m = new MotorIndicador("macd", padroes("macd"));
    m.carregar(c);
    expect(Object.keys(m.ponto(100)).sort()).toEqual(["hist", "macd", "sinal"]);
  });
});

describe("instâncias", () => {
  it("várias instâncias do mesmo tipo e rótulo estilo TradingView", () => {
    const a = novaInstancia("ema", "a");
    const b = { ...novaInstancia("ema", "b"), entradas: { periodo: 50, fonte: "close" } };
    expect(rotuloInstancia(a)).toBe("EMA 21 close");
    expect(rotuloInstancia(b)).toBe("EMA 50 close");
    expect(rotuloInstancia(novaInstancia("bollinger", "c"))).toBe("BB 20 2 close");
    expect(rotuloInstancia(novaInstancia("vwap", "d"))).toBe("VWAP");
  });

  it("ida e volta pelo JSON e limites das entradas", () => {
    const l = [novaInstancia("rsi", "r"), { ...novaInstancia("ema", "e"), oculto: true, tempos: ["1m", "5m"] as never }];
    expect(validarInstancias(JSON.parse(JSON.stringify(l)))).toEqual(l);
    expect(normalizarEntradas("rsi", { periodo: 9999, fonte: "xyz" })).toEqual({ periodo: 400, fonte: "close" });
    expect(normalizarEntradas("rsi", { periodo: "7" })).toEqual({ periodo: 7, fonte: "close" });
    expect(normalizarEntradas("macd", { rapida: 30, lenta: 10, sinal: 9 })).toMatchObject({ rapida: 10, lenta: 30 });
    expect(normalizarEntradas("bollinger", { desvios: 2.26 })).toMatchObject({ desvios: 2.3 });
  });

  it("descarta lixo, repetidos e o que passa do máximo", () => {
    const lixo = [null, { id: "x", tipo: "nada" }, { id: "a", tipo: "rsi" }, { id: "a", tipo: "ema" }, { tipo: "ema" }];
    expect(validarInstancias(lixo).map((i) => i.id)).toEqual(["a"]);
    const muitos = Array.from({ length: 40 }, (_, i) => novaInstancia("ema", `e${i}`));
    expect(validarInstancias(muitos)).toHaveLength(MAX_INSTANCIAS);
    expect(validarInstancias("x")).toEqual([]);
  });

  it("estilo: cor inválida volta ao padrão e níveis do RSI são editáveis", () => {
    const base = novaInstancia("rsi", "r");
    const [lida] = validarInstancias([{ ...base, estilo: { cores: { rsi: "azul" }, niveis: [25, 75], visiveis: { rsi: false } } }]);
    expect(lida!.estilo.cores.rsi).toBe("#b48cf2");
    expect(lida!.estilo.niveis).toEqual([25, 75]);
    expect(lida!.estilo.visiveis.rsi).toBe(false);
  });

  it("visibilidade por tempo gráfico e VWAP só no intradiário", () => {
    const e = { ...novaInstancia("ema", "e"), tempos: ["1m" as const] };
    expect(visivelNoTempo(e, "1m", false)).toBe(true);
    expect(visivelNoTempo(e, "5m", false)).toBe(false);
    expect(visivelNoTempo(novaInstancia("vwap", "v"), "1d", true)).toBe(false);
    expect(visivelNoTempo(novaInstancia("vwap", "v"), "5m", false)).toBe(true);
  });

  it("mover painel troca só entre osciladores", () => {
    const l = [novaInstancia("rsi", "r"), novaInstancia("ema", "e"), novaInstancia("macd", "m")];
    expect(moverPainel(l, "m", -1).map((i) => i.id)).toEqual(["m", "e", "r"]);
    expect(moverPainel(l, "r", -1)).toBe(l);
    expect(moverPainel(l, "e", 1)).toBe(l);
  });
});
