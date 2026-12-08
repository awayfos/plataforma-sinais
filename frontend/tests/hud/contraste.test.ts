import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { coresCamadas, CORES_GRAFICO } from "@/lib/hud/tema";

const css = readFileSync(resolve(process.cwd(), "src/app/globals.css"), "utf8");

function bloco(inicio: string): Record<string, string> {
  const i = css.indexOf(inicio);
  const corpo = css.slice(css.indexOf("{", i) + 1, css.indexOf("\n}", i));
  return Object.fromEntries([...corpo.matchAll(/--([\w-]+):\s*(#[0-9a-fA-F]{6})/g)].map((m) => [m[1]!, m[2]!]));
}

function luminancia(hex: string): number {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0]! + 0.7152 * c[1]! + 0.0722 * c[2]!;
}
export function contraste(a: string, b: string): number {
  const [x, y] = [luminancia(a), luminancia(b)].sort((p, q) => q - p);
  return (x! + 0.05) / (y! + 0.05);
}

const TEMAS = { escuro: bloco("@theme {"), claro: bloco('html[data-tema="claro"]') };
const TEXTOS = ["color-texto", "color-suave", "color-apagado", "color-alta", "color-baixa", "color-acento", "color-ouro", "color-alerta", "color-info"];

describe("contraste dos tokens (>= 4,5:1)", () => {
  for (const [tema, t] of Object.entries(TEMAS)) {
    for (const fundo of ["color-painel", "color-fundo"]) {
      for (const texto of TEXTOS) {
        it(`${tema}: ${texto} sobre ${fundo}`, () => {
          expect(t[texto], `${texto} definido`).toBeDefined();
          expect(contraste(t[texto]!, t[fundo]!)).toBeGreaterThanOrEqual(4.5);
        });
      }
    }
  }

  it("as cores do gráfico (canvas) espelham os tokens do tema", () => {
    expect(CORES_GRAFICO.escuro.alta).toBe(TEMAS.escuro["color-alta"]);
    expect(CORES_GRAFICO.claro.baixa).toBe(TEMAS.claro["color-baixa"]);
    expect(CORES_GRAFICO.claro.fundo).toBe(TEMAS.claro["color-painel"]);
    expect(CORES_GRAFICO.escuro.fundo).toBe(TEMAS.escuro["color-fundo"]);
  });
});

describe("etiquetas das camadas no canvas (>= 4,5:1)", () => {
  for (const tema of ["escuro", "claro"] as const) {
    for (const tom of ["alta", "baixa"] as const) {
      it(`${tema}: texto sobre o preenchimento sólido ${tom}`, () => {
        const c = coresCamadas(tema);
        expect(contraste(c.texto, c[tom])).toBeGreaterThanOrEqual(4.5);
      });
    }
  }
});

