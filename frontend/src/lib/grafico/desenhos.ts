// Desenhos v2: linha horizontal, zona, linha de tendência, raio e raio horizontal, ancorados em tempo
// (ms UTC, abertura da barra) e preço. Salvos por ativo no layout; desfazer/refazer na sessão.
import type { Ancora, Desenho } from "@/lib/api/tipos";
import { formatarPreco } from "@/lib/formato";

export type TipoDesenho = Desenho["tipo"];
/** Ferramentas da barra: cursor + um por tipo de desenho. */
export type Ferramenta = "cursor" | TipoDesenho;

/** Cliques para concluir cada desenho. */
export const PONTOS: Record<TipoDesenho, 1 | 2> = { linha: 1, raioH: 1, zona: 2, tendencia: 2, raio: 2 };
export const MAX_DESENHOS_POR_ATIVO = 200;
export const MAX_PASSOS_DESFAZER = 100;
/** O servidor recusa layouts acima de 64 KB; paramos antes, com folga. */
export const LIMITE_LAYOUT_BYTES = 60 * 1024;

/** Tamanho (bytes UTF-8) do layout serializado, como o servidor o mede. */
export function tamanhoLayout(layout: unknown): number {
  return new TextEncoder().encode(JSON.stringify(layout)).length;
}

/** Preço com as casas do ativo (evita 17 dígitos vindos de `coordinateToPrice`/arraste). */
export function arredondarPreco(v: number, casas: number): number {
  const c = Math.max(0, Math.min(Math.trunc(casas), 12));
  if (!Number.isFinite(v)) return v;
  // Deslocamento decimal por texto evita o erro binário (1.005 → 1.01, não 1.00).
  const r = Number(`${Math.round(Number(`${v}e${c}`))}e-${c}`);
  return Number.isFinite(r) ? r : Number(v.toFixed(c));
}

/** Desenho com todos os preços arredondados às casas do ativo (o tempo já é o da abertura da barra). */
export function arredondarDesenho(d: Desenho, casas: number): Desenho {
  const p = (v: number) => arredondarPreco(v, casas);
  const a = (x: Ancora): Ancora => ({ t: x.t, preco: p(x.preco) });
  switch (d.tipo) {
    case "linha":
      return { ...d, preco: p(d.preco) };
    case "zona":
      return { ...d, de: p(d.de), ate: p(d.ate) };
    case "raioH":
      return { ...d, a: a(d.a) };
    case "tendencia":
    case "raio":
      return { ...d, a: a(d.a), b: a(d.b) };
  }
}

const NOMES: Record<TipoDesenho, string> = {
  linha: "Linha horizontal",
  zona: "Zona de preço",
  tendencia: "Linha de tendência",
  raio: "Raio",
  raioH: "Raio horizontal",
};

export function nomeFerramenta(f: Ferramenta): string {
  return f === "cursor" ? "Cursor" : NOMES[f];
}

/** Texto da lista de desenhos ("Linha 60.620,54", "Tendência 60.100,00 → 61.000,00"). */
export function descreverDesenho(d: Desenho): string {
  switch (d.tipo) {
    case "linha":
      return `Linha ${formatarPreco(d.preco)}`;
    case "zona":
      return `Zona ${formatarPreco(d.de)} – ${formatarPreco(d.ate)}`;
    case "tendencia":
      return `Tendência ${formatarPreco(d.a.preco)} → ${formatarPreco(d.b.preco)}`;
    case "raio":
      return `Raio ${formatarPreco(d.a.preco)} → ${formatarPreco(d.b.preco)}`;
    case "raioH":
      return `Raio horizontal ${formatarPreco(d.a.preco)}`;
  }
}

/** Monta o desenho a partir dos cliques (1 ou 2 âncoras, conforme `PONTOS`). */
export function criarDesenho(tipo: TipoDesenho, id: string, pontos: Ancora[]): Desenho | null {
  const [a, b] = pontos;
  if (!a || (PONTOS[tipo] === 2 && !b)) return null;
  switch (tipo) {
    case "linha":
      return { id, tipo, preco: a.preco };
    case "raioH":
      return { id, tipo, a };
    case "zona":
      return { id, tipo, de: Math.min(a.preco, b!.preco), ate: Math.max(a.preco, b!.preco) };
    case "tendencia":
    case "raio":
      // Âncoras em ordem de tempo; mesmo instante vira linha vertical (válida, mas sem direção de raio).
      return b!.t < a.t ? { id, tipo, a: b!, b: a } : { id, tipo, a, b: b! };
  }
}

const num = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const ancora = (v: unknown): v is Ancora =>
  !!v && typeof v === "object" && num((v as Ancora).t) && num((v as Ancora).preco);

/** Lê os desenhos salvos (layout livre no servidor): descarta o que não tiver o formato certo. */
export function validarDesenhos(entrada: unknown): Desenho[] {
  if (!Array.isArray(entrada)) return [];
  const saida: Desenho[] = [];
  const ids = new Set<string>();
  for (const x of entrada) {
    if (!x || typeof x !== "object") continue;
    const d = x as Record<string, unknown>;
    if (typeof d.id !== "string" || !d.id || ids.has(d.id)) continue;
    let ok = false;
    if (d.tipo === "linha") ok = num(d.preco);
    else if (d.tipo === "zona") ok = num(d.de) && num(d.ate) && (d.de as number) <= (d.ate as number);
    else if (d.tipo === "tendencia" || d.tipo === "raio") ok = ancora(d.a) && ancora(d.b);
    else if (d.tipo === "raioH") ok = ancora(d.a);
    if (!ok) continue;
    ids.add(d.id);
    saida.push(x as Desenho);
    if (saida.length >= MAX_DESENHOS_POR_ATIVO) break;
  }
  return saida;
}

/** Desloca o desenho inteiro (arrastar): `dt` em ms e `dp` em preço. */
export function moverDesenho(d: Desenho, dt: number, dp: number): Desenho {
  if (dt === 0 && dp === 0) return d;
  const m = (a: Ancora): Ancora => ({ t: a.t + dt, preco: a.preco + dp });
  switch (d.tipo) {
    case "linha":
      return { ...d, preco: d.preco + dp };
    case "zona":
      return { ...d, de: d.de + dp, ate: d.ate + dp };
    case "raioH":
      return { ...d, a: m(d.a) };
    case "tendencia":
    case "raio":
      return { ...d, a: m(d.a), b: m(d.b) };
  }
}

/** Desfazer/refazer sobre a lista de desenhos de um ativo. */
export class HistoricoDesenhos {
  private passado: Desenho[][] = [];
  private futuro: Desenho[][] = [];

  constructor(private atual: Desenho[] = []) {}

  get lista(): Desenho[] {
    return this.atual;
  }

  get podeDesfazer(): boolean {
    return this.passado.length > 0;
  }

  get podeRefazer(): boolean {
    return this.futuro.length > 0;
  }

  /** Nova versão (criar, apagar, mover, limpar). */
  aplicar(lista: Desenho[]): Desenho[] {
    this.passado.push(this.atual);
    if (this.passado.length > MAX_PASSOS_DESFAZER) this.passado.shift();
    this.futuro = [];
    this.atual = lista.slice(0, MAX_DESENHOS_POR_ATIVO);
    return this.atual;
  }

  desfazer(): Desenho[] | null {
    const anterior = this.passado.pop();
    if (!anterior) return null;
    this.futuro.push(this.atual);
    this.atual = anterior;
    return this.atual;
  }

  refazer(): Desenho[] | null {
    const proximo = this.futuro.pop();
    if (!proximo) return null;
    this.passado.push(this.atual);
    this.atual = proximo;
    return this.atual;
  }

  /** Lista trocada por fora (outro ativo, recarga do servidor): começa um histórico novo. */
  reiniciar(lista: Desenho[]): void {
    this.passado = [];
    this.futuro = [];
    this.atual = lista;
  }
}

export interface Ponto {
  x: number;
  y: number;
}

/**
 * Segmento na tela para desenhar: tendência liga A a B; raio sai de A, passa por B e vai até a borda
 * (`largura`); raio horizontal vai de A até a borda direita. null quando não aparece.
 */
export function segmentoNaTela(
  tipo: "tendencia" | "raio" | "raioH",
  a: Ponto,
  b: Ponto | null,
  largura: number,
): [Ponto, Ponto] | null {
  if (tipo === "raioH") return a.x > largura ? null : [a, { x: largura, y: a.y }];
  if (!b) return null;
  if (tipo === "tendencia") return [a, b];
  const dx = b.x - a.x;
  if (dx === 0) return [a, b];
  const alvoX = dx > 0 ? largura : 0;
  const k = (alvoX - a.x) / dx;
  if (k < 1) return [a, b];
  return [a, { x: alvoX, y: a.y + (b.y - a.y) * k }];
}

/** Distância de um ponto ao segmento (seleção do desenho com o mouse). */
export function distanciaAoSegmento(p: Ponto, s: [Ponto, Ponto]): number {
  const [a, b] = s;
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const l2 = dx * dx + dy * dy;
  const u = l2 === 0 ? 0 : Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / l2));
  return Math.hypot(p.x - (a.x + u * dx), p.y - (a.y + u * dy));
}
