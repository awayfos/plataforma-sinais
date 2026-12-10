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
    
    const p1 = c.anterior(10);
    expect(await c.anterior(10)).toBeNull(); // ocupado
    resolver([k(8), k(9)]);
    expect((await p1)!.map((x) => x.t)).toEqual([8, 9]);
    expect(buscar).toHaveBeenCalledWith(10, expect.any(AbortSignal));

    const p2 = c.anterior(8);
    resolver([]);
    expect(await p2).toEqual([]);
    expect(c.acabou).toBe(true);
    expect(await c.anterior(8)).toBeNull();

    c.reiniciar();
    const p3 = c.anterior(100);
    c.reiniciar(); // trocou de ativo no meio
    resolver([k(1)]);
    expect(await p3).toBeNull();
    expect(await c.anterior(undefined)).toBeNull();
  });

  it("reiniciar aborta a requisição em andamento e muda a geração", async () => {
    let sinalRecebido: AbortSignal | undefined;
    const c = new CarregadorHistorico((_ate, sinal) => {
      sinalRecebido = sinal;
      return new Promise<Candle[]>(() => {});
    });
    void c.anterior(10);
    const g = c.geracao;
    expect(sinalRecebido!.aborted).toBe(false);
    c.reiniciar();
    expect(sinalRecebido!.aborted).toBe(true);
    expect(c.geracao).not.toBe(g);
  });
});

describe("1D: junção de páginas de histórico", () => {
  const D = 86_400_000;
  const dia = (n: number) => ({ t: n * D, o: "1", h: "2", l: "0.5", c: "1.5", v: "10" });

  it("página fora de ordem e com a barra de emenda repetida entra uma vez, em ordem", () => {
    const atuais = [dia(10), dia(11)];
    const antigas = [dia(9), dia(7), dia(10), dia(8), dia(8)];
    const { lista, inseridas } = prefixar(atuais, antigas);
    expect(inseridas).toBe(3);
    expect(lista.map((k) => k.t / D)).toEqual([7, 8, 9, 10, 11]);
  });

  it("a barra diária em formação (mesmo t da última) nunca vira barra antiga nem duplica", () => {
    const atuais = [dia(10), dia(11)];
    expect(prefixar(atuais, [dia(11), dia(12)]).lista).toBe(atuais);
  });
});
