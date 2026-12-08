import { describe, expect, it } from "vitest";
import { PrimitivaCamadas } from "@/components/terminal/primitivaCamadas";
import type { CamadasAnalise } from "@/lib/hud/camadas";

const T0 = 1_700_000_040_000; // minuto cheio
const M = 60_000;

function montar() {
  const prim = new PrimitivaCamadas();
  let pedidos = 0;
  let conversoes = 0;
  prim.attached({
    series: { priceToCoordinate: (p: number) => (200 - p) * 10 },
    // 1 px por minuto a partir de T0 (o eixo do gráfico usa segundos UTC)
    chart: { timeScale: () => ({ timeToCoordinate: (s: number) => (conversoes++, s * 1000 < T0 ? null : (s * 1000 - T0) / M) }) },
    requestUpdate: () => void pedidos++,
  } as never);
  return { prim, pedidos: () => pedidos, conversoes: () => conversoes };
}

function pintar(prim: PrimitivaCamadas, passes: ("fundo" | "frente")[] = ["fundo", "frente"]) {
  const chamadas: string[] = [];
  const ctx = new Proxy(
    {},
    {
      get: (_, nome: string) => (...args: unknown[]) => {
        if (nome === "measureText") return { width: 30 };
        chamadas.push(nome === "fillText" ? `fillText:${String(args[0])}` : nome);
      },
      set: () => true,
    },
  ) as CanvasRenderingContext2D;
  const alvo = { useMediaCoordinateSpace: (f: (a: unknown) => void) => f({ context: ctx, mediaSize: { width: 500, height: 300 } }) };
  for (const v of prim.paneViews()) {
    const r = v.renderer()!;
    if (passes.includes("fundo")) r.drawBackground?.(alvo as never);
    if (passes.includes("frente")) r.draw(alvo as never);
  }
  return chamadas;
}

const dados: CamadasAnalise = {
  pivos: [{ t: T0 + 10 * M, preco: 190, rotulo: "HH" }],
  eventos: [{ tipo: "BOS", sentido: 1, preco: 190, t_origem: T0 + 10 * M, t: T0 + 30 * M }],
  zonas: [{ tipo: "oferta", de: 191, ate: 193, toques: 4, forca: "forte", t_inicio: T0 + 5 * M }],
  regimes: [{ t_ini: T0, t_fim: T0 + 20 * M, tendencia: 1 }],
};
const todas = { zonas: true, estrutura: true, pivos: true, regimes: true };

describe("PrimitivaCamadas", () => {
  it("desenha zona (com rótulo), BOS, pivô e regime quando tudo está ligado", () => {
    const { prim, pedidos } = montar();
    prim.definir(dados, todas, "1m");
    expect(pedidos()).toBe(1);
    const c = pintar(prim);
    expect(c).toContain("fillText:Oferta · 4 toques · forte");
    expect(c).toContain("fillText:BOS");
    expect(c).toContain("fillText:HH");
    expect(c.filter((x) => x === "fillRect").length).toBeGreaterThanOrEqual(2); // regime + zona
    expect(c).toContain("stroke"); // linha do BOS
  });

  it("cada interruptor remove só a sua camada", () => {
    const { prim } = montar();
    prim.definir(dados, { ...todas, zonas: false }, "1m");
    let c = pintar(prim);
    expect(c.some((x) => x.startsWith("fillText:Oferta"))).toBe(false);
    expect(c).toContain("fillText:BOS");
    prim.definir(dados, { ...todas, estrutura: false, pivos: false }, "1m");
    c = pintar(prim);
    expect(c).not.toContain("fillText:BOS");
    expect(c).not.toContain("fillText:HH");
    expect(c.some((x) => x.startsWith("fillText:Oferta"))).toBe(true);
    prim.definir(dados, { zonas: false, estrutura: false, pivos: false, regimes: false }, "1m");
    expect(pintar(prim)).toEqual([]);
  });

  it("sem dados da análise não desenha nada", () => {
    const { prim } = montar();
    prim.definir(null, todas, "1m");
    expect(pintar(prim)).toEqual([]);
  });

  it("alinha os instantes de 1m à barra do tempo gráfico (15m)", () => {
    const { prim } = montar();
    // 1m de T0+10M cai na barra de 15m que abre antes de T0; x é null (fora da série) e o pivô some sem quebrar
    prim.definir({ ...dados, zonas: [], eventos: [], regimes: [] }, todas, "15m");
    expect(() => pintar(prim)).not.toThrow();
  });

  it("calcula a lista de elementos uma vez por quadro e a divide entre fundo e frente", () => {
    const um = montar();
    um.prim.definir(dados, todas, "1m");
    pintar(um.prim, ["fundo"]);
    const sozinho = um.conversoes();
    expect(sozinho).toBeGreaterThan(0);

    const dois = montar();
    dois.prim.definir(dados, todas, "1m");
    pintar(dois.prim);
    expect(dois.conversoes()).toBe(sozinho); // o passe da frente reaproveita o do fundo

    // novo quadro (updateAllViews): recalcula
    dois.prim.updateAllViews();
    pintar(dois.prim);
    expect(dois.conversoes()).toBe(sozinho * 2);
  });

  it("rótulo de pivô: preenchimento sólido com a cor do texto (legível no tema claro)", () => {
    const { prim } = montar();
    prim.definir({ ...dados, zonas: [], eventos: [], regimes: [] }, todas, "1m", { alta: "#0b7a6e", baixa: "#c62828", texto: "#ffffff" });
    const pintados: { fill: string[]; texto: string[] } = { fill: [], texto: [] };
    let cor = "";
    const ctx = new Proxy({}, {
      get: (_, nome: string) => (...args: unknown[]) => {
        if (nome === "measureText") return { width: 30 };
        if (nome === "fill") pintados.fill.push(cor);
        if (nome === "fillText") pintados.texto.push(cor, String(args[0]));
      },
      set: (_, nome: string, v: string) => {
        if (nome === "fillStyle") cor = v;
        return true;
      },
    }) as CanvasRenderingContext2D;
    const alvo = { useMediaCoordinateSpace: (f: (a: unknown) => void) => f({ context: ctx, mediaSize: { width: 500, height: 300 } }) };
    for (const v of prim.paneViews()) v.renderer()!.draw(alvo as never);
    expect(pintados.fill).toEqual(["#0b7a6e"]); // sólido, sem transparência
    expect(pintados.texto).toEqual(["#ffffff", "HH"]);
  });

  it("em 1h e 1d as camadas calculadas no próprio tempo caem exatamente nas barras (sem espremer)", () => {
    for (const [tempo, passo] of [
      ["1h", 3_600_000],
      ["1d", 86_400_000],
    ] as const) {
      const base = Math.floor(T0 / 86_400_000) * 86_400_000; // abertura de um dia (alinhada a 1h e a 1d)
      const pedidos: number[] = [];
      const prim = new PrimitivaCamadas();
      prim.attached({
        series: { priceToCoordinate: (p: number) => (200 - p) * 10 },
        // um pixel por período do tempo gráfico
        chart: { timeScale: () => ({ timeToCoordinate: (s: number) => (pedidos.push(s * 1000), (s * 1000 - base) / passo) }) },
        requestUpdate: () => {},
      } as never);
      prim.definir(
        { pivos: [{ t: base + 3 * passo, preco: 190, rotulo: "HH" }], eventos: [], zonas: [], regimes: [] },
        todas,
        tempo,
      );
      const c = pintar(prim);
      expect(c).toContain("fillText:HH");
      expect(pedidos).toEqual([base + 3 * passo]); // o instante do pivô é a própria abertura da barra
    }
  });
});

