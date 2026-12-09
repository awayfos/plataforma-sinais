import type {
  IChartApiBase,
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  ISeriesApi,
  ISeriesPrimitive,
  SeriesAttachedParameter,
  SeriesType,
  Time,
} from "lightweight-charts";
import type { TempoGrafico } from "@/lib/api/tipos";
import { aberturaBarra, tempoDoGrafico } from "@/lib/candles";
import { elementosCamadas, type CamadasAnalise, type OpcoesCamadas, type Conversor, type Elemento, type Tom, type VisibilidadeCamadas } from "@/lib/hud/camadas";

type AlvoDesenho = Parameters<IPrimitivePaneRenderer["draw"]>[0];

export interface CoresCamadas {
  alta: string;
  baixa: string;
  texto: string;
}
const CORES_PADRAO: CoresCamadas = { alta: "#26a69a", baixa: "#ef5350", texto: "#0b0e13" };

function rgba(hex: string, a: number): string {
  const h = hex.replace("#", "");
  const n = parseInt(h.length === 3 ? h.replace(/(.)/g, "$1$1") : h, 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${a})`;
}

/**
 * Camadas da análise do backend desenhadas dentro do painel do gráfico: bandas de regime (fundo), zonas
 * de oferta/demanda estendidas à direita, linhas BOS/CHoCH e rótulos de pivô. A geometria vem de
 * `lib/hud/camadas.ts` (testada); aqui só se converte tempo/preço em pixels e se pinta.
 */
export class PrimitivaCamadas implements ISeriesPrimitive<Time> {
  private dados: CamadasAnalise | null = null;
  private visivel: VisibilidadeCamadas = { zonas: true, estrutura: true, pivos: true, regimes: false };
  private tempo: TempoGrafico = "1m";
  private cores = CORES_PADRAO;
  private opcoes: OpcoesCamadas = {};
  private serie: ISeriesApi<SeriesType> | null = null;
  private chart: IChartApiBase<Time> | null = null;
  private pedirAtualizacao: (() => void) | null = null;
  /** Elementos do quadro atual: calculados no passe de fundo e reaproveitados no da frente. */
  private elementos: Elemento[] | null = null;
  private readonly visoes: readonly IPrimitivePaneView[];

  constructor() {
    const fundo: IPrimitivePaneRenderer = {
      draw: () => {},
      drawBackground: (alvo: AlvoDesenho) => this.desenhar(alvo, "fundo"),
    };
    const frente: IPrimitivePaneRenderer = { draw: (alvo: AlvoDesenho) => this.desenhar(alvo, "frente") };
    this.visoes = [
      { zOrder: () => "bottom", renderer: () => fundo },
      { zOrder: () => "top", renderer: () => frente },
    ];
  }

  attached(p: SeriesAttachedParameter<Time>): void {
    this.serie = p.series;
    this.chart = p.chart;
    this.pedirAtualizacao = p.requestUpdate;
  }

  detached(): void {
    this.serie = null;
    this.chart = null;
    this.pedirAtualizacao = null;
  }

  definir(dados: CamadasAnalise | null, visivel: VisibilidadeCamadas, tempo: TempoGrafico, cores?: CoresCamadas, opcoes: OpcoesCamadas = {}): void {
    this.opcoes = opcoes;
    this.dados = dados;
    this.visivel = visivel;
    this.tempo = tempo;
    if (cores) this.cores = cores;
    this.elementos = null;
    this.pedirAtualizacao?.();
  }

  /** Chamado a cada quadro antes de pintar: invalida a lista de elementos. */
  updateAllViews(): void {
    this.elementos = null;
  }

  paneViews(): readonly IPrimitivePaneView[] {
    return this.visoes;
  }

  private conversor(largura: number): Conversor | null {
    const serie = this.serie;
    const chart = this.chart;
    if (!serie || !chart) return null;
    const escala = chart.timeScale();
    return {
      largura,
      // Os instantes da análise são de candles de 1m: alinha à barra do tempo gráfico atual.
      x: (ms) => escala.timeToCoordinate(tempoDoGrafico(aberturaBarra(ms, this.tempo), this.tempo) as Time),
      y: (preco) => serie.priceToCoordinate(preco),
    };
  }

  private desenhar(alvo: AlvoDesenho, passe: "fundo" | "frente"): void {
    if (!this.dados) return;
    alvo.useMediaCoordinateSpace(({ context, mediaSize }) => {
      const conv = this.conversor(mediaSize.width);
      if (!conv) return;
      // O fundo abre o quadro e calcula; a frente reaproveita (mesma geometria, uma só conversão).
      if (passe === "fundo" || !this.elementos) this.elementos = elementosCamadas(this.dados, this.visivel, conv, this.opcoes);
      const todos = this.elementos;
      const cor = (t: Tom) => (t === "alta" ? this.cores.alta : this.cores.baixa);
      for (const e of todos) {
        const fundo = e.tipo === "banda" || e.tipo === "faixa" || e.tipo === "caixa";
        if (fundo !== (passe === "fundo")) continue;
        pintar(context, e, e.tipo === "caixa" ? this.cores.texto : cor(e.tom), this.cores.texto, mediaSize.height);
      }
    });
  }
}

function pintar(ctx: CanvasRenderingContext2D, e: Elemento, cor: string, texto: string, altura: number): void {
  switch (e.tipo) {
    case "banda":
      ctx.fillStyle = rgba(cor, 0.06);
      ctx.fillRect(e.x0, 0, Math.max(1, e.x1 - e.x0), altura);
      return;
    case "caixa":
      ctx.strokeStyle = "rgba(163, 172, 186, 0.8)";
      ctx.lineWidth = 1;
      ctx.setLineDash(e.status === "ativa" ? [] : [4, 3]);
      ctx.strokeRect(e.x0 + 0.5, e.y0 + 0.5, e.x1 - e.x0 - 1, e.y1 - e.y0 - 1);
      ctx.setLineDash([]);
      return;
    case "faixa":
      ctx.fillStyle = rgba(cor, 0.2 * e.opacidade);
      ctx.fillRect(e.x0, e.y0, e.x1 - e.x0, Math.max(2, e.y1 - e.y0));
      ctx.strokeStyle = rgba(cor, 0.55 * e.opacidade);
      ctx.lineWidth = 1;
      ctx.strokeRect(e.x0 + 0.5, e.y0 + 0.5, e.x1 - e.x0 - 1, Math.max(2, e.y1 - e.y0) - 1);
      return;
    case "linha":
      ctx.strokeStyle = cor;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(e.x0, e.y);
      ctx.lineTo(e.x1, e.y);
      ctx.stroke();
      return;
    case "tag": {
      const forte = e.camada === "zonas";
      ctx.font = `700 ${forte ? 10 : 9}px Inter, system-ui, sans-serif`;
      const largura = ctx.measureText(e.texto).width + 8;
      const x = e.camada === "zonas" ? e.x : e.x - largura / 2;
      ctx.fillStyle = cor;
      ctx.beginPath();
      ctx.roundRect(x, e.y, largura, 14, 3);
      ctx.fill();
      ctx.fillStyle = texto;
      ctx.textBaseline = "middle";
      ctx.fillText(e.texto, x + 4, e.y + 7.5);
      return;
    }
  }
}
