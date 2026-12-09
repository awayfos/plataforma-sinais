// Geometria pura das camadas do gráfico (zonas, BOS/CHoCH, pivôs, regimes): converte a análise do
// backend em elementos de tela. A primitiva do lightweight-charts só desenha o que sai daqui.

export type CamadaId = "zonas" | "estrutura" | "pivos" | "regimes";
/** `consolidacao` (faixa de consolidação) é opcional: a camada chega em outra tarefa. */
export type VisibilidadeCamadas = Record<CamadaId, boolean> & { consolidacao?: boolean };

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
/** Caixa de consolidação (API reservada): topo, base, início e situação. */
export interface ConsolidacaoAnalise {
  tipo: "consolidacao";
  topo: number;
  base: number;
  t_inicio: number;
  status: "ativa" | "rompida";
  /** Instante do rompimento: a caixa rompida é desenhada só até aqui. */
  t_rompimento?: number | null;
}
export interface CamadasAnalise {
  consolidacoes?: ConsolidacaoAnalise[];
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
  | { tipo: "faixa"; camada: "zonas"; lado: "oferta" | "demanda"; x0: number; x1: number; y0: number; y1: number; tom: Tom; opacidade: number }
  | { tipo: "caixa"; camada: "consolidacao"; x0: number; x1: number; y0: number; y1: number; status: "ativa" | "rompida" }
  | { tipo: "linha"; camada: "estrutura"; x0: number; x1: number; y: number; tom: Tom }
  | { tipo: "tag"; camada: CamadaId; x: number; y: number; texto: string; tom: Tom; prioridade?: number }
  | { tipo: "banda"; camada: "regimes"; x0: number; x1: number; tom: Tom };

const ALTURA_TAG = 14;
const FOLGA = 3;

export function textoZona(z: ZonaAnalise): string {
  const nome = z.tipo === "oferta" ? "Oferta" : "Demanda";
  return `${nome} · ${z.toques} ${z.toques === 1 ? "toque" : "toques"} · ${z.forca}`;
}

export interface OpcoesCamadas {
  /** ATR (preço) para mesclar zonas próximas e medir o rompimento. */
  atr?: number;
  /** Fechamentos das barras (t em ms): zona fechada além do outro lado some. */
  fechamentos?: { t: number; c: number }[];
  /** Máximo de BOS/CHoCH visíveis (os mais recentes). */
  maxEstrutura?: number;
  /** Duração da barra (ms): eventos iguais em até 3 barras viram um só. */
  duracaoBarra?: number;
}

const PESO_FORCA = { fraca: 0.45, moderada: 0.75, forte: 1 } as const;
const RANK_FORCA = { fraca: 0, moderada: 1, forte: 2 } as const;
export const MAX_ESTRUTURA_PADRAO = 6;
const FRACAO_ATR = 0.25;

/** Une zonas do mesmo tipo que se sobrepõem ou estão a até 0,25×ATR; mantém o máximo de toques e a maior força. */
export function mesclarZonas(zonas: ZonaAnalise[], atr = 0): ZonaAnalise[] {
  const folga = FRACAO_ATR * Math.max(0, atr);
  const saida: ZonaAnalise[] = [];
  for (const tipo of ["oferta", "demanda"] as const) {
    const ordenadas = zonas.filter((z) => z.tipo === tipo).sort((a, b) => a.de - b.de);
    const grupo: ZonaAnalise[] = [];
    for (const z of ordenadas) {
      const atual = grupo.at(-1);
      if (atual && z.de <= atual.ate + folga) {
        grupo[grupo.length - 1] = {
          ...atual,
          ate: Math.max(atual.ate, z.ate),
          toques: Math.max(atual.toques, z.toques),
          forca: RANK_FORCA[z.forca] > RANK_FORCA[atual.forca] ? z.forca : atual.forca,
          t_inicio: Math.min(atual.t_inicio, z.t_inicio),
        };
      } else grupo.push({ ...z });
    }
    saida.push(...grupo);
  }
  return saida;
}

/** Zona fechada de forma decisiva além do lado oposto (oferta: fechamento acima; demanda: abaixo), desde o início. */
export function zonaRompida(z: ZonaAnalise, fechamentos: { t: number; c: number }[], atr = 0): boolean {
  const folga = FRACAO_ATR * Math.max(0, atr);
  return fechamentos.some((k) => k.t > z.t_inicio && (z.tipo === "oferta" ? k.c > z.ate + folga : k.c < z.de - folga));
}

/** ATR simples (média do true range das últimas `n` barras); 0 sem dados. */
export function atrSimples(barras: { h: number; l: number; c: number }[], n = 14): number {
  const trs: number[] = [];
  for (let i = 1; i < barras.length; i++) {
    const b = barras[i]!;
    const pc = barras[i - 1]!.c;
    trs.push(Math.max(b.h - b.l, Math.abs(b.h - pc), Math.abs(b.l - pc)));
  }
  const ult = trs.slice(-n);
  return ult.length === 0 ? 0 : ult.reduce((a, b) => a + b, 0) / ult.length;
}

/** Eventos iguais (mesmo tipo e sentido) em até 3 barras viram um só (o mais recente); fica só o N mais recente. */
export function filtrarEventos(eventos: EventoAnalise[], duracaoBarra = 60_000, max = MAX_ESTRUTURA_PADRAO): EventoAnalise[] {
  const ord = [...eventos].sort((a, b) => a.t - b.t);
  const unicos: EventoAnalise[] = [];
  for (const e of ord) {
    let i = -1;
    for (let j = unicos.length - 1; j >= 0 && i < 0; j--) {
      const u = unicos[j]!;
      if (u.tipo === e.tipo && u.sentido === e.sentido && e.t - u.t <= 3 * duracaoBarra) i = j;
    }
    if (i >= 0) unicos[i] = e;
    else unicos.push(e);
  }
  return unicos.slice(-Math.max(0, max));
}

const larguraTag = (texto: string) => texto.length * 6 + 8;
const PASSOS = [0, 1, 2, 3, 4];

/**
 * Evita sobreposição entre rótulos: por prioridade, tenta a posição natural e depois empilha (para longe do
 * preço, até 4 degraus); se não couber, descarta. `ancora` é o lado natural (rótulos acima sobem).
 */
export function evitarColisoes(tags: Extract<Elemento, { tipo: "tag" }>[]): Extract<Elemento, { tipo: "tag" }>[] {
  type Tag = Extract<Elemento, { tipo: "tag" }>;
  const caixa = (t: Tag) => {
    const w = larguraTag(t.texto);
    const x0 = t.camada === "zonas" ? t.x : t.x - w / 2;
    return { x0, x1: x0 + w, y0: t.y, y1: t.y + ALTURA_TAG };
  };
  const bate = (a: ReturnType<typeof caixa>, b: ReturnType<typeof caixa>) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;
  const ordem = tags.map((t, i) => ({ t, i })).sort((a, b) => (b.t.prioridade ?? 0) - (a.t.prioridade ?? 0) || a.i - b.i);
  const postos: { t: Tag; i: number }[] = [];
  for (const { t, i } of ordem) {
    // Rótulo "acima" (pivô de topo, BOS de alta) sobe; os demais descem.
    const sobe = t.camada === "zonas" ? false : t.tom === "alta" ? t.texto !== "HL" : t.texto === "LH";
    for (const passo of PASSOS) {
      const cand: Tag = { ...t, y: t.y + (sobe ? -1 : 1) * passo * (ALTURA_TAG + 1) };
      const c = caixa(cand);
      if (!postos.some((p) => bate(c, caixa(p.t)))) {
        postos.push({ t: cand, i });
        break;
      }
    }
  }
  return postos.sort((a, b) => a.i - b.i).map((p) => p.t);
}

export function elementosCamadas(c: CamadasAnalise | null | undefined, v: VisibilidadeCamadas, conv: Conversor, o: OpcoesCamadas = {}): Elemento[] {
  if (!c) return [];
  const saida: Elemento[] = [];
  const tags: Extract<Elemento, { tipo: "tag" }>[] = [];

  if (v.regimes) {
    for (const r of c.regimes) {
      const a = conv.x(r.t_ini);
      const b = conv.x(r.t_fim);
      if (a === null && b === null) continue;
      saida.push({ tipo: "banda", camada: "regimes", x0: a ?? 0, x1: b ?? conv.largura, tom: r.tendencia > 0 ? "alta" : "baixa" });
    }
  }
  if (v.zonas) {
    const fim = o.fechamentos ?? [];
    const zonas = mesclarZonas(c.zonas, o.atr ?? 0).filter((z) => !zonaRompida(z, fim, o.atr ?? 0));
    const tIni = Math.min(...zonas.map((z) => z.t_inicio));
    const tFim = Math.max(...zonas.map((z) => z.t_inicio));
    for (const z of zonas) {
      const ya = conv.y(z.ate);
      const yb = conv.y(z.de);
      if (ya === null || yb === null) continue;
      const x0 = Math.max(0, conv.x(z.t_inicio) ?? 0);
      const y0 = Math.min(ya, yb);
      const y1 = Math.max(ya, yb);
      const tom: Tom = z.tipo === "oferta" ? "baixa" : "alta";
      // Mais antiga e mais fraca = mais transparente.
      const idade = tFim > tIni ? (tFim - z.t_inicio) / (tFim - tIni) : 0;
      const opacidade = Math.round(PESO_FORCA[z.forca] * (1 - 0.5 * idade) * 100) / 100;
      saida.push({ tipo: "faixa", camada: "zonas", lado: z.tipo, x0, x1: conv.largura, y0, y1, tom, opacidade });
      tags.push({ tipo: "tag", camada: "zonas", x: x0 + 6, y: y0 + 2, texto: textoZona(z), tom, prioridade: 3 });
    }
  }
  if (v.estrutura) {
    for (const e of filtrarEventos(c.eventos, o.duracaoBarra, o.maxEstrutura)) {
      const y = conv.y(e.preco);
      const a = conv.x(e.t_origem);
      const b = conv.x(e.t);
      if (y === null || a === null || b === null) continue;
      const tom: Tom = e.sentido > 0 ? "alta" : "baixa";
      saida.push({ tipo: "linha", camada: "estrutura", x0: a, x1: b, y, tom });
      const meio = (a + b) / 2;
      tags.push({ tipo: "tag", camada: "estrutura", x: meio, y: e.sentido > 0 ? y - ALTURA_TAG - FOLGA : y + FOLGA, texto: e.tipo === "BOS" ? "BOS" : "CHoCH", tom, prioridade: e.tipo === "CHOCH" ? 2 : 1 });
    }
  }
  if (v.pivos) {
    for (const p of c.pivos) {
      const x = conv.x(p.t);
      const y = conv.y(p.preco);
      if (x === null || y === null) continue;
      const topo = p.rotulo === "HH" || p.rotulo === "LH";
      tags.push({ tipo: "tag", camada: "pivos", x, y: topo ? y - ALTURA_TAG - FOLGA : y + FOLGA, texto: p.rotulo, tom: p.rotulo === "HH" || p.rotulo === "HL" ? "alta" : "baixa", prioridade: 0 });
    }
  }
  if (v.consolidacao) {
    for (const k of c.consolidacoes ?? []) {
      const ya = conv.y(k.topo);
      const yb = conv.y(k.base);
      if (ya === null || yb === null) continue;
      saida.push({ tipo: "caixa", camada: "consolidacao", x0: Math.max(0, conv.x(k.t_inicio) ?? 0), x1: k.status === "rompida" && k.t_rompimento != null ? (conv.x(k.t_rompimento) ?? conv.largura) : conv.largura, y0: Math.min(ya, yb), y1: Math.max(ya, yb), status: k.status });
    }
  }
  return [...saida, ...evitarColisoes(tags)];
}
