import type {
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  ISeriesApi,
  ISeriesPrimitive,
  SeriesAttachedParameter,
  SeriesType,
  Time,
} from "lightweight-charts";
import type { Ancora, Desenho } from "@/lib/api/tipos";
import { segmentoNaTela, type Ponto } from "@/lib/grafico/desenhos";

type AlvoDesenho = Parameters<IPrimitivePaneRenderer["draw"]>[0];
type DesenhoAncorado = Extract<Desenho, { tipo: "tendencia" | "raio" | "raioH" }>;

/**
 * Linhas de tendência, raios e raios horizontais (desenhos v2 ancorados em tempo e preço). `xDoTempo`
 * converte o instante (ms UTC) em coordenada x — inclusive fora das barras carregadas (extrapola pelo
 * espaçamento), o que o `timeToCoordinate` da biblioteca não faz.
 */
export class PrimitivaDesenhos implements ISeriesPrimitive<Time> {
  private desenhos: DesenhoAncorado[] = [];
  private rascunho: DesenhoAncorado | null = null;
  private selecionado: string | null = null;
  private serie: ISeriesApi<SeriesType> | null = null;
  private pedirAtualizacao: (() => void) | null = null;
  private readonly visoes: readonly IPrimitivePaneView[];

  constructor(
    private readonly xDoTempo: (t: number) => number | null,
    private readonly cor = "#d6ad5c",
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

  /** Desenhos salvos, o que está sendo desenhado (segue o mouse) e o selecionado (realçado). */
  definir(desenhos: Desenho[], rascunho: Desenho | null = null, selecionado: string | null = null): void {
    const ancorado = (d: Desenho): d is DesenhoAncorado => d.tipo === "tendencia" || d.tipo === "raio" || d.tipo === "raioH";
    this.desenhos = desenhos.filter(ancorado);
    this.rascunho = rascunho && ancorado(rascunho) ? rascunho : null;
    this.selecionado = selecionado;
    this.pedirAtualizacao?.();
  }

  updateAllViews(): void {}

  paneViews(): readonly IPrimitivePaneView[] {
    return this.visoes;
  }

  /** Segmento na tela (px de mídia) de um desenho, para desenhar e para achar o clicado. */
  segmento(d: DesenhoAncorado, largura: number): [Ponto, Ponto] | null {
    const p = (a: Ancora): Ponto | null => {
      const x = this.xDoTempo(a.t);
      const y = this.serie?.priceToCoordinate(a.preco) ?? null;
      return x === null || y === null ? null : { x, y };
    };
    const a = p(d.a);
    if (!a) return null;
    return segmentoNaTela(d.tipo, a, d.tipo === "raioH" ? null : p(d.b), largura);
  }

  private desenhar(alvo: AlvoDesenho): void {
    if (!this.serie) return;
    const todos = this.rascunho ? [...this.desenhos, this.rascunho] : this.desenhos;
    if (todos.length === 0) return;
    alvo.useMediaCoordinateSpace(({ context, mediaSize }) => {
      for (const d of todos) {
        const s = this.segmento(d, mediaSize.width);
        if (!s) continue;
        const realce = d.id === this.selecionado || d === this.rascunho;
        context.strokeStyle = this.cor;
        context.lineWidth = realce ? 2 : 1.25;
        context.setLineDash(d === this.rascunho ? [4, 3] : []);
        context.beginPath();
        context.moveTo(s[0].x, s[0].y);
        context.lineTo(s[1].x, s[1].y);
        context.stroke();
        if (realce) {
          context.fillStyle = this.cor;
          for (const q of d.tipo === "raioH" ? [s[0]] : [s[0], s[1]]) {
            context.beginPath();
            context.arc(q.x, q.y, 3, 0, Math.PI * 2);
            context.fill();
          }
        }
      }
      context.setLineDash([]);
    });
  }
}
