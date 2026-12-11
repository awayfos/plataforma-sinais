// Desenhos (fase B): ferramentas estilo TradingView ancoradas em tempo (ms UTC, abertura da barra) e preço.
// Salvos por ativo no layout; desfazer/refazer na sessão. Funções puras: geometria em geometria.ts.
import type { Ancora, Desenho, EstiloDesenho, EstiloLinha } from "@/lib/api/tipos";
import { formatarPreco } from "@/lib/formato";

export type TipoDesenho = Desenho["tipo"];
/** Ferramentas da barra: cursor, um por tipo de desenho e as duas posições (long/short). */
export type Ferramenta = "cursor" | TipoDesenho | "long" | "short";
export type FerramentaDesenho = Exclude<Ferramenta, "cursor">;

/** Cliques para concluir cada ferramenta. */
export const PONTOS: Record<FerramentaDesenho, 1 | 2 | 3> = {
  linha: 1,
  raioH: 1,
  vertical: 1,
  texto: 1,
  zona: 2,
  tendencia: 2,
  raio: 2,
  reta: 2,
  retangulo: 2,
  fib: 2,
  regua: 2,
  posicao: 2,
  long: 2,
  short: 2,
  canal: 3,
};
export const MAX_DESENHOS_POR_ATIVO = 200;
export const MAX_PASSOS_DESFAZER = 100;
/** O servidor recusa layouts acima de 64 KB; paramos antes, com folga (o servidor mede o JSON compacto, como aqui). */
export const LIMITE_LAYOUT_BYTES = 56 * 1024;
export const COR_PADRAO = "#d6ad5c";
export const MAX_TEXTO = 200;
export const TEXTO_PADRAO = "Texto";

/**
 * Texto de anotação saneado: quebras e tabulações viram espaço (a anotação é uma linha só), o limite conta
 * pontos de código (nunca corta um emoji ao meio, o que deixaria um surrogate solto no JSON do layout).
 */
export function limitarTexto(bruto: string): string {
  return Array.from(bruto.replace(/[\r\n\t\u2028\u2029]+/g, " "))
    .slice(0, MAX_TEXTO)
    .join("");
}

/** Texto a gravar ao salvar o diálogo: vazio (ou só espaços) mantém o texto anterior, nunca grava uma anotação em branco. */
export function textoFinal(novo: string, anterior: string): string {
  const t = limitarTexto(novo).trim();
  return t !== "" ? t : anterior.trim() !== "" ? anterior : TEXTO_PADRAO;
}

/** Instante de abertura da barra de índice lógico `i`, também à esquerda do histórico (i < 0) e à direita da última barra. */
export function tempoDoIndice(tempos: readonly number[], i: number, duracao: number): number {
  const n = tempos.length;
  if (i < 0) return tempos[0]! + i * duracao;
  if (i < n) return tempos[i]!;
  return tempos[n - 1]! + (i - n + 1) * duracao;
}

/** A lista do histórico equivale à do layout? Compara a forma normalizada (o layout descarta `oculto: false` etc.). */
export function mesmaLista(a: Desenho[], b: Desenho[]): boolean {
  return JSON.stringify(validarDesenhos(a)) === JSON.stringify(validarDesenhos(b));
}

/** Tamanho (bytes UTF-8) do layout serializado, como o servidor o mede. */
export function tamanhoLayout(layout: unknown): number {
  return new TextEncoder().encode(JSON.stringify(layout)).length;
}

/**
 * Uma mudança de layout estoura o limite? Só conta se passa do limite E cresce em relação ao layout atual:
 * encolher ou manter sempre vale, para um item grande nunca travar o resto (tempo, favoritos, indicadores).
 */
export function excedeLimite(atual: unknown, novo: unknown): boolean {
  const n = tamanhoLayout(novo);
  return n > LIMITE_LAYOUT_BYTES && n > tamanhoLayout(atual);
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
    case "vertical":
      return d;
    case "raioH":
    case "texto":
      return { ...d, a: a(d.a) };
    case "canal":
      return { ...d, a: a(d.a), b: a(d.b), c: a(d.c) };
    case "posicao":
      return { ...d, a: a(d.a), b: a(d.b), stop: p(d.stop) };
    case "tendencia":
    case "raio":
    case "reta":
    case "retangulo":
    case "fib":
    case "regua":
      return { ...d, a: a(d.a), b: a(d.b) };
  }
}

const NOMES: Record<FerramentaDesenho, string> = {
  linha: "Linha horizontal",
  zona: "Zona de preço",
  tendencia: "Linha de tendência",
  raio: "Raio",
  raioH: "Raio horizontal",
  reta: "Linha estendida",
  vertical: "Linha vertical",
  canal: "Canal paralelo",
  retangulo: "Retângulo",
  fib: "Retração de Fibonacci",
  texto: "Texto",
  regua: "Régua (preço e tempo)",
  posicao: "Posição",
  long: "Posição long",
  short: "Posição short",
};

export function nomeFerramenta(f: Ferramenta): string {
  return f === "cursor" ? "Cursor" : NOMES[f];
}

/** Texto da lista de desenhos ("Linha 60.620,54", "Tendência 60.100,00 → 61.000,00"). */
export function descreverDesenho(d: Desenho): string {
  const f = formatarPreco;
  switch (d.tipo) {
    case "linha":
      return `Linha ${f(d.preco)}`;
    case "zona":
      return `Zona ${f(d.de)} – ${f(d.ate)}`;
    case "tendencia":
      return `Tendência ${f(d.a.preco)} → ${f(d.b.preco)}`;
    case "raio":
      return `Raio ${f(d.a.preco)} → ${f(d.b.preco)}`;
    case "raioH":
      return `Raio horizontal ${f(d.a.preco)}`;
    case "reta":
      return `Linha estendida ${f(d.a.preco)} → ${f(d.b.preco)}`;
    case "vertical":
      return `Linha vertical ${new Date(d.t).toISOString().slice(0, 16).replace("T", " ")} UTC`;
    case "canal":
      return `Canal ${f(d.a.preco)} → ${f(d.b.preco)}`;
    case "retangulo":
      return `Retângulo ${f(d.a.preco)} – ${f(d.b.preco)}`;
    case "fib":
      return `Fibonacci ${f(d.a.preco)} → ${f(d.b.preco)}`;
    case "texto":
      return `Texto: ${d.texto}`;
    case "regua":
      return `Régua ${f(d.a.preco)} → ${f(d.b.preco)}`;
    case "posicao":
      return `${d.lado === "long" ? "Long" : "Short"} ${f(d.a.preco)} → ${f(d.b.preco)}`;
  }
}

/** Monta o desenho a partir dos cliques (1 a 3 âncoras, conforme `PONTOS`). */
export function criarDesenho(ferramenta: FerramentaDesenho, id: string, pontos: Ancora[]): Desenho | null {
  const [a, b, c] = pontos;
  if (!a || (PONTOS[ferramenta] >= 2 && !b) || (PONTOS[ferramenta] === 3 && !c)) return null;
  switch (ferramenta) {
    case "linha":
      return { id, tipo: "linha", preco: a.preco };
    case "raioH":
      return { id, tipo: "raioH", a };
    case "vertical":
      return { id, tipo: "vertical", t: a.t };
    case "texto":
      return { id, tipo: "texto", a, texto: "Texto" };
    case "zona":
      return { id, tipo: "zona", de: Math.min(a.preco, b!.preco), ate: Math.max(a.preco, b!.preco) };
    case "tendencia":
    case "raio":
    case "reta":
      // Âncoras em ordem de tempo; mesmo instante vira linha vertical (válida, mas sem direção de raio).
      return b!.t < a.t ? { id, tipo: ferramenta, a: b!, b: a } : { id, tipo: ferramenta, a, b: b! };
    case "retangulo":
    case "fib":
    case "regua":
      return { id, tipo: ferramenta, a, b: b! };
    case "canal":
      return b!.t < a.t ? { id, tipo: "canal", a: b!, b: a, c: c! } : { id, tipo: "canal", a, b: b!, c: c! };
    case "posicao":
    case "long":
    case "short": {
      const lado = ferramenta === "posicao" ? (b!.preco >= a.preco ? "long" : "short") : ferramenta;
      const dist = Math.abs(b!.preco - a.preco);
      const alvo = lado === "long" ? a.preco + dist : a.preco - dist;
      const contra = lado === "long" ? b!.preco < a.preco : b!.preco > a.preco;
      // Segundo clique do lado errado: vira o stop e o alvo é espelhado (os rótulos nunca ficam invertidos).
      // Do lado certo: o stop fica do outro lado, à metade da distância (relação 1:2).
      const stop = contra ? b!.preco : lado === "long" ? a.preco - dist / 2 : a.preco + dist / 2;
      return { id, tipo: "posicao", lado, a, b: { t: b!.t, preco: contra ? alvo : b!.preco }, stop };
    }
  }
}

/** Âncoras (pontos arrastáveis) do desenho, na ordem usada por `comAncora`. */
export function ancoras(d: Desenho): Ancora[] {
  switch (d.tipo) {
    case "linha":
    case "zona":
    case "vertical":
      return [];
    case "raioH":
    case "texto":
      return [d.a];
    case "canal":
      return [d.a, d.b, d.c];
    case "posicao":
      return [d.a, d.b, { t: d.b.t, preco: d.stop }];
    default:
      return [d.a, d.b];
  }
}

/** Troca a âncora `i` por `nova` (arrastar uma alça). */
export function comAncora(d: Desenho, i: number, nova: Ancora): Desenho {
  switch (d.tipo) {
    case "linha":
    case "zona":
    case "vertical":
      return d;
    case "raioH":
    case "texto":
      return i === 0 ? { ...d, a: nova } : d;
    case "canal":
      return i === 0 ? { ...d, a: nova } : i === 1 ? { ...d, b: nova } : i === 2 ? { ...d, c: nova } : d;
    case "posicao":
      return i === 0
        ? { ...d, a: nova }
        : i === 1
          ? { ...d, b: nova }
          : i === 2
            ? { ...d, stop: nova.preco, b: { t: nova.t, preco: d.b.preco } }
            : d;
    default:
      return i === 0 ? { ...d, a: nova } : i === 1 ? { ...d, b: nova } : d;
  }
}

// ---- Estilo, bloqueio e visibilidade ----

export interface EstiloEfetivo {
  cor: string;
  espessura: number;
  linha: EstiloLinha;
  estenderEsq: boolean;
  estenderDir: boolean;
}

/** Estilo com os padrões da ferramenta (raio estende à direita; reta, aos dois lados). */
export function estiloEfetivo(d: Desenho): EstiloEfetivo {
  const e = d.estilo ?? {};
  const dir = d.tipo === "raio" || d.tipo === "raioH" || d.tipo === "reta";
  const esq = d.tipo === "reta";
  return {
    cor: e.cor ?? COR_PADRAO,
    espessura: e.espessura ?? 1.5,
    linha: e.linha ?? (d.tipo === "linha" ? "tracejada" : "solida"),
    estenderEsq: e.estenderEsq ?? esq,
    estenderDir: e.estenderDir ?? dir,
  };
}

/** Mescla campos de estilo (undefined remove o campo). */
export function aplicarEstilo(d: Desenho, parcial: Partial<EstiloDesenho>): Desenho {
  const estilo: EstiloDesenho = { ...d.estilo, ...parcial };
  for (const k of Object.keys(estilo) as (keyof EstiloDesenho)[]) if (estilo[k] === undefined) delete estilo[k];
  return { ...d, estilo };
}

/** Cópia com novo id, deslocada (`dt` ms, `dp` preço) e destravada. */
export function clonarDesenho(d: Desenho, id: string, dt: number, dp: number): Desenho {
  return { ...moverDesenho(d, dt, dp), id, bloqueado: false };
}

function emTodos(lista: Desenho[], campo: "oculto" | "bloqueado", v: boolean): Desenho[] {
  return lista.map((d) => ((d[campo] ?? false) === v ? d : { ...d, [campo]: v }));
}
export const ocultarTodos = (lista: Desenho[], v: boolean) => emTodos(lista, "oculto", v);
export const bloquearTodos = (lista: Desenho[], v: boolean) => emTodos(lista, "bloqueado", v);

// ---- Leitura do layout ----

const num = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const ancora = (v: unknown): v is Ancora =>
  !!v && typeof v === "object" && num((v as Ancora).t) && num((v as Ancora).preco);
const COR_HEX = /^#[0-9a-f]{6}$/i;
const LINHAS: readonly EstiloLinha[] = ["solida", "tracejada", "pontilhada"];

function lerEstilo(v: unknown): EstiloDesenho | undefined {
  if (!v || typeof v !== "object") return undefined;
  const e = v as Record<string, unknown>;
  const s: EstiloDesenho = {};
  if (typeof e.cor === "string" && COR_HEX.test(e.cor)) s.cor = e.cor.toLowerCase();
  if (num(e.espessura) && e.espessura >= 0.5 && e.espessura <= 6) s.espessura = e.espessura;
  if (typeof e.linha === "string" && (LINHAS as readonly string[]).includes(e.linha)) s.linha = e.linha as EstiloLinha;
  if (typeof e.estenderEsq === "boolean") s.estenderEsq = e.estenderEsq;
  if (typeof e.estenderDir === "boolean") s.estenderDir = e.estenderDir;
  return Object.keys(s).length > 0 ? s : undefined;
}

/** Lê os desenhos salvos (layout livre no servidor): descarta o que não tiver o formato certo. */
export function validarDesenhos(entrada: unknown): Desenho[] {
  if (!Array.isArray(entrada)) return [];
  const saida: Desenho[] = [];
  const ids = new Set<string>();
  for (const x of entrada) {
    if (!x || typeof x !== "object") continue;
    const d = x as Record<string, unknown>;
    if (typeof d.id !== "string" || !d.id || ids.has(d.id)) continue;
    const id = d.id;
    let nucleo: Record<string, unknown> | null = null;
    switch (d.tipo) {
      case "linha":
        if (num(d.preco)) nucleo = { tipo: d.tipo, preco: d.preco };
        break;
      case "zona":
        if (num(d.de) && num(d.ate) && d.de <= d.ate) nucleo = { tipo: d.tipo, de: d.de, ate: d.ate };
        break;
      case "vertical":
        if (num(d.t)) nucleo = { tipo: d.tipo, t: d.t };
        break;
      case "raioH":
        if (ancora(d.a)) nucleo = { tipo: d.tipo, a: d.a };
        break;
      case "texto":
        if (ancora(d.a) && typeof d.texto === "string") nucleo = { tipo: d.tipo, a: d.a, texto: textoFinal(d.texto, "") };
        break;
      case "tendencia":
      case "raio":
      case "reta":
      case "retangulo":
      case "fib":
      case "regua":
        if (ancora(d.a) && ancora(d.b)) nucleo = { tipo: d.tipo, a: d.a, b: d.b };
        break;
      case "canal":
        if (ancora(d.a) && ancora(d.b) && ancora(d.c)) nucleo = { tipo: d.tipo, a: d.a, b: d.b, c: d.c };
        break;
      case "posicao":
        if ((d.lado === "long" || d.lado === "short") && ancora(d.a) && ancora(d.b) && num(d.stop))
          nucleo = { tipo: d.tipo, lado: d.lado, a: d.a, b: d.b, stop: d.stop };
        break;
    }
    if (!nucleo) continue;
    const base: Record<string, unknown> = { id, ...nucleo };
    const estilo = lerEstilo(d.estilo);
    if (estilo) base.estilo = estilo;
    if (d.oculto === true) base.oculto = true;
    if (d.bloqueado === true) base.bloqueado = true;
    ids.add(id);
    saida.push(base as unknown as Desenho);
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
    case "vertical":
      return { ...d, t: d.t + dt };
    case "raioH":
    case "texto":
      return { ...d, a: m(d.a) };
    case "canal":
      return { ...d, a: m(d.a), b: m(d.b), c: m(d.c) };
    case "posicao":
      return { ...d, a: m(d.a), b: m(d.b), stop: d.stop + dp };
    case "tendencia":
    case "raio":
    case "reta":
    case "retangulo":
    case "fib":
    case "regua":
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
