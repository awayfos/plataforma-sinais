import type {
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  ISeriesApi,
  ISeriesPrimitive,
  ISeriesPrimitiveAxisView,
  SeriesAttachedParameter,
  SeriesType,
  Time,
} from "lightweight-charts";
import type { Ancora, Desenho } from "@/lib/api/tipos";
import { estiloEfetivo } from "@/lib/grafico/desenhos";
import { cena, type Cena, type Conv, type Forma, type OpcoesCena } from "@/lib/grafico/geometria";

type AlvoDesenho = Parameters<IPrimitivePaneRenderer["draw"]>[0];

export interface EstadoDesenhos {
  desenhos: Desenho[];
  /** Desenho em criação (segue o mouse). */
  rascunho: Desenho | null;
  selecionado: string | null;
  /** Desenho sob o mouse (realce). */
  hover: string | null;
  /** Âncoras com rótulo nos eixos (criando ou arrastando). */
  editando: Ancora[];
  /** Mostra Δ%/barras da tendência (criando ou arrastando). */
  medidaEm: string | null;
}

export const ESTADO_VAZIO: EstadoDesenhos = { desenhos: [], rascunho: null, selecionado: null, hover: null, editando: [], medidaEm: null };

function rgba(hex: string, a: number): string {
  const n = Number.parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${a})`;
}

const TRACOS = { solida: [] as number[], tracejada: [6, 4], pontilhada: [1.5, 3.5] };

/**
 * Todos os desenhos do usuário (linhas, canais, retângulos, Fibonacci, texto, régua, posição…), desenhados
 * a partir da mesma cena que o hit-test usa (`lib/grafico/geometria.ts`). `xDoTempo` converte o instante
 * (ms UTC) em coordenada x — inclusive fora das barras carregadas —, e os preços seguem a escala da série,
 * então o desenho acompanha zoom, rolagem e troca de tempo gráfico.
 */
export class PrimitivaDesenhos implements ISeriesPrimitive<Time> {
  private estado: EstadoDesenhos = ESTADO_VAZIO;
  private serie: ISeriesApi<SeriesType> | null = null;
  private pedirAtualizacao: (() => void) | null = null;
  private visoesPreco: readonly ISeriesPrimitiveAxisView[] = [];
  private visoesTempo: readonly ISeriesPrimitiveAxisView[] = [];
  private opcoes: OpcoesCena = { casas: 2 };
  private readonly visoes: readonly IPrimitivePaneView[];

  constructor(
    private readonly xDoTempo: (t: number) => number | null,
    private readonly fmtPreco: (p: number) => string,
    private readonly fmtTempo: (ms: number) => string,
  ) {
    const renderer: IPrimitivePaneRenderer = { draw: (alvo: AlvoDesenho) => this.desenhar(alvo) };
    this.visoes = [{ zOrder: () => "top", renderer: () => renderer }];
  }

  attached(p: SeriesAttachedParameter<Time>): void {
    this.serie = p.series;
    this.pedirAtualizacao = p.requestUpdate;
  }

  detached(): void {
    this.serie = null;
    this.pedirAtualizacao = null;
  }

  /** Atualiza o que desenhar (e as opções de rótulo: casas decimais e duração da barra). */
  definir(estado: EstadoDesenhos, opcoes: OpcoesCena = this.opcoes): void {
    this.estado = estado;
    this.opcoes = opcoes;
    this.visoesPreco = this.montarEixos("preco");
    this.visoesTempo = this.montarEixos("tempo");
    this.pedirAtualizacao?.();
  }

  updateAllViews(): void {}

  paneViews(): readonly IPrimitivePaneView[] {
    return this.visoes;
  }

  priceAxisViews(): readonly ISeriesPrimitiveAxisView[] {
    return this.visoesPreco;
  }

  timeAxisViews(): readonly ISeriesPrimitiveAxisView[] {
    return this.visoesTempo;
  }

  private montarEixos(eixo: "preco" | "tempo"): ISeriesPrimitiveAxisView[] {
    const itens: { a: Ancora; cor: string }[] = [];
    for (const d of this.estado.desenhos) {
      if (d.oculto) continue;
      if (eixo === "preco" && d.tipo === "linha") itens.push({ a: { t: 0, preco: d.preco }, cor: estiloEfetivo(d).cor });
      if (eixo === "preco" && d.tipo === "raioH") itens.push({ a: d.a, cor: estiloEfetivo(d).cor });
    }
    const cor = this.estado.rascunho ? estiloEfetivo(this.estado.rascunho).cor : "#d6ad5c";
    for (const a of this.estado.editando) itens.push({ a, cor });
    return itens.map(({ a, cor: c }) => ({
      coordinate: () => (eixo === "preco" ? (this.serie?.priceToCoordinate(a.preco) ?? -1000) : (this.xDoTempo(a.t) ?? -1000)),
      text: () => (eixo === "preco" ? this.fmtPreco(a.preco) : this.fmtTempo(a.t)),
      textColor: () => "#0a0d12",
      backColor: () => c,
      visible: () => eixo === "preco" || a.t !== 0,
    }));
  }

  /** Conversão atual do gráfico (para o hit-test fora do desenho). */
  conv(largura: number, altura: number): Conv {
    return {
      x: (t) => this.xDoTempo(t),
      y: (p) => this.serie?.priceToCoordinate(p) ?? null,
      largura,
      altura,
    };
  }

  /** Cena de um desenho com as opções atuais (medida só no desenho em edição). */
  cenaDe(d: Desenho, largura: number, altura: number): Cena | null {
    return cena(d, this.conv(largura, altura), { ...this.opcoes, medida: this.estado.medidaEm === d.id || d === this.estado.rascunho });
  }

  private desenhar(alvo: AlvoDesenho): void {
    if (!this.serie) return;
    const { desenhos, rascunho, selecionado, hover } = this.estado;
    const todos = rascunho ? [...desenhos, rascunho] : desenhos;
    if (todos.length === 0) return;
    alvo.useMediaCoordinateSpace(({ context: ctx, mediaSize }) => {
      for (const d of todos) {
        if (d.oculto) continue;
        const s = this.cenaDe(d, mediaSize.width, mediaSize.height);
        if (!s) continue;
        const e = estiloEfetivo(d);
        const sel = d.id === selecionado || d === rascunho;
        const realce = sel || d.id === hover;
        for (const f of s.formas) this.forma(ctx, f, e.cor, e.espessura + (realce ? 0.75 : 0), e.linha, d.tipo);
        ctx.setLineDash([]);
        ctx.font = "11px var(--fonte-mono), ui-monospace, monospace";
        for (const r of s.rotulos) this.rotulo(ctx, r, e.cor);
        if (sel || (d.id === hover && !d.bloqueado)) {
          for (const q of s.alcas) {
            ctx.beginPath();
            ctx.arc(q.x, q.y, sel ? 4.5 : 3.5, 0, Math.PI * 2);
            ctx.fillStyle = "#0a0d12";
            ctx.fill();
            ctx.lineWidth = 2;
            ctx.strokeStyle = e.cor;
            ctx.stroke();
          }
        }
      }
    });
  }

  private forma(ctx: CanvasRenderingContext2D, f: Forma, cor: string, largura: number, estilo: keyof typeof TRACOS, tipo: Desenho["tipo"]): void {
    const c = f.k === "poli" ? cor : (f.cor ?? cor);
    if (f.k === "seg") {
      ctx.strokeStyle = c;
      ctx.lineWidth = f.fino ? Math.max(1, largura - 0.5) : largura;
      ctx.setLineDash(f.tracejado ? TRACOS.tracejada : TRACOS[tipo === "fib" || tipo === "regua" ? "solida" : estilo]);
      ctx.beginPath();
      ctx.moveTo(f.a.x, f.a.y);
      ctx.lineTo(f.b.x, f.b.y);
      ctx.stroke();
    } else if (f.k === "ret") {
      const x = Math.min(f.x1, f.x2);
      const y = Math.min(f.y1, f.y2);
      const w = Math.abs(f.x2 - f.x1);
      const h = Math.abs(f.y2 - f.y1);
      if (f.fundo) {
        ctx.fillStyle = rgba(c, f.fundo);
        ctx.fillRect(x, y, w, h);
      }
      if (f.borda) {
        ctx.strokeStyle = c;
        ctx.lineWidth = largura;
        ctx.setLineDash(TRACOS[estilo]);
        ctx.strokeRect(x, y, w, h);
      }
    } else {
      ctx.fillStyle = rgba(c, f.fundo);
      ctx.beginPath();
      f.pts.forEach((p, i) => (i === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y)));
      ctx.closePath();
      ctx.fill();
    }
  }

  private rotulo(ctx: CanvasRenderingContext2D, r: { x: number; y: number; texto: string; alinhar: string; cor?: string }, cor: string): void {
    const w = ctx.measureText(r.texto).width;
    const x = r.alinhar === "esq" ? r.x : r.alinhar === "dir" ? r.x - w : r.x - w / 2;
    ctx.fillStyle = "rgba(10, 13, 18, 0.72)";
    ctx.fillRect(x - 3, r.y - 11, w + 6, 15);
    ctx.fillStyle = r.cor ?? cor;
    ctx.textBaseline = "alphabetic";
    ctx.fillText(r.texto, x, r.y);
  }
}
