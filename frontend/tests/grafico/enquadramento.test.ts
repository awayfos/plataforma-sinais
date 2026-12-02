import { describe, expect, it } from "vitest";
import {
  deslocarFaixa,
  faixaInicial,
  faixaTempoReal,
  foraDoTempoReal,
  MARGEM_DIREITA,
  MIN_BARRAS,
  precisaHistorico,
  zoomFaixa,
} from "@/lib/grafico/enquadramento";

describe("enquadramento (B1, B8)", () => {
  it("abre com 8 px por barra e a última perto da borda direita", () => {
    expect(faixaInicial(500, 800)).toEqual({ from: 499 + MARGEM_DIREITA - 100, to: 499 + MARGEM_DIREITA });
    expect(faixaInicial(0, 800)).toBeNull();
  });

  it("histórico curto começa na primeira barra, sem vazio à esquerda", () => {
    const f = faixaInicial(40, 800)!;
    expect(f.from).toBe(-0.5);
    expect(f.to).toBe(39 + MARGEM_DIREITA);
  });

  it("o mesmo enquadramento vale para qualquer tempo gráfico (só depende de n e da largura)", () => {
    expect(faixaInicial(500, 1200)).toEqual(faixaInicial(500, 1200));
    expect(faixaInicial(500, 1200)!.to - faixaInicial(500, 1200)!.from).toBe(150);
  });

  it("zoom segura a borda direita e respeita os limites", () => {
    const f = { from: 400, to: 505 };
    expect(zoomFaixa(f, 0.5)).toEqual({ from: 452.5, to: 505 });
    expect(zoomFaixa({ from: 500, to: 505 }, 0.1).to - zoomFaixa({ from: 500, to: 505 }, 0.1).from).toBe(MIN_BARRAS);
    // afastar não passa da primeira barra (from >= -0.5)
    expect(zoomFaixa({ from: 10, to: 505 }, 3)).toEqual({ from: -0.5, to: 505 });
  });

  it("botão de tempo real só quando a última barra sai da tela", () => {
    expect(foraDoTempoReal({ from: 0, to: 200 }, 500)).toBe(true);
    expect(foraDoTempoReal({ from: 400, to: 505 }, 500)).toBe(false);
    expect(foraDoTempoReal(null, 500)).toBe(false);
    expect(faixaTempoReal({ from: 100, to: 200 }, 500)).toEqual({ from: 405, to: 505 });
  });

  it("pede histórico perto do começo e desloca a janela ao prefixar", () => {
    expect(precisaHistorico({ from: 30, to: 130 })).toBe(true);
    expect(precisaHistorico({ from: 300, to: 400 })).toBe(false);
    expect(precisaHistorico(null)).toBe(false);
    expect(deslocarFaixa({ from: 10, to: 110 }, 500)).toEqual({ from: 510, to: 610 });
  });
});
