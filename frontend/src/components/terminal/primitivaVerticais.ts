import type {
  IChartApiBase,
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  ISeriesPrimitive,
  SeriesAttachedParameter,
  Time,
} from "lightweight-charts";

type AlvoDesenho = Parameters<IPrimitivePaneRenderer["draw"]>[0];

export interface Vertical {
  time: number;
  rotulo: string;
  cor: string;
}

/** Linhas verticais tracejadas (vencimento dos sinais), com um rótulo no topo. */
export class PrimitivaVerticais implements ISeriesPrimitive<Time> {
  private linhas: Vertical[] = [];
  private chart: IChartApiBase<Time> | null = null;
  private pedirAtualizacao: (() => void) | null = null;
  private readonly visoes: readonly IPrimitivePaneView[];

  constructor() {
    const renderer: IPrimitivePaneRenderer = { draw: (alvo: AlvoDesenho) => this.desenhar(alvo) };
    this.visoes = [{ zOrder: () => "top", renderer: () => renderer }];
  }

  attached(p: SeriesAttachedParameter<Time>): void {
    this.chart = p.chart;
    this.pedirAtualizacao = p.requestUpdate;
  }

  detached(): void {
    this.chart = null;
    this.pedirAtualizacao = null;
  }

  definir(linhas: Vertical[]): void {
    this.linhas = linhas;
    this.pedirAtualizacao?.();
  }

  updateAllViews(): void {}

  paneViews(): readonly IPrimitivePaneView[] {
    return this.visoes;
  }

  private desenhar(alvo: AlvoDesenho): void {
    const chart = this.chart;
    if (!chart || this.linhas.length === 0) return;
    alvo.useBitmapCoordinateSpace(({ context, bitmapSize, horizontalPixelRatio, verticalPixelRatio }) => {
      for (const l of this.linhas) {
        const x = chart.timeScale().timeToCoordinate(l.time as Time);
        if (x === null) continue;
        const px = Math.round(x * horizontalPixelRatio);
        context.save();
        context.strokeStyle = l.cor;
        context.lineWidth = Math.max(1, Math.round(horizontalPixelRatio));
        context.setLineDash([4 * horizontalPixelRatio, 4 * horizontalPixelRatio]);
        context.beginPath();
        context.moveTo(px, 0);
        context.lineTo(px, bitmapSize.height);
        context.stroke();
        context.setLineDash([]);
        context.fillStyle = l.cor;
        context.font = `${Math.round(10 * verticalPixelRatio)}px sans-serif`;
        context.fillText(l.rotulo, px + 4 * horizontalPixelRatio, 14 * verticalPixelRatio);
        context.restore();
      }
    });
  }
}
