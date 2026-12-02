import { describe, expect, it } from "vitest";
import type { Desenho } from "@/lib/api/tipos";
import {
  arredondarDesenho,
  criarDesenho,
  descreverDesenho,
  distanciaAoSegmento,
  HistoricoDesenhos,
  MAX_PASSOS_DESFAZER,
  LIMITE_LAYOUT_BYTES,
  moverDesenho,
  tamanhoLayout,
  segmentoNaTela,
  validarDesenhos,
} from "@/lib/grafico/desenhos";

const A = { t: 1_000, preco: 100 };
const B = { t: 2_000, preco: 110 };

describe("desenhos v2", () => {
  it("cria cada tipo a partir dos cliques", () => {
    expect(criarDesenho("linha", "1", [A])).toEqual({ id: "1", tipo: "linha", preco: 100 });
    expect(criarDesenho("raioH", "2", [A])).toEqual({ id: "2", tipo: "raioH", a: A });
    expect(criarDesenho("zona", "3", [B, A])).toEqual({ id: "3", tipo: "zona", de: 100, ate: 110 });
    expect(criarDesenho("tendencia", "4", [B, A])).toEqual({ id: "4", tipo: "tendencia", a: A, b: B });
    expect(criarDesenho("raio", "5", [A, B])).toEqual({ id: "5", tipo: "raio", a: A, b: B });
    expect(criarDesenho("tendencia", "6", [A])).toBeNull();
  });

  it("descreve em pt-BR", () => {
    expect(descreverDesenho({ id: "1", tipo: "linha", preco: 60620.54 })).toBe("Linha 60.620,54");
    expect(descreverDesenho({ id: "1", tipo: "tendencia", a: A, b: B })).toBe("Tendência 100,00 → 110,00");
    expect(descreverDesenho({ id: "1", tipo: "raioH", a: A })).toBe("Raio horizontal 100,00");
  });

  it("valida o que vem do layout (v1 continua valendo)", () => {
    const lidos = validarDesenhos([
      { id: "a", tipo: "linha", preco: 1 },
      { id: "b", tipo: "zona", de: 1, ate: 2 },
      { id: "c", tipo: "tendencia", a: A, b: B },
      { id: "c", tipo: "linha", preco: 3 }, // id repetido
      { id: "d", tipo: "raio", a: A }, // falta b
      { id: "e", tipo: "zona", de: 3, ate: 1 }, // invertida
      { id: "f", tipo: "x" },
      null,
    ]);
    expect(lidos.map((d) => d.id)).toEqual(["a", "b", "c"]);
    expect(validarDesenhos("lixo")).toEqual([]);
  });

  it("move o desenho inteiro", () => {
    expect(moverDesenho({ id: "1", tipo: "tendencia", a: A, b: B }, 60_000, -5)).toEqual({
      id: "1",
      tipo: "tendencia",
      a: { t: 61_000, preco: 95 },
      b: { t: 62_000, preco: 105 },
    });
    expect(moverDesenho({ id: "1", tipo: "zona", de: 1, ate: 2 }, 9, 1)).toEqual({ id: "1", tipo: "zona", de: 2, ate: 3 });
  });

  it("desfazer e refazer", () => {
    const d1: Desenho = { id: "1", tipo: "linha", preco: 1 };
    const d2: Desenho = { id: "2", tipo: "linha", preco: 2 };
    const h = new HistoricoDesenhos([]);
    expect(h.podeDesfazer).toBe(false);
    h.aplicar([d1]);
    h.aplicar([d1, d2]);
    expect(h.desfazer()).toEqual([d1]);
    expect(h.desfazer()).toEqual([]);
    expect(h.desfazer()).toBeNull();
    expect(h.refazer()).toEqual([d1]);
    h.aplicar([d2]); // ação nova apaga o futuro
    expect(h.podeRefazer).toBe(false);
    expect(h.lista).toEqual([d2]);
    for (let i = 0; i < MAX_PASSOS_DESFAZER + 10; i++) h.aplicar([]);
    let n = 0;
    while (h.desfazer()) n++;
    expect(n).toBe(MAX_PASSOS_DESFAZER);
    h.reiniciar([d1]);
    expect(h.podeDesfazer).toBe(false);
  });

  it("geometria: tendência, raio até a borda e raio horizontal", () => {
    const a = { x: 100, y: 200 };
    const b = { x: 200, y: 150 };
    expect(segmentoNaTela("tendencia", a, b, 1000)).toEqual([a, b]);
    expect(segmentoNaTela("raio", a, b, 1000)).toEqual([a, { x: 1000, y: -250 }]);
    expect(segmentoNaTela("raio", b, a, 1000)).toEqual([b, { x: 0, y: 250 }]);
    expect(segmentoNaTela("raioH", a, null, 1000)).toEqual([a, { x: 1000, y: 200 }]);
    expect(segmentoNaTela("raioH", { x: 1200, y: 1 }, null, 1000)).toBeNull();
    expect(segmentoNaTela("tendencia", a, null, 1000)).toBeNull();
    expect(distanciaAoSegmento({ x: 150, y: 0 }, [{ x: 0, y: 0 }, { x: 300, y: 0 }])).toBe(0);
    expect(distanciaAoSegmento({ x: 400, y: 40 }, [{ x: 0, y: 0 }, { x: 300, y: 0 }])).toBe(Math.hypot(100, 40));
  });
});

describe("desenhos: precisão e tamanho", () => {
  it("arredonda os preços das âncoras às casas do ativo e mantém o tempo", () => {
    expect(arredondarDesenho({ id: "1", tipo: "linha", preco: 1.234567 }, 2)).toEqual({ id: "1", tipo: "linha", preco: 1.23 });
    expect(arredondarDesenho({ id: "2", tipo: "zona", de: 1.005, ate: 2.349 }, 2)).toEqual({ id: "2", tipo: "zona", de: 1.01, ate: 2.35 });
    expect(arredondarDesenho({ id: "3", tipo: "raio", a: { t: 5, preco: 0.123456 }, b: { t: 9, preco: 0.987654 } }, 4)).toEqual({
      id: "3",
      tipo: "raio",
      a: { t: 5, preco: 0.1235 },
      b: { t: 9, preco: 0.9877 },
    });
  });

  it("mover por zero devolve o mesmo objeto (nada mudou)", () => {
    const d: Desenho = { id: "1", tipo: "tendencia", a: A, b: B };
    expect(moverDesenho(d, 0, 0)).toBe(d);
  });

  it("mede o layout em bytes UTF-8 e o limite deixa folga sob os 64 KB do servidor", () => {
    expect(tamanhoLayout({ a: "ç" })).toBe(new TextEncoder().encode('{"a":"ç"}').length);
    expect(LIMITE_LAYOUT_BYTES).toBeLessThanOrEqual(60 * 1024);
  });
});
