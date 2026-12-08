// Geometria pura das camadas do gráfico (zonas, BOS/CHoCH, pivôs, regimes): converte a análise do
// backend em elementos de tela. A primitiva do lightweight-charts só desenha o que sai daqui.

export type CamadaId = "zonas" | "estrutura" | "pivos" | "regimes";
export type VisibilidadeCamadas = Record<CamadaId, boolean>;

export const VISIBILIDADE_PADRAO: VisibilidadeCamadas = { zonas: true, estrutura: true, pivos: true, regimes: false };

export const ROTULOS_CAMADAS: Record<CamadaId, string> = {
  zonas: "Zonas de oferta e demanda",
  estrutura: "Estrutura (BOS/CHoCH)",
  pivos: "Topos e fundos",
  regimes: "Regime de tendência",
};

export interface PivoAnalise {
  t: number;
  preco: number;
  rotulo: "HH" | "HL" | "LH" | "LL";
}
export interface EventoAnalise {
  tipo: "BOS" | "CHOCH";
  sentido: 1 | -1;
  preco: number;
  t_origem: number;
  t: number;
}
export interface ZonaAnalise {
  tipo: "oferta" | "demanda";
  de: number;
  ate: number;
  toques: number;
  forca: "fraca" | "moderada" | "forte";
  t_inicio: number;
}
export interface RegimeAnalise {
  t_ini: number;
  t_fim: number;
  tendencia: 1 | -1;
}
export interface CamadasAnalise {
  pivos: PivoAnalise[];
  eventos: EventoAnalise[];
  zonas: ZonaAnalise[];
  regimes: RegimeAnalise[];
}

/** Converte instante (ms) e preço em pixels do painel; `null` quando fora da escala. */
export interface Conversor {
  x(ms: number): number | null;
  y(preco: number): number | null;
  /** Largura útil do painel (a borda direita onde as zonas terminam). */
  largura: number;
}

export type Tom = "alta" | "baixa";

export type Elemento =
  | { tipo: "faixa"; camada: "zonas"; lado: "oferta" | "demanda"; x0: number; x1: number; y0: number; y1: number; tom: Tom }
  | { tipo: "linha"; camada: "estrutura"; x0: number; x1: number; y: number; tom: Tom }
  | { tipo: "tag"; camada: CamadaId; x: number; y: number; texto: string; tom: Tom }
  | { tipo: "banda"; camada: "regimes"; x0: number; x1: number; tom: Tom };

const ALTURA_TAG = 14;
const FOLGA = 3;

export function textoZona(z: ZonaAnalise): string {
  const nome = z.tipo === "oferta" ? "Oferta" : "Demanda";
  return `${nome} · ${z.toques} ${z.toques === 1 ? "toque" : "toques"} · ${z.forca}`;
}

export function elementosCamadas(c: CamadasAnalise | null | undefined, v: VisibilidadeCamadas, conv: Conversor): Elemento[] {
  if (!c) return [];
  const saida: Elemento[] = [];

  if (v.regimes) {
    for (const r of c.regimes) {
      const a = conv.x(r.t_ini);
      const b = conv.x(r.t_fim);
      if (a === null && b === null) continue;
      saida.push({ tipo: "banda", camada: "regimes", x0: a ?? 0, x1: b ?? conv.largura, tom: r.tendencia > 0 ? "alta" : "baixa" });
    }
  }
  if (v.zonas) {
    for (const z of c.zonas) {
      const ya = conv.y(z.ate);
      const yb = conv.y(z.de);
      if (ya === null || yb === null) continue;
      const x0 = Math.max(0, conv.x(z.t_inicio) ?? 0);
      const y0 = Math.min(ya, yb);
      const y1 = Math.max(ya, yb);
      const tom: Tom = z.tipo === "oferta" ? "baixa" : "alta";
      saida.push({ tipo: "faixa", camada: "zonas", lado: z.tipo, x0, x1: conv.largura, y0, y1, tom });
      saida.push({ tipo: "tag", camada: "zonas", x: x0 + 6, y: y0 + 2, texto: textoZona(z), tom });
    }
  }
  if (v.estrutura) {
    for (const e of c.eventos) {
      const y = conv.y(e.preco);
      const a = conv.x(e.t_origem);
      const b = conv.x(e.t);
      if (y === null || a === null || b === null) continue;
      const tom: Tom = e.sentido > 0 ? "alta" : "baixa";
      saida.push({ tipo: "linha", camada: "estrutura", x0: a, x1: b, y, tom });
      const meio = (a + b) / 2;
      saida.push({ tipo: "tag", camada: "estrutura", x: meio, y: e.sentido > 0 ? y - ALTURA_TAG - FOLGA : y + FOLGA, texto: e.tipo === "BOS" ? "BOS" : "CHoCH", tom });
    }
  }
  if (v.pivos) {
    for (const p of c.pivos) {
      const x = conv.x(p.t);
      const y = conv.y(p.preco);
      if (x === null || y === null) continue;
      const topo = p.rotulo === "HH" || p.rotulo === "LH";
      saida.push({ tipo: "tag", camada: "pivos", x, y: topo ? y - ALTURA_TAG - FOLGA : y + FOLGA, texto: p.rotulo, tom: p.rotulo === "HH" || p.rotulo === "HL" ? "alta" : "baixa" });
    }
  }
  return saida;
}
