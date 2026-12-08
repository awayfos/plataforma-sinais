import { describe, expect, it } from "vitest";
import { elementosCamadas, VISIBILIDADE_PADRAO, type CamadasAnalise, type Conversor } from "@/lib/hud/camadas";

// Conversor linear de teste: 1 px por minuto a partir de T0; preço 100 em y=0, cada 1 de preço = 10 px para baixo.
const T0 = 1_700_000_000_000;
const M = 60_000;
const conv: Conversor = {
  x: (ms) => (ms < T0 ? null : (ms - T0) / M),
  y: (p) => (200 - p) * 10,
  largura: 500,
};

const camadas: CamadasAnalise = {
  pivos: [
    { t: T0 + 10 * M, preco: 190, rotulo: "HH" },
    { t: T0 + 20 * M, preco: 180, rotulo: "HL" },
    { t: T0 + 30 * M, preco: 185, rotulo: "LH" },
    { t: T0 + 40 * M, preco: 170, rotulo: "LL" },
  ],
  eventos: [
    { tipo: "BOS", sentido: 1, preco: 190, t_origem: T0 + 10 * M, t: T0 + 50 * M },
    { tipo: "CHOCH", sentido: -1, preco: 180, t_origem: T0 + 20 * M, t: T0 + 60 * M },
  ],
  zonas: [
    { tipo: "oferta", de: 191, ate: 193, toques: 4, forca: "forte", t_inicio: T0 + 5 * M },
    { tipo: "demanda", de: 170, ate: 171, toques: 3, forca: "moderada", t_inicio: T0 - 100 * M },
  ],
  regimes: [
    { t_ini: T0 + 1 * M, t_fim: T0 + 25 * M, tendencia: 1 },
    { t_ini: T0 + 26 * M, t_fim: T0 + 80 * M, tendencia: -1 },
  ],
};
const todas = { zonas: true, estrutura: true, pivos: true, regimes: true };

describe("elementosCamadas", () => {
  it("zona se estende até a borda direita e leva toques e força no rótulo", () => {
    const els = elementosCamadas(camadas, todas, conv);
    const oferta = els.find((e) => e.tipo === "faixa" && e.camada === "zonas" && e.lado === "oferta");
    expect(oferta).toMatchObject({ x0: 5, x1: 500, y0: 70, y1: 90 });
    const rotulo = els.find((e) => e.tipo === "tag" && e.texto === "Oferta · 4 toques · forte");
    expect(rotulo).toBeDefined();
    // início antes dos dados: encosta na borda esquerda em vez de sumir
    const demanda = els.find((e) => e.tipo === "faixa" && e.camada === "zonas" && e.lado === "demanda");
    expect(demanda).toMatchObject({ x0: 0, x1: 500 });
    expect(els.some((e) => e.tipo === "tag" && e.texto === "Demanda · 3 toques · moderada")).toBe(true);
  });

  it("BOS/CHoCH viram linhas entre origem e rompimento, com tag", () => {
    const els = elementosCamadas(camadas, todas, conv);
    const linhas = els.filter((e) => e.tipo === "linha" && e.camada === "estrutura");
    expect(linhas).toHaveLength(2);
    expect(linhas[0]).toMatchObject({ x0: 10, x1: 50, y: 100 });
    expect(els.filter((e) => e.tipo === "tag" && ["BOS", "CHoCH"].includes(e.texto))).toHaveLength(2);
  });

  it("pivôs: rótulos acima dos topos e abaixo dos fundos, verde para HH/HL e vermelho para LH/LL", () => {
    const tags = elementosCamadas(camadas, { ...todas, zonas: false, estrutura: false, regimes: false }, conv).filter(
      (e) => e.tipo === "tag",
    );
    expect(tags.map((t) => t.texto)).toEqual(["HH", "HL", "LH", "LL"]);
    const hh = tags[0]!;
    const hl = tags[1]!;
    expect(hh.y).toBeLessThan(100); // acima do preço do pivô (y=100)
    expect(hl.y).toBeGreaterThan(200); // abaixo do fundo (y=200)
    expect(hh.tom).toBe("alta");
    expect(tags[2]!.tom).toBe("baixa");
  });

  it("regimes viram bandas de altura total com a cor da tendência", () => {
    const bandas = elementosCamadas(camadas, { ...todas, zonas: false, estrutura: false, pivos: false }, conv);
    expect(bandas).toHaveLength(2);
    expect(bandas[0]).toMatchObject({ tipo: "banda", x0: 1, x1: 25, tom: "alta" });
    expect(bandas[1]).toMatchObject({ x0: 26, x1: 80, tom: "baixa" });
  });

  it("cada camada desligada some do desenho", () => {
    expect(elementosCamadas(camadas, { zonas: false, estrutura: false, pivos: false, regimes: false }, conv)).toEqual([]);
    const soZonas = elementosCamadas(camadas, { ...VISIBILIDADE_PADRAO, zonas: true, estrutura: false, pivos: false, regimes: false }, conv);
    expect(soZonas.every((e) => e.camada === "zonas")).toBe(true);
  });

  it("ignora elementos sem coordenada e aceita análise sem camadas", () => {
    expect(elementosCamadas(null, todas, conv)).toEqual([]);
    const semY: Conversor = { ...conv, y: () => null };
    expect(elementosCamadas(camadas, { ...todas, regimes: false }, semY)).toEqual([]);
    const fora: Conversor = { ...conv, x: () => null };
    const els = elementosCamadas({ ...camadas, regimes: [{ t_ini: 1, t_fim: 2, tendencia: 1 }] }, { ...todas, zonas: false, estrutura: false, pivos: false }, fora);
    expect(els).toEqual([]);
  });
});
