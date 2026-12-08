import { describe, expect, it } from "vitest";
import { barrasDoPeriodo, faixaDoPeriodo, inicioDoPeriodo, PERIODOS, precisaMaisHistorico, tempoParaPeriodo, tempoSugerido } from "@/lib/hud/periodos";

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

  it("presets em 1D e 1W: conta de barras e tempo gráfico mantido quando serve", () => {
    expect(barrasDoPeriodo("1A", "1d", FIM)).toBe(365);
    expect(barrasDoPeriodo("1A", "1w", FIM)).toBe(53);
    expect(barrasDoPeriodo("Tudo", "1d", FIM)).toBeNull();
    expect(tempoParaPeriodo("1A", "1d", FIM)).toBe("1d");
    expect(tempoParaPeriodo("1A", "1w", FIM)).toBe("1w");
    expect(tempoParaPeriodo("3M", "1d", FIM)).toBe("1d");
    expect(tempoParaPeriodo("1D", "1d", FIM)).toBe("5m"); // 1 barra não serve
    expect(tempoParaPeriodo("5D", "1w", FIM)).toBe("30m");
    expect(tempoParaPeriodo("1M", "1m", FIM)).toBe("4h"); // 43 mil barras
    expect(tempoParaPeriodo("1D", "5m", FIM)).toBe("5m");
    expect(tempoParaPeriodo("Tudo", "1w", FIM)).toBe("1w");
  });

  it("faixa: do início do preset até a última barra (com folga à direita)", () => {
    const dia = 86_400_000;
    const tempos = Array.from({ length: 400 }, (_, i) => FIM - (399 - i) * dia);
    const f = faixaDoPeriodo("1M", tempos)!;
    expect(f).toEqual({ from: 399 - 30 - 1, to: 405, curto: false });
    expect(faixaDoPeriodo("1A", tempos)!.from).toBe(399 - 365 - 1);
    expect(faixaDoPeriodo("Tudo", tempos)).toBeNull();
    expect(faixaDoPeriodo("1A", [])).toBeNull();
  });

  it("histórico menor que o preset mostra tudo e marca como curto", () => {
    const dia = 86_400_000;
    const tempos = Array.from({ length: 20 }, (_, i) => FIM - (19 - i) * dia);
    const f = faixaDoPeriodo("1A", tempos)!;
    expect(f).toEqual({ from: -1, to: 25, curto: true });
    expect(faixaDoPeriodo("1M", tempos)!.curto).toBe(true);
    expect(faixaDoPeriodo("5D", tempos)!.curto).toBe(false);
  });

  it("pede mais páginas enquanto o início do preset não foi alcançado", () => {
    expect(precisaMaisHistorico("1A", FIM - 100 * 86_400_000, FIM)).toBe(true);
    expect(precisaMaisHistorico("1M", FIM - 100 * 86_400_000, FIM)).toBe(false);
    expect(precisaMaisHistorico("Tudo", FIM, FIM)).toBe(false);
  });
});
