// Validação do conteúdo dos cursos do lado do frontend: o mesmo arquivo que o backend serve precisa
// ser renderizável aqui (Markdown do subconjunto, figuras no renderizador, glossário → aula).
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { GraficoDidatico } from "@/components/educacao/GraficoDidatico";
import type { Figura } from "@/lib/api/educacao";
import { glossario } from "@/lib/glossario";
import glossarioAulas from "@/lib/glossarioAulas.json";
import { analisarMarkdown } from "@/lib/markdown";

const PASTA = join(process.cwd(), "..", "backend", "src", "sinais", "aprender", "conteudo");

interface Cabecalho {
  id: string;
  termos: string[];
  fontes: { url: string }[];
  quiz: { alternativas: string[]; correta: number; explicacao: string }[];
  resumo: string[];
}

function aulas(): { cab: Cabecalho; corpo: string }[] {
  return readdirSync(join(PASTA, "aulas"))
    .filter((f) => f.endsWith(".md"))
    .map((f) => {
      const texto = readFileSync(join(PASTA, "aulas", f), "utf-8");
      const fim = texto.indexOf("\n---\n", 4);
      return { cab: JSON.parse(texto.slice(4, fim)) as Cabecalho, corpo: texto.slice(fim + 5) };
    });
}

function figuras(): Figura[] {
  return readdirSync(join(PASTA, "figuras"))
    .filter((f) => f.endsWith(".json"))
    .map((f) => JSON.parse(readFileSync(join(PASTA, "figuras", f), "utf-8")) as Figura);
}

describe("conteúdo dos cursos", () => {
  it("tem 16 aulas, cada uma com fontes https, quiz com gabarito válido e resumo", () => {
    const lista = aulas();
    expect(lista).toHaveLength(16);
    for (const { cab } of lista) {
      expect(cab.fontes.length, cab.id).toBeGreaterThanOrEqual(3);
      for (const f of cab.fontes) expect(f.url).toMatch(/^https:\/\//);
      expect(cab.quiz.length).toBeGreaterThanOrEqual(4);
      for (const p of cab.quiz) {
        expect(p.correta).toBeGreaterThanOrEqual(0);
        expect(p.correta).toBeLessThan(p.alternativas.length);
        expect(p.explicacao.length).toBeGreaterThan(20);
      }
      expect(cab.resumo.length).toBeGreaterThanOrEqual(3);
    }
  });

  it("o Markdown de toda aula cai no subconjunto suportado e as figuras citadas existem", () => {
    const ids = new Set(figuras().map((f) => f.id));
    for (const { cab, corpo } of aulas()) {
      const blocos = analisarMarkdown(corpo);
      expect(blocos.some((b) => b.tipo === "h2" && b.texto === "Erros comuns"), cab.id).toBe(true);
      for (const b of blocos) {
        if (b.tipo === "figura") expect(ids.has(b.id), `${cab.id}: ${b.id}`).toBe(true);
        if (b.tipo === "p") expect(b.texto).not.toMatch(/<[a-z]/i);
      }
    }
  });

  it("todo termo do glossário leva a uma aula que existe", () => {
    const mapa = glossarioAulas as Record<string, string>;
    const ids = new Set(aulas().map((a) => a.cab.id));
    expect(Object.keys(mapa).sort()).toEqual(Object.keys(glossario).sort());
    for (const aula of Object.values(mapa)) expect(ids.has(aula)).toBe(true);
    const doConteudo = Object.fromEntries(aulas().flatMap((a) => a.cab.termos.map((t) => [t, a.cab.id])));
    expect(doConteudo).toEqual(mapa);
  });

  it.each(figuras().map((f) => [f.id, f] as const))("a figura %s renderiza no estilo único", (_id, figura) => {
    const { container, getByRole } = render(<GraficoDidatico figura={figura} />);
    const svg = getByRole("img", { name: figura.titulo });
    expect(svg).toBeInTheDocument();
    const velas = figura.candles.filter((v) => v !== null).length;
    expect(container.querySelectorAll('[data-testid="vela"]')).toHaveLength(velas);
    // Selo obrigatório: ilustrativo ou dado real identificado.
    expect(svg.textContent).toMatch(figura.origem === "ilustrativo" ? /Ilustrativo/ : /Dado real · Binance/);
    // Mesma largura de vela em todas as figuras.
    const corpo = container.querySelector('[data-testid="vela"] rect');
    expect(corpo?.getAttribute("width")).toBe("7");
    expect(container.innerHTML).not.toMatch(/NaN|Infinity/);
  });
});
