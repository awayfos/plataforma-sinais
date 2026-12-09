import { describe, expect, it } from "vitest";
import type { Desenho } from "@/lib/api/tipos";
import {
  HistoricoDesenhos,
  LIMITE_LAYOUT_BYTES,
  PONTOS,
  ancoras,
  aplicarEstilo,
  arredondarDesenho,
  bloquearTodos,
  clonarDesenho,
  comAncora,
  criarDesenho,
  descreverDesenho,
  estiloEfetivo,
  excedeLimite,
  MAX_DESENHOS_POR_ATIVO,
  moverDesenho,
  ocultarTodos,
  tamanhoLayout,
  validarDesenhos,
} from "@/lib/grafico/desenhos";
import { acharAlca, acharDesenho, caixaDaCena, cena, distanciaACena, estenderReta, type Conv } from "@/lib/grafico/geometria";
import { NIVEIS_FIB, contarBarras, formatarDuracao, formatarPct, precoFib, razaoRR, variacaoPct } from "@/lib/grafico/medidas";
import { imaAtivo, precoAderido, restringirHorizontal } from "@/lib/grafico/snap";

// 1 px = 100 ms no eixo x; y = 500 - preço.
const conv: Conv = { x: (t) => t / 100, y: (p) => 500 - p, largura: 800, altura: 600 };
const A = { t: 10_000, preco: 100 }; // (100, 400)
const B = { t: 30_000, preco: 150 }; // (300, 350)

describe("criação de cada ferramenta", () => {
  it("quantos cliques cada uma pede", () => {
    expect(PONTOS.tendencia).toBe(2);
    expect(PONTOS.canal).toBe(3);
    expect(PONTOS.linha).toBe(1);
    expect(PONTOS.vertical).toBe(1);
    expect(PONTOS.texto).toBe(1);
    expect(PONTOS.long).toBe(2);
    expect(PONTOS.fib).toBe(2);
  });

  it("cria os tipos novos", () => {
    expect(criarDesenho("vertical", "1", [A])).toEqual({ id: "1", tipo: "vertical", t: 10_000 });
    expect(criarDesenho("reta", "2", [B, A])).toEqual({ id: "2", tipo: "reta", a: A, b: B });
    expect(criarDesenho("retangulo", "3", [B, A])).toEqual({ id: "3", tipo: "retangulo", a: B, b: A });
    expect(criarDesenho("fib", "4", [A, B])).toEqual({ id: "4", tipo: "fib", a: A, b: B });
    expect(criarDesenho("regua", "5", [A, B])).toEqual({ id: "5", tipo: "regua", a: A, b: B });
    expect(criarDesenho("texto", "6", [A])).toEqual({ id: "6", tipo: "texto", a: A, texto: "Texto" });
    const c = { t: 20_000, preco: 130 };
    expect(criarDesenho("canal", "7", [A, B, c])).toEqual({ id: "7", tipo: "canal", a: A, b: B, c });
    expect(criarDesenho("canal", "8", [A, B])).toBeNull();
  });

  it("posição long/short: stop espelhado pela metade do alvo (R:R 2)", () => {
    const l = criarDesenho("long", "1", [{ t: 1, preco: 100 }, { t: 5, preco: 110 }])!;
    expect(l).toEqual({ id: "1", tipo: "posicao", lado: "long", a: { t: 1, preco: 100 }, b: { t: 5, preco: 110 }, stop: 95 });
    const s = criarDesenho("short", "2", [{ t: 1, preco: 100 }, { t: 5, preco: 90 }])!;
    expect(s).toMatchObject({ lado: "short", stop: 105 });
  });
});

describe("âncoras e alças", () => {
  it("lista e troca uma âncora", () => {
    const d: Desenho = { id: "1", tipo: "canal", a: A, b: B, c: { t: 20_000, preco: 130 } };
    expect(ancoras(d)).toHaveLength(3);
    const novo = comAncora(d, 1, { t: 40_000, preco: 160 });
    expect(novo).toMatchObject({ b: { t: 40_000, preco: 160 }, a: A });
    expect(ancoras({ id: "1", tipo: "linha", preco: 1 })).toEqual([]);
  });

  it("posição: stop é a 3ª âncora; arrastá-la muda o stop e a largura (tempo do alvo)", () => {
    const p = criarDesenho("long", "1", [A, B])!;
    const a = ancoras(p);
    expect(a[2]).toEqual({ t: B.t, preco: 75 });
    expect(comAncora(p, 2, { t: 99, preco: 90 })).toMatchObject({ stop: 90, b: { t: 99, preco: 150 } });
  });

  it("mover o desenho inteiro cobre os tipos novos", () => {
    expect(moverDesenho({ id: "1", tipo: "vertical", t: 5 }, 10, 99)).toEqual({ id: "1", tipo: "vertical", t: 15 });
    const f = moverDesenho({ id: "1", tipo: "fib", a: A, b: B }, 1000, 5);
    expect(f).toMatchObject({ a: { t: 11_000, preco: 105 }, b: { t: 31_000, preco: 155 } });
    const p = moverDesenho(criarDesenho("long", "1", [A, B])!, 0, 10);
    expect(p).toMatchObject({ stop: 85, a: { preco: 110 }, b: { preco: 160 } });
    const c = moverDesenho({ id: "1", tipo: "canal", a: A, b: B, c: { t: 20_000, preco: 130 } }, 0, 1);
    expect(c).toMatchObject({ c: { preco: 131 } });
  });
});

describe("estilo, bloqueio e visibilidade", () => {
  it("estilo efetivo: padrão por ferramenta, sobreposto pelo desenho", () => {
    const raio = estiloEfetivo({ id: "1", tipo: "raio", a: A, b: B });
    expect(raio).toMatchObject({ espessura: 1.5, linha: "solida", estenderDir: true, estenderEsq: false });
    expect(estiloEfetivo({ id: "1", tipo: "reta", a: A, b: B })).toMatchObject({ estenderEsq: true, estenderDir: true });
    const d = aplicarEstilo({ id: "1", tipo: "raio", a: A, b: B }, { cor: "#ff0000", estenderDir: false });
    expect(estiloEfetivo(d)).toMatchObject({ cor: "#ff0000", estenderDir: false });
  });

  it("clonar muda o id, desloca e solta o bloqueio", () => {
    const d: Desenho = { id: "1", tipo: "linha", preco: 100, bloqueado: true, estilo: { cor: "#00ff00" } };
    const c = clonarDesenho(d, "2", 0, 5);
    expect(c).toMatchObject({ id: "2", preco: 105, estilo: { cor: "#00ff00" } });
    expect(c.bloqueado).toBe(false);
  });

  it("ocultar e bloquear todos mantêm a identidade quando nada muda", () => {
    const l: Desenho[] = [{ id: "1", tipo: "linha", preco: 1, oculto: true }, { id: "2", tipo: "linha", preco: 2 }];
    const oc = ocultarTodos(l, true);
    expect(oc.every((d) => d.oculto)).toBe(true);
    expect(oc[0]).toBe(l[0]);
    expect(bloquearTodos(l, false)).toEqual(l);
    expect(bloquearTodos(l, true).every((d) => d.bloqueado)).toBe(true);
  });
});

describe("serialização", () => {
  const todos: Desenho[] = [
    { id: "a", tipo: "vertical", t: 5 },
    { id: "b", tipo: "reta", a: A, b: B, estilo: { cor: "#aabbcc", espessura: 2, linha: "tracejada", estenderEsq: true } },
    { id: "c", tipo: "canal", a: A, b: B, c: A },
    { id: "d", tipo: "retangulo", a: A, b: B, bloqueado: true },
    { id: "e", tipo: "fib", a: A, b: B, oculto: true },
    { id: "f", tipo: "texto", a: A, texto: "oi" },
    { id: "g", tipo: "regua", a: A, b: B },
    { id: "h", tipo: "posicao", lado: "short", a: A, b: B, stop: 3 },
  ];

  it("ida e volta pelo JSON preserva tudo", () => {
    expect(validarDesenhos(JSON.parse(JSON.stringify(todos)))).toEqual(todos);
  });

  it("descarta formatos inválidos e limpa estilo ruim", () => {
    const l = validarDesenhos([
      { id: "1", tipo: "canal", a: A, b: B },
      { id: "2", tipo: "posicao", lado: "x", a: A, b: B, stop: 1 },
      { id: "3", tipo: "texto", a: A, texto: 5 },
      { id: "4", tipo: "vertical", t: "x" },
      { id: "5", tipo: "linha", preco: 1, estilo: { cor: "vermelho", espessura: 99, linha: "x", estenderDir: "sim" }, oculto: "s" },
    ]);
    expect(l).toHaveLength(1);
    expect(l[0]).toEqual({ id: "5", tipo: "linha", preco: 1 });
  });

  it("texto longo é cortado", () => {
    const l = validarDesenhos([{ id: "1", tipo: "texto", a: A, texto: "x".repeat(500) }]);
    expect((l[0] as { texto: string }).texto).toHaveLength(200);
  });

  it("arredonda preços dos tipos novos", () => {
    const d = arredondarDesenho({ id: "1", tipo: "posicao", lado: "long", a: { t: 1, preco: 1.005 }, b: { t: 2, preco: 2.123456 }, stop: 0.333333 }, 2);
    expect(d).toMatchObject({ a: { preco: 1.01 }, b: { preco: 2.12 }, stop: 0.33 });
    const c = arredondarDesenho({ id: "1", tipo: "canal", a: A, b: B, c: { t: 1, preco: 1.0049 } }, 2);
    expect(c).toMatchObject({ c: { preco: 1 } });
  });

  it("o limite de layout continua em 60 KB", () => {
    expect(LIMITE_LAYOUT_BYTES).toBe(56 * 1024); // folga sobre os 64 KB do servidor
    expect(tamanhoLayout({ desenhos: { X: todos } })).toBeLessThan(LIMITE_LAYOUT_BYTES);
  });

  it("descreve os novos", () => {
    expect(descreverDesenho({ id: "1", tipo: "vertical", t: 0 })).toMatch(/^Linha vertical/);
    expect(descreverDesenho({ id: "1", tipo: "fib", a: A, b: B })).toBe("Fibonacci 100,00 → 150,00");
    expect(descreverDesenho({ id: "1", tipo: "texto", a: A, texto: "alvo" })).toBe("Texto: alvo");
    expect(descreverDesenho(criarDesenho("long", "1", [A, B])!)).toBe("Long 100,00 → 150,00");
  });
});

describe("desfazer em todas as ações", () => {
  it("estilo, bloqueio, ocultar, clonar e apagar entram no histórico", () => {
    const d: Desenho = { id: "1", tipo: "tendencia", a: A, b: B };
    const h = new HistoricoDesenhos([d]);
    h.aplicar([aplicarEstilo(d, { cor: "#112233" })]);
    h.aplicar(ocultarTodos(h.lista, true));
    h.aplicar(bloquearTodos(h.lista, true));
    h.aplicar([...h.lista, clonarDesenho(h.lista[0]!, "2", 0, 1)]);
    h.aplicar([]);
    let passos = 0;
    while (h.desfazer()) passos++;
    expect(passos).toBe(5);
    expect(h.lista).toEqual([d]);
    expect(h.refazer()).toMatchObject([{ estilo: { cor: "#112233" } }]);
  });
});

describe("medidas", () => {
  it("variação %, barras, duração, R:R, fib", () => {
    expect(variacaoPct(100, 110)).toBeCloseTo(10, 6);
    expect(variacaoPct(0, 5)).toBeNull();
    expect(variacaoPct(200, 150)).toBeCloseTo(-25, 6);
    expect(contarBarras(0, 300_000, 60_000)).toBe(5);
    expect(contarBarras(300_000, 0, 60_000)).toBe(-5);
    expect(formatarDuracao(45 * 60_000)).toBe("45min");
    expect(formatarDuracao(200 * 60_000)).toBe("3h 20min");
    expect(formatarDuracao(26 * 3_600_000)).toBe("1d 2h");
    expect(formatarDuracao(0)).toBe("0min");
    expect(formatarPct(1.234)).toBe("+1,23%");
    expect(formatarPct(-0.5)).toBe("-0,50%");
    expect(razaoRR(100, 95, 110)).toBeCloseTo(2, 6);
    expect(razaoRR(100, 100, 110)).toBeNull();
    expect(NIVEIS_FIB).toEqual([0, 0.236, 0.382, 0.5, 0.618, 0.786, 1]);
    expect(precoFib(100, 200, 0)).toBe(200); // 0% no segundo ponto
    expect(precoFib(100, 200, 1)).toBe(100);
    expect(precoFib(100, 200, 0.5)).toBe(150);
  });
});

describe("geometria", () => {
  it("estenderReta: segmento, raio e reta cheia dentro da caixa", () => {
    const a = { x: 100, y: 400 };
    const b = { x: 300, y: 300 };
    expect(estenderReta(a, b, false, false, 800, 600)).toEqual([a, b]);
    const [, fim] = estenderReta(a, b, false, true, 800, 600);
    expect(fim.x).toBeCloseTo(800, 6);
    expect(fim.y).toBeCloseTo(50, 6);
    const [ini] = estenderReta(a, b, true, false, 800, 600);
    expect(ini.x).toBeCloseTo(0, 6);
    expect(ini.y).toBeCloseTo(450, 6);
    // vertical estende até o topo/base
    const [v1, v2] = estenderReta({ x: 5, y: 10 }, { x: 5, y: 20 }, true, true, 800, 600);
    expect([v1.y, v2.y]).toEqual([0, 600]);
  });

  it("tendência com extensão do estilo", () => {
    const d: Desenho = { id: "1", tipo: "tendencia", a: A, b: B, estilo: { estenderDir: true } };
    const c = cena(d, conv)!;
    const s = c.formas[0]!;
    expect(s.k).toBe("seg");
    if (s.k === "seg") expect(s.b.x).toBeCloseTo(800, 6);
    expect(c.alcas).toEqual([{ x: 100, y: 400 }, { x: 300, y: 350 }]);
  });

  it("hit-test de segmento, linha horizontal e vertical", () => {
    const t: Desenho = { id: "t", tipo: "tendencia", a: A, b: B };
    expect(distanciaACena({ x: 200, y: 375 }, cena(t, conv)!)).toBeCloseTo(0, 6);
    expect(distanciaACena({ x: 200, y: 390 }, cena(t, conv)!)).toBeGreaterThan(10);
    const h: Desenho = { id: "h", tipo: "linha", preco: 100 };
    expect(distanciaACena({ x: 700, y: 403 }, cena(h, conv)!)).toBeCloseTo(3, 6);
    const v: Desenho = { id: "v", tipo: "vertical", t: 20_000 };
    expect(distanciaACena({ x: 205, y: 10 }, cena(v, conv)!)).toBeCloseTo(5, 6);
  });

  it("hit-test do retângulo: dentro vale; fib só pelas linhas", () => {
    const r: Desenho = { id: "r", tipo: "retangulo", a: A, b: B };
    expect(distanciaACena({ x: 200, y: 380 }, cena(r, conv)!)).toBeLessThan(6);
    expect(distanciaACena({ x: 500, y: 380 }, cena(r, conv)!)).toBeGreaterThan(100);
    const f: Desenho = { id: "f", tipo: "fib", a: A, b: B };
    const cf = cena(f, conv)!;
    // 0,5 → preço 125 → y 375, entre x 100 e 300
    expect(distanciaACena({ x: 200, y: 375 }, cf)).toBeCloseTo(0, 6);
    expect(distanciaACena({ x: 250, y: 377 }, cf)).toBeCloseTo(2, 6);
  });

  it("fib: um rótulo por nível, com o nível e o preço", () => {
    const f: Desenho = { id: "f", tipo: "fib", a: A, b: B };
    const c = cena(f, conv, { casas: 2 })!;
    expect(c.rotulos).toHaveLength(7);
    expect(c.rotulos[0]!.texto).toBe("0 (150,00)");
    expect(c.rotulos[3]!.texto).toBe("0,5 (125,00)");
    expect(c.rotulos[6]!.texto).toBe("1 (100,00)");
  });

  it("régua e tendência em desenho mostram Δ, % e barras", () => {
    const r: Desenho = { id: "r", tipo: "regua", a: { t: 0, preco: 100 }, b: { t: 12_000_000, preco: 150 } };
    const c = cena(r, conv, { casas: 2, duracao: 60_000 })!;
    expect(c.rotulos[0]!.texto).toBe("+50,00 (+50,00%) · 200 barras · 3h 20min");
    const t: Desenho = { id: "t", tipo: "tendencia", a: A, b: B };
    expect(cena(t, conv, { casas: 2, duracao: 60_000 })!.rotulos).toHaveLength(0);
    expect(cena(t, conv, { casas: 2, duracao: 60_000, medida: true })!.rotulos[0]!.texto).toContain("+50,00%");
  });

  it("posição: zonas de lucro/perda, R:R e três alças", () => {
    const p = criarDesenho("long", "p", [A, B])!;
    const c = cena(p, conv, { casas: 2 })!;
    expect(c.alcas).toHaveLength(3);
    expect(c.rotulos.some((r) => r.texto.includes("R:R 1:2,00"))).toBe(true);
    const zonas = c.formas.filter((f) => f.k === "ret");
    expect(zonas).toHaveLength(2);
  });

  it("canal: duas retas paralelas, a segunda passa pelo ponto c", () => {
    const d: Desenho = { id: "c", tipo: "canal", a: A, b: B, c: { t: 20_000, preco: 135 } };
    const c = cena(d, conv)!;
    const segs = c.formas.filter((f) => f.k === "seg");
    expect(segs.length).toBeGreaterThanOrEqual(2);
    // linha base em t=20000 vale 125; c vale 135: a paralela fica 10 acima (y menor)
    expect(distanciaACena({ x: 200, y: 365 }, c)).toBeCloseTo(0, 6);
    expect(distanciaACena({ x: 200, y: 375 }, c)).toBeCloseTo(0, 6);
    expect(c.alcas).toHaveLength(3);
  });

  it("desenho fora da tela (x nulo) não gera cena", () => {
    expect(cena({ id: "1", tipo: "tendencia", a: A, b: B }, { ...conv, x: () => null })).toBeNull();
  });

  it("escolhe o desenho mais perto, o de cima no empate, ignora oculto", () => {
    const l1: Desenho = { id: "1", tipo: "linha", preco: 100 };
    const l2: Desenho = { id: "2", tipo: "linha", preco: 100 };
    const l3: Desenho = { id: "3", tipo: "linha", preco: 104, oculto: true };
    expect(acharDesenho([l1, l2, l3], { x: 10, y: 400 }, conv)?.id).toBe("2");
    expect(acharDesenho([l3], { x: 10, y: 396 }, conv)).toBeNull();
    expect(acharDesenho([l1], { x: 10, y: 450 }, conv)).toBeNull();
  });

  it("acha a alça sob o ponteiro", () => {
    const c = cena({ id: "1", tipo: "tendencia", a: A, b: B }, conv)!;
    expect(acharAlca({ x: 103, y: 402 }, c.alcas)).toBe(0);
    expect(acharAlca({ x: 298, y: 352 }, c.alcas)).toBe(1);
    expect(acharAlca({ x: 200, y: 375 }, c.alcas)).toBe(-1);
  });

  it("caixa da cena para posicionar a mini-barra", () => {
    const c = cena({ id: "1", tipo: "tendencia", a: A, b: B }, conv)!;
    expect(caixaDaCena(c)).toEqual({ x1: 100, y1: 350, x2: 300, y2: 400 });
  });
});

describe("ímã e Shift", () => {
  const k = { o: 100, h: 110, l: 90, c: 105 };
  const paraY = (p: number) => 500 - p;
  it("gruda no OHLC perto e solta longe", () => {
    expect(precoAderido(108, 392, k, paraY, true)).toBe(110);
    expect(precoAderido(130, 370, k, paraY, true)).toBe(130);
    expect(precoAderido(108, 392, k, paraY, false)).toBe(108);
    expect(precoAderido(108, 392, undefined, paraY, true)).toBe(108);
  });
  it("Ctrl inverte o ímã", () => {
    expect(imaAtivo(true, false)).toBe(true);
    expect(imaAtivo(true, true)).toBe(false);
    expect(imaAtivo(false, true)).toBe(true);
  });
  it("Shift prende no preço da outra ponta", () => {
    expect(restringirHorizontal({ t: 9, preco: 55 }, { t: 1, preco: 40 }, true)).toEqual({ t: 9, preco: 40 });
    expect(restringirHorizontal({ t: 9, preco: 55 }, { t: 1, preco: 40 }, false)).toEqual({ t: 9, preco: 55 });
    expect(restringirHorizontal({ t: 9, preco: 55 }, null, true)).toEqual({ t: 9, preco: 55 });
  });
});

describe("limite do layout (antes de cada mudança)", () => {
  const grande = (n: number) => ({ x: "a".repeat(n) });
  it("recusa o que passa do limite e cresce; aceita o que encolhe ou cabe", () => {
    const atual = grande(1000);
    expect(excedeLimite(atual, grande(2000))).toBe(false);
    expect(excedeLimite(atual, grande(LIMITE_LAYOUT_BYTES + 10))).toBe(true);
    // já acima do limite (layout antigo): encolher ou manter vale, crescer não
    const acima = grande(LIMITE_LAYOUT_BYTES + 500);
    expect(excedeLimite(acima, grande(LIMITE_LAYOUT_BYTES + 100))).toBe(false);
    expect(excedeLimite(acima, grande(LIMITE_LAYOUT_BYTES + 900))).toBe(true);
  });
  it("conta bytes UTF-8, como o servidor", () => {
    expect(excedeLimite({}, { x: "é".repeat(LIMITE_LAYOUT_BYTES / 2 + 10) })).toBe(true);
  });
  it("o máximo por ativo é 200", () => {
    expect(MAX_DESENHOS_POR_ATIVO).toBe(200);
  });
});

describe("posição long/short nunca fica invertida", () => {
  it("lado derivado do alvo quando a ferramenta é 'posicao' e o lado explícito é corrigido se o alvo contradiz", () => {
    const cima = criarDesenho("posicao", "1", [{ t: 1, preco: 100 }, { t: 5, preco: 110 }])!;
    const baixo = criarDesenho("posicao", "2", [{ t: 1, preco: 100 }, { t: 5, preco: 90 }])!;
    expect(cima).toMatchObject({ lado: "long", stop: 95 });
    expect(baixo).toMatchObject({ lado: "short", stop: 105 });
    // Ferramenta long com o segundo clique abaixo da entrada: alvo e stop trocam, o lado continua long.
    const l = criarDesenho("long", "3", [{ t: 1, preco: 100 }, { t: 5, preco: 90 }])!;
    expect(l).toMatchObject({ lado: "long", b: { preco: 110 }, stop: 90 });
    const s = criarDesenho("short", "4", [{ t: 1, preco: 100 }, { t: 5, preco: 110 }])!;
    expect(s).toMatchObject({ lado: "short", b: { preco: 90 }, stop: 110 });
  });
  it("alvo do lado certo, stop do lado oposto, em qualquer ferramenta", () => {
    for (const f of ["long", "short", "posicao"] as const) {
      for (const alvo of [90, 110]) {
        const d = criarDesenho(f, "x", [{ t: 1, preco: 100 }, { t: 5, preco: alvo }])! as Extract<Desenho, { tipo: "posicao" }>;
        const sobe = d.lado === "long";
        expect(sobe ? d.b.preco > 100 : d.b.preco < 100).toBe(true);
        expect(sobe ? d.stop < 100 : d.stop > 100).toBe(true);
      }
    }
  });
});
