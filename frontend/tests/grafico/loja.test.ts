import { describe, expect, it, vi } from "vitest";
import { Loja } from "@/lib/grafico/loja";

describe("Loja", () => {
  it("avisa os ouvintes só quando o valor muda", () => {
    const l = new Loja(1);
    const fn = vi.fn();
    const sair = l.assinar(fn);
    l.definir(1);
    l.definir(2);
    expect(l.ler()).toBe(2);
    expect(fn).toHaveBeenCalledTimes(1);
    sair();
    l.definir(3);
    expect(fn).toHaveBeenCalledTimes(1);
  });
});
