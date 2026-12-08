import { describe, expect, it } from "vitest";
import { inicioDoPeriodo, PERIODOS, tempoSugerido } from "@/lib/hud/periodos";

const FIM = Date.UTC(2026, 11, 8, 12);
describe("períodos", () => {
  it("1D e 5D recuam em dias", () => {
    expect(FIM - inicioDoPeriodo("1D", FIM)!).toBe(86_400_000);
    expect(FIM - inicioDoPeriodo("5D", FIM)!).toBe(5 * 86_400_000);
  });
  it("YTD começa em 1º de janeiro (UTC) e Tudo não limita", () => {
    expect(inicioDoPeriodo("YTD", FIM)).toBe(Date.UTC(2026, 0, 1));
    expect(inicioDoPeriodo("Tudo", FIM)).toBeNull();
  });
  it("todo preset tem um tempo gráfico sugerido", () => {
    for (const p of PERIODOS) expect(tempoSugerido(p)).toMatch(/^\d+[mhdw]$/);
  });
});
