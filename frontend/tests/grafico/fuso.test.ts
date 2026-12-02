import { describe, expect, it } from "vitest";
import { fusoDoTempo, rotuloCursor, rotuloMarca } from "@/lib/grafico/fuso";

const s = (iso: string) => Date.parse(iso) / 1000;

describe("rótulos de tempo (B7, B11)", () => {
  it("intradiário em Brasília; diário e semanal pela data UTC", () => {
    expect(fusoDoTempo("15m")).toBe("America/Sao_Paulo");
    expect(fusoDoTempo("1d")).toBe("UTC");
    expect(rotuloCursor(s("2026-11-27T04:30:00Z"), "15m")).toBe("sex 27 nov '26 01:30");
    expect(rotuloCursor(s("2026-11-27T00:00:00Z"), "1d")).toBe("sex 27 nov '26");
    expect(rotuloCursor(s("2026-11-23T00:00:00Z"), "1w")).toBe("seg 23 nov '26");
  });

  it("marca de hora em Brasília; virada UTC (21:00) vira hora e 00:00 local vira a data", () => {
    expect(rotuloMarca(s("2026-11-27T04:30:00Z"), 3, "15m")).toBe("01:30");
    expect(rotuloMarca(s("2026-11-27T00:00:00Z"), 2, "15m")).toBe("21:00");
    expect(rotuloMarca(s("2026-11-27T03:00:00Z"), 3, "15m")).toBe("27");
    expect(rotuloMarca(s("2026-12-01T03:00:00Z"), 3, "1h")).toBe("dez");
    expect(rotuloMarca(s("2027-01-01T03:00:00Z"), 3, "1h")).toBe("2027");
    expect(rotuloMarca(s("2026-11-27T00:00:00Z"), 2, "1d")).toBe("27");
    expect(rotuloMarca(s("2026-12-01T00:00:00Z"), 1, "1d")).toBe("dez");
  });
});
