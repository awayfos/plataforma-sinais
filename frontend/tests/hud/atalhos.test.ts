import { describe, expect, it } from "vitest";
import { acaoDoAtalho } from "@/lib/hud/atalhos";

describe("atalhos do HUD", () => {
  it("números trocam o tempo gráfico", () => {
    expect(acaoDoAtalho({ key: "3" })).toEqual({ tipo: "tempo", tempo: "15m" });
  });
  it("Shift + letra liga a camada", () => {
    expect(acaoDoAtalho({ key: "Z", shift: true })).toEqual({ tipo: "camada", id: "zonas" });
    expect(acaoDoAtalho({ key: "Q", shift: true })).toBeNull();
  });
  it("não age dentro de campos de texto nem com Alt (ferramentas de desenho)", () => {
    expect(acaoDoAtalho({ key: "t", alvoEditavel: true })).toBeNull();
    expect(acaoDoAtalho({ key: "t", alt: true })).toBeNull();
  });
  it("Ctrl+K e / abrem a busca; Ctrl+Z não é capturado", () => {
    expect(acaoDoAtalho({ key: "k", ctrl: true })).toEqual({ tipo: "busca" });
    expect(acaoDoAtalho({ key: "/" })).toEqual({ tipo: "busca" });
    expect(acaoDoAtalho({ key: "z", ctrl: true })).toBeNull();
  });
});
