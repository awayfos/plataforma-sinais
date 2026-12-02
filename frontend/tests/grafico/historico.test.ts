import { describe, expect, it, vi } from "vitest";
import type { Candle } from "@/lib/api/tipos";
import { CarregadorHistorico, prefixar } from "@/lib/grafico/historico";

const k = (t: number): Candle => ({ t, o: "1", h: "1", l: "1", c: "1", v: "1" });

describe("histórico infinito (B6)", () => {
  it("prefixa só barras mais antigas, em ordem e sem repetição", () => {
    const atuais = [k(10), k(11), k(12)];
    const { lista, inseridas } = prefixar(atuais, [k(9), k(7), k(8), k(10), k(8)]);
    expect(lista.map((x) => x.t)).toEqual([7, 8, 9, 10, 11, 12]);
    expect(inseridas).toBe(3);
    expect(prefixar(atuais, []).lista).toBe(atuais);
    expect(prefixar([], [k(2), k(1)]).lista.map((x) => x.t)).toEqual([1, 2]);
  });

  it("uma página por vez, para no vazio e descarta resposta de outra série", async () => {
    let resolver: (v: Candle[]) => void = () => {};
    const buscar = vi.fn((ate: number) => new Promise<Candle[]>((r) => (resolver = r)).then((p) => p.filter((x) => x.t < ate)));
    const c = new CarregadorHistorico(buscar);
    const sinal = new AbortController().signal;

    const p1 = c.anterior(10, sinal);
    expect(await c.anterior(10, sinal)).toBeNull(); // ocupado
    resolver([k(8), k(9)]);
    expect((await p1)!.map((x) => x.t)).toEqual([8, 9]);
    expect(buscar).toHaveBeenCalledWith(10, sinal);

    const p2 = c.anterior(8, sinal);
    resolver([]);
    expect(await p2).toEqual([]);
    expect(c.acabou).toBe(true);
    expect(await c.anterior(8, sinal)).toBeNull();

    c.reiniciar();
    const p3 = c.anterior(100, sinal);
    c.reiniciar(); // trocou de ativo no meio
    resolver([k(1)]);
    expect(await p3).toBeNull();
    expect(await c.anterior(undefined, sinal)).toBeNull();
  });
});
