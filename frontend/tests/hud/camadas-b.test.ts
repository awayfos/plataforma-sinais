import { describe, expect, it } from "vitest";
import {
  atrSimples,
  elementosCamadas,
  evitarColisoes,
  filtrarEventos,
  mesclarZonas,
  zonaRompida,
  type CamadasAnalise,
  type Conversor,
  type Elemento,
  type EventoAnalise,
  type ZonaAnalise,
} from "@/lib/hud/camadas";

const T0 = 1_700_000_000_000;
const M = 60_000;
const conv: Conversor = { x: (ms) => (ms < T0 ? null : (ms - T0) / M), y: (p) => (200 - p) * 10, largura: 500 };
const todas = { zonas: true, estrutura: true, pivos: true, regimes: false };
const vazio: CamadasAnalise = { pivos: [], eventos: [], zonas: [], regimes: [] };
const zona = (tipo: "oferta" | "demanda", de: number, ate: number, toques = 1, forca: ZonaAnalise["forca"] = "fraca", t = 0): ZonaAnalise => ({ tipo, de, ate, toques, forca, t_inicio: T0 + t * M });
type Tag = Extract<Elemento, { tipo: "tag" }>;
const tags = (els: Elemento[]) => els.filter((e): e is Tag => e.tipo === "tag");

describe("zonas: mesclar, rompidas e opacidade", () => {
  it("une zonas que se sobrepõem, com o máximo de toques e a maior força", () => {
    const r = mesclarZonas([zona("oferta", 100, 102, 2, "fraca", 5), zona("oferta", 101, 104, 5, "forte", 1), zona("demanda", 90, 91)]);
    expect(r).toHaveLength(2);
    expect(r.find((z) => z.tipo === "oferta")).toEqual({ tipo: "oferta", de: 100, ate: 104, toques: 5, forca: "forte", t_inicio: T0 + M });
  });

  it("une zonas a até 0,25×ATR e mantém as mais distantes separadas", () => {
    const z = [zona("demanda", 100, 101), zona("demanda", 101.4, 102), zona("demanda", 103, 104)];
    expect(mesclarZonas(z, 2)).toHaveLength(2); // folga 0,5: 101,4 − 101 = 0,4 junta; 103 − 102 = 1 não
    expect(mesclarZonas(z, 0)).toHaveLength(3);
  });

  it("tipos diferentes nunca se misturam", () => {
    expect(mesclarZonas([zona("oferta", 100, 102), zona("demanda", 101, 103)])).toHaveLength(2);
  });

  it("zona fechada além do lado oposto deixa de ser desenhada", () => {
    const o = zona("oferta", 100, 102, 3, "forte", 0);
    expect(zonaRompida(o, [{ t: T0 + 5 * M, c: 101 }])).toBe(false);
    expect(zonaRompida(o, [{ t: T0 + 5 * M, c: 102.3 }], 2)).toBe(false); // dentro da folga de 0,5
    expect(zonaRompida(o, [{ t: T0 + 5 * M, c: 103 }], 2)).toBe(true);
    expect(zonaRompida(o, [{ t: T0 - 5 * M, c: 150 }])).toBe(false); // antes da zona não conta
    const d = zona("demanda", 100, 102);
    expect(zonaRompida(d, [{ t: T0 + M, c: 99 }])).toBe(true);
    const els = elementosCamadas({ ...vazio, zonas: [o] }, todas, conv, { fechamentos: [{ t: T0 + 5 * M, c: 110 }] });
    expect(els).toHaveLength(0);
  });

  it("zona antiga e fraca fica mais transparente que a nova e forte", () => {
    const els = elementosCamadas({ ...vazio, zonas: [zona("oferta", 120, 121, 1, "fraca", 0), zona("demanda", 100, 101, 5, "forte", 100)] }, todas, conv);
    const f = els.filter((e) => e.tipo === "faixa") as Extract<Elemento, { tipo: "faixa" }>[];
    const velha = f.find((x) => x.lado === "oferta")!;
    const nova = f.find((x) => x.lado === "demanda")!;
    expect(nova.opacidade).toBe(1);
    expect(velha.opacidade).toBeLessThan(0.3);
  });

  it("ATR simples", () => {
    expect(atrSimples([])).toBe(0);
    expect(atrSimples([{ h: 10, l: 8, c: 9 }, { h: 11, l: 9, c: 10 }, { h: 13, l: 10, c: 12 }])).toBeCloseTo(2.5, 6);
  });
});

describe("estrutura: mesclar eventos e limite", () => {
  const ev = (tipo: "BOS" | "CHOCH", sentido: 1 | -1, t: number): EventoAnalise => ({ tipo, sentido, preco: 150, t_origem: T0, t: T0 + t * M });

  it("eventos iguais em até 3 barras viram um (o mais recente)", () => {
    const r = filtrarEventos([ev("BOS", 1, 10), ev("BOS", 1, 12), ev("BOS", -1, 11), ev("BOS", 1, 30)], M);
    expect(r.map((e) => [e.sentido, (e.t - T0) / M])).toEqual([[1, 12], [-1, 11], [1, 30]]);
  });

  it("mantém só os N mais recentes (padrão 6)", () => {
    const lista = Array.from({ length: 10 }, (_, i) => ev("BOS", 1, i * 10));
    const r = filtrarEventos(lista, M);
    expect(r).toHaveLength(6);
    expect((r[0]!.t - T0) / M).toBe(40);
    expect(filtrarEventos(lista, M, 2)).toHaveLength(2);
    const els = elementosCamadas({ ...vazio, eventos: lista }, todas, conv, { maxEstrutura: 3, duracaoBarra: M });
    expect(els.filter((e) => e.tipo === "linha")).toHaveLength(3);
  });
});

describe("rótulos sem sobreposição", () => {
  const tag = (texto: string, x: number, y: number, prioridade = 0): Tag => ({ tipo: "tag", camada: "estrutura", x, y, texto, tom: "alta", prioridade });
  const caixa = (t: Tag) => ({ x0: t.x - (t.texto.length * 6 + 8) / 2, x1: t.x + (t.texto.length * 6 + 8) / 2, y0: t.y, y1: t.y + 14 });
  const bate = (a: Tag, b: Tag) => {
    const p = caixa(a);
    const q = caixa(b);
    return p.x0 < q.x1 && q.x0 < p.x1 && p.y0 < q.y1 && q.y0 < p.y1;
  };

  it("empilha rótulos que cairiam um sobre o outro", () => {
    const r = evitarColisoes([tag("BOS", 100, 50, 1), tag("CHoCH", 104, 50, 2), tag("HH", 102, 50, 0)]);
    for (let i = 0; i < r.length; i++) for (let j = i + 1; j < r.length; j++) expect(bate(r[i]!, r[j]!)).toBe(false);
    expect(r.length).toBeGreaterThanOrEqual(2);
  });

  it("sem espaço, descarta o de menor prioridade e mantém o de maior", () => {
    const muitos = [...Array.from({ length: 6 }, () => tag("HH", 100, 50, 0)), tag("CHoCH", 100, 50, 2), tag("BOS", 100, 50, 1)];
    const r = evitarColisoes(muitos);
    expect(r).toHaveLength(5); // cabem 5 degraus; o resto some
    expect(r.some((t) => t.texto === "CHoCH")).toBe(true);
    expect(r.some((t) => t.texto === "BOS")).toBe(true);
  });

  it("rótulos distantes não se mexem", () => {
    const r = evitarColisoes([tag("BOS", 10, 50), tag("BOS", 200, 50)]);
    expect(r.map((t) => t.y)).toEqual([50, 50]);
  });
});

describe("faixa de consolidação (API reservada)", () => {
  const dados: CamadasAnalise = { ...vazio, consolidacoes: [{ tipo: "consolidacao", topo: 190, base: 180, t_inicio: T0 + 10 * M, status: "ativa" }] };
  it("só aparece com a camada ligada", () => {
    expect(elementosCamadas(dados, todas, conv)).toHaveLength(0);
    const els = elementosCamadas(dados, { ...todas, consolidacao: true }, conv);
    expect(els[0]).toMatchObject({ tipo: "caixa", x0: 10, x1: 500, y0: 100, y1: 200, status: "ativa" });
  });
  it("caixa rompida termina no instante do rompimento, não na borda do painel", () => {
    const rompida: CamadasAnalise = {
      ...vazio,
      consolidacoes: [{ tipo: "consolidacao", topo: 190, base: 180, t_inicio: T0 + 10 * M, status: "rompida", t_rompimento: T0 + 30 * M }],
    };
    const els = elementosCamadas(rompida, { ...todas, consolidacao: true }, conv);
    expect(els[0]).toMatchObject({ tipo: "caixa", x0: 10, x1: 30, status: "rompida" });
  });
});
