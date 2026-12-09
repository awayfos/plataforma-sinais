// Geometria dos desenhos na tela: uma única "cena" (formas, rótulos, alças) serve para desenhar e para o
// hit-test, então o que se vê é exatamente o que se clica. Funções puras; `Conv` traz o gráfico real.
import type { Ancora, Desenho } from "@/lib/api/tipos";
import { ancoras, estiloEfetivo } from "./desenhos";
import { criarFormatadorPreco } from "./formatoPreco";
import { NIVEIS_FIB, contarBarras, formatarDuracao, formatarPct, precoFib, razaoRR, variacaoPct } from "./medidas";

export interface Ponto {
  x: number;
  y: number;
}

/** Conversão do gráfico: instante/preço → pixel (null fora da escala) e tamanho da área de preço. */
export interface Conv {
  x: (t: number) => number | null;
  y: (preco: number) => number | null;
  largura: number;
  altura: number;
}

export type Forma =
  | { k: "seg"; a: Ponto; b: Ponto; tracejado?: boolean; cor?: string; fino?: boolean }
  | { k: "ret"; x1: number; y1: number; x2: number; y2: number; fundo?: number; cor?: string; borda?: boolean; dentro?: boolean }
  | { k: "poli"; pts: Ponto[]; fundo: number };

export interface Rotulo {
  x: number;
  y: number;
  texto: string;
  alinhar: "esq" | "dir" | "centro";
  cor?: string;
}

export interface Cena {
  formas: Forma[];
  rotulos: Rotulo[];
  alcas: Ponto[];
}

export interface OpcoesCena {
  casas?: number;
  /** Duração de uma barra (ms), para contar barras. */
  duracao?: number;
  /** Mostra a medida (Δ%, barras) da tendência — durante o desenho/arraste. */
  medida?: boolean;
}

/** Distância de seleção para o interior de uma forma preenchida: perde para qualquer linha mais perto. */
export const DIST_INTERIOR = 5;
export const RAIO_SELECAO = 6;
export const RAIO_ALCA = 8;
const VERDE = "#26b58c";
const VERMELHO = "#f0616d";

/**
 * Estende a reta A→B até a borda da caixa (0..largura, 0..altura) nos lados pedidos. Sem extensão (ou com a
 * reta fora da caixa) devolve o próprio segmento.
 */
export function estenderReta(a: Ponto, b: Ponto, esq: boolean, dir: boolean, largura: number, altura: number): [Ponto, Ponto] {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  if ((!esq && !dir) || (dx === 0 && dy === 0)) return [a, b];
  let smin = -Infinity;
  let smax = Infinity;
  const limita = (p: number, d: number, max: number) => {
    if (d === 0) return;
    const s1 = (0 - p) / d;
    const s2 = (max - p) / d;
    smin = Math.max(smin, Math.min(s1, s2));
    smax = Math.min(smax, Math.max(s1, s2));
  };
  limita(a.x, dx, largura);
  limita(a.y, dy, altura);
  if (smax < smin) return [a, b];
  const s0 = esq ? Math.min(smin, 0) : 0;
  const s1 = dir ? Math.max(smax, 1) : 1;
  const em = (s: number): Ponto => (s === 0 ? a : s === 1 ? b : { x: a.x + dx * s, y: a.y + dy * s });
  return [em(s0), em(s1)];
}

function ponto(c: Conv, a: Ancora): Ponto | null {
  const x = c.x(a.t);
  const y = c.y(a.preco);
  return x === null || y === null ? null : { x, y };
}

/** Preço da reta A→B no instante `t` (extrapola). */
function precoNaReta(a: Ancora, b: Ancora, t: number): number {
  return b.t === a.t ? a.preco : a.preco + ((b.preco - a.preco) * (t - a.t)) / (b.t - a.t);
}

const sinal = (v: number, f: (x: number) => string) => `${v >= 0 ? "+" : "-"}${f(Math.abs(v))}`;

function textoMedida(a: Ancora, b: Ancora, o: OpcoesCena, fp: (p: number) => string): string {
  const pct = variacaoPct(a.preco, b.preco);
  const partes = [`${sinal(b.preco - a.preco, fp)}${pct === null ? "" : ` (${formatarPct(pct)})`}`];
  if (o.duracao) {
    const n = contarBarras(a.t, b.t, o.duracao);
    partes.push(`${Math.abs(n)} ${Math.abs(n) === 1 ? "barra" : "barras"}`);
    partes.push(formatarDuracao(b.t - a.t));
  }
  return partes.join(" · ");
}

/** Cena do desenho na tela; null quando não dá para posicioná-lo (fora da escala). */
export function cena(d: Desenho, c: Conv, o: OpcoesCena = {}): Cena | null {
  const fp = criarFormatadorPreco(o.casas ?? 2);
  const W = c.largura;
  const H = c.altura;
  const e = estiloEfetivo(d);
  const formas: Forma[] = [];
  const rotulos: Rotulo[] = [];
  const alcas: Ponto[] = [];
  const pts = ancoras(d).map((a) => ponto(c, a));
  const reta = (a: Ponto, b: Ponto, extra: Partial<Extract<Forma, { k: "seg" }>> = {}) => {
    const [i, f] = estenderReta(a, b, e.estenderEsq, e.estenderDir, W, H);
    formas.push({ k: "seg", a: i, b: f, ...extra });
  };
  switch (d.tipo) {
    case "linha": {
      const y = c.y(d.preco);
      if (y === null) return null;
      formas.push({ k: "seg", a: { x: 0, y }, b: { x: W, y } });
      break;
    }
    case "vertical": {
      const x = c.x(d.t);
      if (x === null) return null;
      formas.push({ k: "seg", a: { x, y: 0 }, b: { x, y: H } });
      break;
    }
    case "zona": {
      const y1 = c.y(d.de);
      const y2 = c.y(d.ate);
      if (y1 === null || y2 === null) return null;
      formas.push({ k: "ret", x1: 0, y1, x2: W, y2, fundo: 0.1, borda: true, dentro: true });
      break;
    }
    case "raioH": {
      const a = pts[0];
      if (!a) return null;
      reta(a, { x: a.x + 1, y: a.y });
      alcas.push(a);
      break;
    }
    case "tendencia":
    case "raio":
    case "reta": {
      const [a, b] = pts;
      if (!a || !b) return null;
      reta(a, b);
      alcas.push(a, b);
      if (d.tipo === "tendencia" && o.medida) {
        rotulos.push({ x: b.x, y: b.y + (b.y >= a.y ? 14 : -8), texto: textoMedida(d.a, d.b, o, fp), alinhar: "centro" });
      }
      break;
    }
    case "canal": {
      const [a, b, p3] = pts;
      if (!a || !b || !p3) return null;
      const off = d.c.preco - precoNaReta(d.a, d.b, d.c.t);
      const a2 = ponto(c, { t: d.a.t, preco: d.a.preco + off });
      const b2 = ponto(c, { t: d.b.t, preco: d.b.preco + off });
      if (!a2 || !b2) return null;
      reta(a, b);
      reta(a2, b2);
      reta({ x: (a.x + a2.x) / 2, y: (a.y + a2.y) / 2 }, { x: (b.x + b2.x) / 2, y: (b.y + b2.y) / 2 }, { tracejado: true, fino: true });
      formas.push({ k: "poli", pts: [a, b, b2, a2], fundo: 0.07 });
      alcas.push(a, b, p3);
      break;
    }
    case "retangulo": {
      const [a, b] = pts;
      if (!a || !b) return null;
      formas.push({ k: "ret", x1: a.x, y1: a.y, x2: b.x, y2: b.y, fundo: 0.12, borda: true, dentro: true });
      alcas.push(a, b);
      break;
    }
    case "fib": {
      const [a, b] = pts;
      if (!a || !b) return null;
      const xa = Math.min(a.x, b.x);
      const xb = e.estenderDir ? Math.max(W, Math.max(a.x, b.x)) : Math.max(a.x, b.x);
      const ys: number[] = [];
      for (const n of NIVEIS_FIB) {
        const preco = precoFib(d.a.preco, d.b.preco, n);
        const y = c.y(preco);
        if (y === null) continue;
        ys.push(y);
        formas.push({ k: "seg", a: { x: xa, y }, b: { x: xb, y }, fino: true });
        rotulos.push({ x: xa - 4, y: y - 3, texto: `${String(n).replace(".", ",")} (${fp(preco)})`, alinhar: "dir" });
      }
      for (let i = 1; i < ys.length; i++) {
        if (i % 2 === 1) formas.push({ k: "ret", x1: xa, y1: ys[i - 1]!, x2: xb, y2: ys[i]!, fundo: 0.06, borda: false, dentro: false });
      }
      formas.push({ k: "seg", a, b, tracejado: true, fino: true });
      alcas.push(a, b);
      break;
    }
    case "texto": {
      const a = pts[0];
      if (!a) return null;
      const w = d.texto.length * 7 + 12;
      formas.push({ k: "ret", x1: a.x, y1: a.y - 18, x2: a.x + w, y2: a.y, borda: false, dentro: true });
      rotulos.push({ x: a.x + 6, y: a.y - 5, texto: d.texto, alinhar: "esq", cor: e.cor });
      alcas.push(a);
      break;
    }
    case "regua": {
      const [a, b] = pts;
      if (!a || !b) return null;
      const subiu = d.b.preco >= d.a.preco;
      formas.push({ k: "ret", x1: a.x, y1: a.y, x2: b.x, y2: b.y, fundo: 0.14, cor: subiu ? VERDE : VERMELHO, borda: false, dentro: true });
      formas.push({ k: "seg", a, b, tracejado: true, fino: true, cor: subiu ? VERDE : VERMELHO });
      rotulos.push({ x: (a.x + b.x) / 2, y: Math.min(a.y, b.y) - 8, texto: textoMedida(d.a, d.b, o, fp), alinhar: "centro", cor: subiu ? VERDE : VERMELHO });
      alcas.push(a, b);
      break;
    }
    case "posicao": {
      const [a, b, s] = pts;
      if (!a || !b || !s) return null;
      const x1 = Math.min(a.x, b.x);
      const x2 = Math.max(a.x, b.x);
      formas.push({ k: "ret", x1, y1: a.y, x2, y2: b.y, fundo: 0.16, cor: VERDE, borda: true, dentro: true });
      formas.push({ k: "ret", x1, y1: a.y, x2, y2: s.y, fundo: 0.16, cor: VERMELHO, borda: true, dentro: true });
      formas.push({ k: "seg", a: { x: x1, y: a.y }, b: { x: x2, y: a.y }, fino: true });
      const rr = razaoRR(d.a.preco, d.stop, d.b.preco);
      const ganho = variacaoPct(d.a.preco, d.b.preco);
      const risco = variacaoPct(d.a.preco, d.stop);
      rotulos.push({
        x: (x1 + x2) / 2,
        y: b.y + (b.y <= a.y ? -6 : 14),
        texto: `Alvo ${fp(d.b.preco)}${ganho === null ? "" : ` (${formatarPct(ganho)})`}`,
        alinhar: "centro",
        cor: VERDE,
      });
      rotulos.push({
        x: (x1 + x2) / 2,
        y: s.y + (s.y >= a.y ? 14 : -6),
        texto: `Stop ${fp(d.stop)}${risco === null ? "" : ` (${formatarPct(risco)})`}`,
        alinhar: "centro",
        cor: VERMELHO,
      });
      rotulos.push({
        x: (x1 + x2) / 2,
        y: a.y - 4,
        texto: `${d.lado === "long" ? "Long" : "Short"} · R:R 1:${rr === null ? "—" : rr.toFixed(2).replace(".", ",")}`,
        alinhar: "centro",
      });
      alcas.push(a, b, s);
      break;
    }
  }
  return { formas, rotulos, alcas };
}

function distRet(p: Ponto, f: Extract<Forma, { k: "ret" }>): number {
  const x1 = Math.min(f.x1, f.x2);
  const x2 = Math.max(f.x1, f.x2);
  const y1 = Math.min(f.y1, f.y2);
  const y2 = Math.max(f.y1, f.y2);
  const dentro = p.x >= x1 && p.x <= x2 && p.y >= y1 && p.y <= y2;
  let melhor = Infinity;
  if (f.borda) {
    const dx = Math.max(x1 - p.x, 0, p.x - x2);
    const dy = Math.max(y1 - p.y, 0, p.y - y2);
    if (dentro) melhor = Math.min(p.x - x1, x2 - p.x, p.y - y1, y2 - p.y);
    else melhor = Math.hypot(dx, dy);
  }
  if (dentro && f.dentro) melhor = Math.min(melhor, DIST_INTERIOR);
  return melhor;
}

/** Distância de um ponto ao segmento. */
function distSeg(p: Ponto, a: Ponto, b: Ponto): number {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const l2 = dx * dx + dy * dy;
  const u = l2 === 0 ? 0 : Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / l2));
  return Math.hypot(p.x - (a.x + u * dx), p.y - (a.y + u * dy));
}

/** Distância do ponto à cena (0 em cima de uma linha; interior de forma preenchida = `DIST_INTERIOR`). */
export function distanciaACena(p: Ponto, s: Cena): number {
  let melhor = Infinity;
  for (const f of s.formas) {
    if (f.k === "seg") melhor = Math.min(melhor, distSeg(p, f.a, f.b));
    else if (f.k === "ret") melhor = Math.min(melhor, distRet(p, f));
  }
  return melhor;
}

/** Desenho visível mais perto do ponto; no empate, o de cima (último da lista). */
export function acharDesenho(
  lista: Desenho[],
  p: Ponto,
  c: Conv,
  o: OpcoesCena = {},
  raio = RAIO_SELECAO,
): Desenho | null {
  let melhor: { d: Desenho; dist: number } | null = null;
  for (const d of lista) {
    if (d.oculto) continue;
    const s = cena(d, c, o);
    if (!s) continue;
    const dist = distanciaACena(p, s);
    if (dist <= raio && (!melhor || dist <= melhor.dist)) melhor = { d, dist };
  }
  return melhor?.d ?? null;
}

/** Índice da alça sob o ponto (a mais perto dentro do raio) ou -1. */
export function acharAlca(p: Ponto, alcas: Ponto[], raio = RAIO_ALCA): number {
  let idx = -1;
  let melhor = Infinity;
  alcas.forEach((a, i) => {
    const dist = Math.hypot(a.x - p.x, a.y - p.y);
    if (dist <= raio && dist < melhor) {
      melhor = dist;
      idx = i;
    }
  });
  return idx;
}

/** Caixa da cena (alças, ou formas se não houver): posiciona a mini-barra flutuante. */
export function caixaDaCena(s: Cena): { x1: number; y1: number; x2: number; y2: number } {
  const xs: number[] = [];
  const ys: number[] = [];
  const add = (p: Ponto) => {
    xs.push(p.x);
    ys.push(p.y);
  };
  if (s.alcas.length > 0) s.alcas.forEach(add);
  else {
    for (const f of s.formas) {
      if (f.k === "seg") {
        add(f.a);
        add(f.b);
      } else if (f.k === "ret") {
        add({ x: f.x1, y: f.y1 });
        add({ x: f.x2, y: f.y2 });
      } else f.pts.forEach(add);
    }
  }
  return { x1: Math.min(...xs), y1: Math.min(...ys), x2: Math.max(...xs), y2: Math.max(...ys) };
}
