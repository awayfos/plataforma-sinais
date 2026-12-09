"use client";

import {
  CandlestickSeries,
  ColorType,
  CrosshairMode,
  HistogramSeries,
  LineSeries,
  LineStyle,
  createChart,
  createSeriesMarkers,
  type IChartApi,
  type ISeriesMarkersPluginApi,
  type IPriceLine,
  type ISeriesApi,
  type Logical,
  type LogicalRange,
  type MouseEventParams,
  type SeriesType,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";
import { useEffect, useImperativeHandle, useMemo, useRef, useState, useSyncExternalStore, type Ref } from "react";
import { AgrupadorQuadros } from "@/lib/agrupador";
import type { Ancora, Candle, CandleAoVivo, Desenho, IndicadoresGrafico, TempoGrafico } from "@/lib/api/tipos";
import { TEMPOS_DIARIOS, aberturaBarra, duracaoTempo, numero, proximoFechamento, tempoDoGrafico } from "@/lib/candles";
import { formatarContagemVela } from "@/lib/formato";
import { CONFIG_PADRAO, rotulos, type ConfigIndicadores } from "@/lib/grafico/configIndicadores";
import {
  PONTOS,
  aplicarEstilo,
  ancoras,
  arredondarPreco,
  clonarDesenho,
  comAncora,
  criarDesenho,
  moverDesenho,
  type Ferramenta,
} from "@/lib/grafico/desenhos";
import { acharAlca, acharDesenho, caixaDaCena, type Ponto } from "@/lib/grafico/geometria";
import { imaAtivo, precoAderido, restringirHorizontal } from "@/lib/grafico/snap";
import {
  deslocarFaixa,
  faixaInicial,
  faixaTempoReal,
  foraDoTempoReal,
  precisaHistorico,
  zoomFaixa,
  type Faixa,
} from "@/lib/grafico/enquadramento";
import { criarFormatadorPreco, formatoPrecoSerie, formatoVolumeSerie } from "@/lib/grafico/formatoPreco";
import { rotuloCursor, rotuloMarca } from "@/lib/grafico/fuso";
import { CarregadorHistorico } from "@/lib/grafico/historico";
import { modoCursor } from "@/lib/grafico/ima";
import { acharLacunas } from "@/lib/grafico/lacunas";
import { Loja } from "@/lib/grafico/loja";
import { barraEAnterior, resumoLegenda, type ResumoLegenda } from "@/lib/grafico/legenda";
import type { CandleNumerico, Serie } from "@/lib/indicadores";
import { IndicadoresIncrementais } from "@/lib/indicadoresIncrementais";
import type { Marcacoes } from "@/lib/marcadores";
import { publicarPreco } from "@/lib/precos";
import { agoraServidor } from "@/lib/relogio";
import { SerieAoVivo } from "@/lib/serieAoVivo";
import type { Canal } from "@/lib/ws/cliente";
import { useCanal } from "@/lib/ws/ProvedorTempoReal";
import { LegendaGrafico, type ValorIndicador } from "./LegendaGrafico";
import { DEF, type DefSaida } from "@/lib/grafico/indicadores/catalogo";
import { moverPainel, visivelNoTempo, type InstanciaIndicador } from "@/lib/grafico/indicadores/instancias";
import { MotorIndicador } from "@/lib/grafico/indicadores/motor";
import { ConfigInstancia } from "./indicadores/ConfigInstancia";
import { LinhaIndicador, type AcoesLegenda, type LinhaLegenda } from "./indicadores/LegendaIndicadores";
import { PrimitivaDesenhos, ESTADO_VAZIO, type EstadoDesenhos } from "./primitivaDesenhos";
import { DialogoDesenho } from "./desenho/DialogoDesenho";
import { MenuContextoDesenho } from "./desenho/MenuContextoDesenho";
import { MiniBarraDesenho } from "./desenho/MiniBarraDesenho";
import type { AcoesDesenho } from "./desenho/paleta";
import { PrimitivaVerticais } from "./primitivaVerticais";
import { PrimitivaCamadas } from "./primitivaCamadas";
import { atrSimples, VISIBILIDADE_PADRAO, type CamadasAnalise, type VisibilidadeCamadas } from "@/lib/hud/camadas";
import type { TemaHud, TipoGrafico } from "@/lib/hud/layout";
import { executarPeriodo } from "@/lib/grafico/periodoExec";
import type { Periodo } from "@/lib/hud/periodos";
import { coresCamadas, coresDoTema } from "@/lib/hud/tema";

export type { Ferramenta } from "@/lib/grafico/desenhos";
type CanalCandles = Extract<Canal, `candles:${string}`>;

const paraTempo = (ms: number) => tempoDoGrafico(ms) as UTCTimestamp;

const COR = {
  fundo: "#0a0d12",
  grade: "#121821",
  texto: "#7d8798",
  borda: "#1a212c",
  alta: "#26b58c",
  baixa: "#f0616d",
  ouro: "#d6ad5c",
  azul: "#5aa9e6",
  roxo: "#b48cf2",
  cinza: "rgba(163, 172, 186, 0.55)",
};
/** Movimento (px) a partir do qual um toque/clique vira arraste. */
const LIMIAR_ARRASTE = 6;
/** Lacunas marcadas no gráfico (as mais recentes). */
const MAX_LACUNAS = 50;

/** PriceScaleMode do lightweight-charts (Normal, Logarithmic, Percentage). */
const MODO_NORMAL = 0;
const MODO_LOG = 1;
const MODO_PORCENTAGEM = 2;

function novoId(): string {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}

function linha(serie: Serie, tempos: UTCTimestamp[]) {
  return serie.map((v, i) => (v === null ? { time: tempos[i]! } : { time: tempos[i]!, value: v }));
}

function numerico(k: Candle): CandleNumerico {
  return { t: k.t, h: numero(k.h), l: numero(k.l), c: numero(k.c), v: numero(k.v) };
}

/** Barra parcial (faltaram minutos de coleta) sai vazada, para não passar por barra completa. */
function barra(k: Candle, time: UTCTimestamp) {
  const b = { time, open: numero(k.o), high: numero(k.h), low: numero(k.l), close: numero(k.c) };
  if (!k.parcial) return b;
  const cor = b.close >= b.open ? COR.alta : COR.baixa;
  return { ...b, color: "rgba(0, 0, 0, 0)", borderColor: cor, wickColor: cor };
}

function barraVolume(k: Candle, time: UTCTimestamp) {
  return {
    time,
    value: numero(k.v),
    color: numero(k.c) >= numero(k.o) ? "rgba(38, 181, 140, 0.32)" : "rgba(240, 97, 109, 0.32)",
  };
}

function corHist(h: number) {
  return h >= 0 ? "rgba(38, 181, 140, 0.6)" : "rgba(240, 97, 109, 0.6)";
}

interface SeriesIndicadores {
  lista: ISeriesApi<SeriesType>[];
  ema9?: ISeriesApi<"Line">;
  ema21?: ISeriesApi<"Line">;
  bbMedia?: ISeriesApi<"Line">;
  bbSup?: ISeriesApi<"Line">;
  bbInf?: ISeriesApi<"Line">;
  vwap?: ISeriesApi<"Line">;
  rsi?: ISeriesApi<"Line">;
  macdHist?: ISeriesApi<"Histogram">;
  macd?: ISeriesApi<"Line">;
  macdSinal?: ISeriesApi<"Line">;
}

/** Carga completa (histórico novo): setData em todas as séries de indicadores. */
function preencherIndicadores(s: SeriesIndicadores, inc: IndicadoresIncrementais, tempos: UTCTimestamp[]): void {
  const x = inc.series();
  s.ema9?.setData(linha(x.ema9, tempos));
  s.ema21?.setData(linha(x.ema21, tempos));
  s.bbSup?.setData(linha(x.bbSup, tempos));
  s.bbMedia?.setData(linha(x.bbMedia, tempos));
  s.bbInf?.setData(linha(x.bbInf, tempos));
  s.vwap?.setData(linha(x.vwap, tempos));
  s.rsi?.setData(linha(x.rsi, tempos));
  s.macd?.setData(linha(x.macd, tempos));
  s.macdSinal?.setData(linha(x.macdSinal, tempos));
  s.macdHist?.setData(x.macdHist.map((h, i) => (h === null ? { time: tempos[i]! } : { time: tempos[i]!, value: h, color: corHist(h) })));
}

/** Tick: só o ponto da barra tocada (update), sem setData. `historico`: a barra não é a última (oficial atrasado). */
function atualizarIndicadores(
  s: SeriesIndicadores,
  inc: IndicadoresIncrementais,
  i: number,
  time: UTCTimestamp,
  historico = false,
): void {
  const p = inc.ponto(i);
  const up = (serie: ISeriesApi<"Line"> | undefined, v: number | null) =>
    serie?.update(v === null ? { time } : { time, value: v }, historico);
  up(s.ema9, p.ema9);
  up(s.ema21, p.ema21);
  up(s.bbSup, p.bbSup);
  up(s.bbMedia, p.bbMedia);
  up(s.bbInf, p.bbInf);
  up(s.vwap, p.vwap);
  up(s.rsi, p.rsi);
  up(s.macd, p.macd);
  up(s.macdSinal, p.macdSinal);
  s.macdHist?.update(p.macdHist === null ? { time } : { time, value: p.macdHist, color: corHist(p.macdHist) }, historico);
}

const SEM_INSTANCIAS: InstanciaIndicador[] = [];
const ESTILO_LINHA = { solida: LineStyle.Solid, tracejada: LineStyle.Dashed, pontilhada: LineStyle.Dotted } as const;
const ALTURA_PAINEL = 120;
const ALTURA_MINIMIZADA = 30;
const ALTURA_MAXIMIZADA = 340;

/** Instância de indicador no gráfico: motor incremental, uma série por linha e o painel que ocupa. */
interface InstanciaNoGrafico {
  inst: InstanciaIndicador;
  motor: MotorIndicador;
  series: Record<string, ISeriesApi<SeriesType>>;
  painel: number;
}

function corBarraIndicador(inst: InstanciaIndicador, v: number, subiu: boolean): string {
  if (inst.tipo === "volume") return subiu ? "rgba(38, 181, 140, 0.55)" : "rgba(240, 97, 109, 0.55)";
  return corHist(v);
}

/** Ponto de uma linha do indicador na barra `i` (histograma com cor por barra). */
function pontoInstancia(e: InstanciaNoGrafico, saida: DefSaida, i: number, time: UTCTimestamp, candles: Candle[]) {
  const v = e.motor.series()[saida.chave]?.[i] ?? null;
  if (v === null) return { time };
  if (saida.tipo === "linha") return { time, value: v };
  const subiu = i === 0 || numero(candles[i]!.c) >= numero(candles[i - 1]!.c);
  return { time, value: v, color: corBarraIndicador(e.inst, v, subiu) };
}

const SEM_ROTULO = { lastValueVisible: false, priceLineVisible: false, crosshairMarkerVisible: false } as const;
const SEM_MARCACOES: Marcacoes = { marcadores: [], linhasEntrada: [], verticais: [] };

/** Ações imperativas que o HUD pede ao gráfico (barra do gráfico e períodos). */
export interface AcoesGrafico {
  /** Imagem do gráfico (para baixar como PNG); `null` se ainda não existe. */
  capturar(): HTMLCanvasElement | null;
  /** Enquadra o período (1D … Tudo) terminando na última barra. */
  periodo(p: Periodo, tempoAlvo?: TempoGrafico): Promise<{ curto: boolean; cancelado: boolean }>;
}

export function Grafico({
  ref,
  camadas = null,
  visibilidadeCamadas = VISIBILIDADE_PADRAO,
  tema = "escuro",
  tipo = "velas",
  log = false,
  porcentagem = false,
  candles,
  canal,
  tempo,
  casas = 2,
  indicadores,
  config = CONFIG_PADRAO,
  paineis,
  desenhos,
  ferramenta,
  ima = false,
  aoCriarDesenho,
  aoMudarDesenhos,
  aoTerminarDesenho,
  selecionado: selecionadoExterno,
  aoSelecionar,
  instancias = SEM_INSTANCIAS,
  aoMudarInstancias,
  buscarHistorico,
  rotulo,
  marcacoes,
}: {
  ref?: Ref<AcoesGrafico>;
  /** Camadas da análise do backend (zonas, BOS/CHoCH, pivôs, regimes) e quais estão ligadas. */
  camadas?: CamadasAnalise | null;
  visibilidadeCamadas?: VisibilidadeCamadas;
  tema?: TemaHud;
  tipo?: TipoGrafico;
  log?: boolean;
  porcentagem?: boolean;
  /** Histórico fechado (REST). Os ticks ao vivo chegam pelo canal e são aplicados direto no gráfico. */
  candles: Candle[];
  /** `candles:SIMB:tg` da série exibida (também identifica a série para a legenda). */
  canal: CanalCandles | null;
  tempo: TempoGrafico;
  /** Casas decimais do preço do ativo (eixo, legenda, desenhos). */
  casas?: number;
  indicadores: IndicadoresGrafico;
  /** Períodos e cores dos indicadores. */
  config?: ConfigIndicadores;
  /** RSI e MACD em painéis próprios (modo Avançado). */
  paineis: boolean;
  desenhos: Desenho[];
  ferramenta: Ferramenta;
  /** Cursor e cliques de desenho grudam no OHLC da barra. */
  ima?: boolean;
  aoCriarDesenho: (d: Desenho) => void;
  /** Lista nova depois de mover ou apagar um desenho no gráfico (Delete). */
  aoMudarDesenhos?: (lista: Desenho[]) => void;
  /** Desenho concluído: o Terminal volta para o cursor. */
  aoTerminarDesenho?: () => void;
  /** Desenho selecionado (controlado pelo Terminal, que o mostra na árvore de objetos). */
  selecionado?: string | null;
  aoSelecionar?: (id: string | null) => void;
  /** Indicadores por instância (fase B): vários do mesmo tipo, com legenda, configurações e painéis. */
  instancias?: InstanciaIndicador[];
  aoMudarInstancias?: (lista: InstanciaIndicador[]) => void;
  /** Página anterior (REST com `ate`) para o histórico infinito. */
  buscarHistorico?: (ate: number, sinal: AbortSignal) => Promise<Candle[]>;
  rotulo: string;
  /** Sinais no gráfico: entrada (candle e preço), vencimento e resultado. */
  marcacoes?: Marcacoes;
}) {
  const raiz = useRef<HTMLDivElement>(null);
  const caixa = useRef<HTMLDivElement>(null);
  const grafico = useRef<IChartApi | null>(null);
  const velas = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volume = useRef<ISeriesApi<"Histogram"> | null>(null);
  const camadasPrim = useRef<PrimitivaCamadas | null>(null);
  const ancorados = useRef<PrimitivaDesenhos | null>(null);
  const linhasEntrada = useRef<IPriceLine[]>([]);
  const marcas = useRef<ISeriesMarkersPluginApi<Time> | null>(null);
  const verticais = useRef<PrimitivaVerticais | null>(null);
  const linhaPreco = useRef<IPriceLine | null>(null);
  const ind = useRef<SeriesIndicadores>({ lista: [] });
  const agrupador = useRef<AgrupadorQuadros<{ canal: string; tick: CandleAoVivo }> | null>(null);
  const canalEnquadrado = useRef<string | null>(null);
  const focoRef = useRef<number | null>(null);
  const canalRef = useRef(canal);
  const tempoRef = useRef(tempo);
  const casasRef = useRef(casas);
  const ferramentaRef = useRef(ferramenta);
  const imaRef = useRef(ima);
  const desenhosRef = useRef(desenhos);
  const marcacoesRef = useRef(marcacoes ?? SEM_MARCACOES);
  const aoCriarRef = useRef(aoCriarDesenho);
  const aoMudarRef = useRef(aoMudarDesenhos);
  const aoTerminarRef = useRef(aoTerminarDesenho);
  const buscarRef = useRef(buscarHistorico);
  const pontosRef = useRef<Ancora[]>([]);
  const selecionadoRef = useRef<string | null>(null);
  const estadoRef = useRef<EstadoDesenhos>(ESTADO_VAZIO);
  const aoSelecionarRef = useRef(aoSelecionar);
  const emArrasteRef = useRef(false);
  /** Geração do preset de período em curso; qualquer mudança que o invalide soma 1. */
  const periodoGeracao = useRef(0);
  const instRef = useRef<Map<string, InstanciaNoGrafico>>(new Map());
  const aoMudarInstRef = useRef(aoMudarInstancias);
  const instanciasRef = useRef(instancias);
  const historicoRef = useRef<CarregadorHistorico | null>(null);
  // Estado que o gráfico (imperativo) publica: sem setState dentro de efeitos.
  const [lojaLegenda] = useState(() => new Loja<{ resumo: ResumoLegenda | null; indice: number | null }>({ resumo: null, indice: null }));
  const [lojaPendente] = useState(() => new Loja<Ancora | null>(null));
  const [lojaSel] = useState(() => new Loja<string | null>(null));
  const [lojaMini] = useState(() => new Loja<Ponto | null>(null));
  const [lojaMenu] = useState(() => new Loja<{ x: number; y: number; id: string } | null>(null));
  const [lojaDialogo] = useState(() => new Loja<string | null>(null));
  const [lojaCfgInd] = useState(() => new Loja<string | null>(null));
  const [lojaPaineis] = useState(() => new Loja<Record<string, number>>({}));
  const [estadoPainel, setEstadoPainel] = useState<Record<string, "max" | "min">>({});
  const cfgIndId = useSyncExternalStore(lojaCfgInd.assinar, lojaCfgInd.ler, lojaCfgInd.ler);
  const topoPaineis = useSyncExternalStore(lojaPaineis.assinar, lojaPaineis.ler, lojaPaineis.ler);
  const selId = useSyncExternalStore(lojaSel.assinar, lojaSel.ler, lojaSel.ler);
  const posMini = useSyncExternalStore(lojaMini.assinar, lojaMini.ler, lojaMini.ler);
  const menu = useSyncExternalStore(lojaMenu.assinar, lojaMenu.ler, lojaMenu.ler);
  const dialogoId = useSyncExternalStore(lojaDialogo.assinar, lojaDialogo.ler, lojaDialogo.ler);
  const legenda = useSyncExternalStore(lojaLegenda.assinar, lojaLegenda.ler, lojaLegenda.ler);
  const pendente = useSyncExternalStore(lojaPendente.assinar, lojaPendente.ler, lojaPendente.ler);
  const [tempoReal, setTempoReal] = useState(true);
  const [carregandoHistorico, setCarregandoHistorico] = useState(false);
  const [serie] = useState(() => new SerieAoVivo());
  const [inc] = useState(() => new IndicadoresIncrementais(config));
  const diario = TEMPOS_DIARIOS.includes(tempo);
  const formatar = useMemo(() => criarFormatadorPreco(casas), [casas]);

  useEffect(() => {
    canalRef.current = canal;
    tempoRef.current = tempo;
    ferramentaRef.current = ferramenta;
    imaRef.current = ima;
    casasRef.current = casas;
    // Durante um arraste a lista local manda (re-renderizações da legenda não podem desfazê-lo).
    if (!emArrasteRef.current) desenhosRef.current = desenhos;
    marcacoesRef.current = marcacoes ?? SEM_MARCACOES;
    aoCriarRef.current = aoCriarDesenho;
    aoMudarRef.current = aoMudarDesenhos;
    aoTerminarRef.current = aoTerminarDesenho;
    aoSelecionarRef.current = aoSelecionar;
    aoMudarInstRef.current = aoMudarInstancias;
    instanciasRef.current = instancias;
    buscarRef.current = buscarHistorico;
  });

  /** Legenda: barra do cursor (se houver) ou a última, com a anterior para a variação. Só re-renderiza ela. */
  function atualizarLegenda() {
    const lista = serie.candles;
    const achado = focoRef.current !== null ? barraEAnterior(lista, focoRef.current) : null;
    const k = achado?.k ?? lista.at(-1) ?? null;
    const anterior = achado ? achado.anterior : (lista.at(-2) ?? null);
    const indice = achado ? lista.indexOf(achado.k) : lista.length - 1;
    lojaLegenda.definir({ resumo: resumoLegenda(k, anterior), indice: k ? indice : null });
  }

  /** Rótulo do último preço no eixo: cor da barra (alta/baixa) e contagem até o fechamento. */
  function atualizarRotuloPreco() {
    const v = velas.current;
    const ultimo = serie.candles.at(-1);
    if (!v || !ultimo) return;
    const agora = agoraServidor(Date.now());
    const fecha = proximoFechamento(ultimo.t, duracaoTempo(tempoRef.current), agora);
    const title = formatarContagemVela(fecha - agora);
    const color = numero(ultimo.c) >= numero(ultimo.o) ? COR.alta : COR.baixa;
    const price = numero(ultimo.c);
    if (!linhaPreco.current) {
      linhaPreco.current = v.createPriceLine({ price, color, lineWidth: 1, lineStyle: LineStyle.Dotted, axisLabelVisible: true, title });
    } else {
      linhaPreco.current.applyOptions({ price, color, title });
    }
  }

  /** Marcações dos sinais + lacunas de coleta (linhas verticais tracejadas). */
  function desenharVerticais() {
    const cores = { alta: COR.alta, baixa: COR.baixa, neutro: COR.texto, ouro: COR.ouro } as const;
    const m = marcacoesRef.current;
    const dur = duracaoTempo(tempoRef.current);
    const lacunas = acharLacunas(serie.candles, dur)
      .slice(-MAX_LACUNAS)
      .map((l) => ({ time: paraTempo(l.antes), rotulo: `Lacuna: ${l.periodos} ${l.periodos === 1 ? "barra" : "barras"}`, cor: COR.texto }));
    verticais.current?.definir([...m.verticais.map((x) => ({ time: x.time, rotulo: x.rotulo, cor: cores[x.cor] })), ...lacunas]);
  }

  /** Depois de qualquer mudança na série: preço, legenda, atributos para testes e preço ao vivo. */
  function aposMudanca() {
    const ultimo = serie.candles.at(-1);
    atualizarRotuloPreco();
    atualizarLegenda();
    const el = raiz.current;
    if (el) {
      el.dataset.barras = String(serie.candles.length);
      el.dataset.ultimoFechamento = ultimo?.c ?? "";
      const v = velas.current;
      // O texto que o eixo de preço mostra para o último preço (formatador da própria série).
      el.dataset.rotuloPreco = v && ultimo ? v.priceFormatter().format(numero(ultimo.c)) : "";
    }
    const simbolo = serie.canal?.split(":")[1];
    if (simbolo && ultimo) publicarPreco(simbolo, ultimo.c);
  }

  /** Recarrega todas as séries a partir de `serie.candles` (histórico novo ou páginas antigas). */
  function recarregarSeries() {
    const v = velas.current;
    const vol = volume.current;
    if (!v || !vol) return;
    const tempos = serie.candles.map((k) => paraTempo(k.t));
    v.setData(serie.candles.map((k, i) => barra(k, tempos[i]!)));
    vol.setData(serie.candles.map((k, i) => barraVolume(k, tempos[i]!)));
    inc.carregar(serie.candles.map(numerico));
    preencherIndicadores(ind.current, inc, tempos);
    preencherInstancias();
    desenharVerticais();
  }

  /** Série inteira de uma saída; as projetadas (Senkou) ganham pontos nas barras futuras. */
  function dadosSaida(e: InstanciaNoGrafico, saida: DefSaida) {
    const dados = serie.candles.map((k, i) => pontoInstancia(e, saida, i, paraTempo(k.t), serie.candles));
    const ultimo = serie.candles.at(-1);
    if (saida.projetada && ultimo) {
      const dur = duracaoTempo(tempoRef.current);
      const fut = e.motor.projecao()[saida.chave] ?? [];
      fut.forEach((v, j) => {
        const time = paraTempo(ultimo.t + (j + 1) * dur);
        dados.push((v === null ? { time } : { time, value: v }) as never);
      });
    }
    return dados;
  }

  /** Carga completa das linhas de todos os indicadores por instância. */
  function preencherInstancias() {
    for (const e of instRef.current.values()) {
      e.motor.carregar(serie.candles.map(numerico));
      for (const saida of DEF[e.inst.tipo].saidas) e.series[saida.chave]?.setData(dadosSaida(e, saida) as never);
    }
  }

  /** Ticks: cada motor recalcula só o que mudou; as séries recebem `update` (as deslocadas, desde `desde − deslocamento`). */
  function atualizarInstancias(tocados: number[]) {
    const ultimo = serie.candles.length - 1;
    for (const e of instRef.current.values()) {
      let desde = Infinity;
      for (const i of tocados) desde = Math.min(desde, e.motor.aplicar(numerico(serie.candles[i]!)).desde);
      for (const saida of DEF[e.inst.tipo].saidas) {
        if (saida.projetada) {
          e.series[saida.chave]?.setData(dadosSaida(e, saida) as never);
          continue;
        }
        const d = saida.deslocada ? Number(e.inst.entradas.deslocamento ?? 0) : 0;
        for (let i = Math.max(0, desde - d); i <= ultimo; i++) {
          e.series[saida.chave]?.update(pontoInstancia(e, saida, i, paraTempo(serie.candles[i]!.t), serie.candles) as never, i < ultimo);
        }
      }
    }
  }

  /**
   * Um quadro de ticks: aplica na série e atualiza só as barras tocadas, em ordem de tempo. Uma barra anterior
   * à última (oficial atrasado) usa a atualização histórica do gráfico, e os indicadores são reescritos
   * dela até o fim (dependem das barras anteriores).
   */
  function descarregar(itens: { canal: string; tick: CandleAoVivo }[]) {
    const v = velas.current;
    const vol = volume.current;
    if (!v || !vol) return;
    const n0 = serie.candles.length;
    const tocados = serie.aplicarLote(itens);
    if (tocados.length === 0) return;
    const ultimo = serie.candles.length - 1;
    const tempos = (i: number) => paraTempo(serie.candles[i]!.t);
    let desde = Infinity;
    for (const i of tocados) {
      const k = serie.candles[i]!;
      const time = tempos(i);
      v.update(barra(k, time), i < ultimo);
      vol.update(barraVolume(k, time), i < ultimo);
      desde = Math.min(desde, inc.aplicar(numerico(k)).desde);
    }
    for (let i = desde; i <= ultimo; i++) atualizarIndicadores(ind.current, inc, i, tempos(i), i < ultimo);
    atualizarInstancias(tocados);
    if (serie.candles.length !== n0) desenharVerticais();
    aposMudanca();
  }

  /** Âncora (tempo da barra, preço) de um ponto do gráfico; com ímã, o preço gruda no OHLC da barra. */
  function ancoraEm(p: Ponto, ima = imaRef.current): Ancora | null {
    const chart = grafico.current;
    const v = velas.current;
    if (!chart || !v) return null;
    const bruto = v.coordinateToPrice(p.y);
    const preco = bruto === null ? null : arredondarPreco(Number(bruto), casasRef.current);
    const logico = chart.timeScale().coordinateToLogical(p.x);
    if (preco === null || logico === null) return null;
    const lista = serie.candles;
    if (lista.length === 0) return null;
    const i = Math.round(logico);
    const dur = duracaoTempo(tempoRef.current);
    // Fora das barras carregadas (à direita, no futuro): extrapola pelo período.
    const t = i < lista.length ? lista[Math.max(0, i)]!.t : lista.at(-1)!.t + (i - lista.length + 1) * dur;
    let valor = preco;
    const k = lista[i];
    if (k) {
      valor = precoAderido(valor, p.y, { o: numero(k.o), h: numero(k.h), l: numero(k.l), c: numero(k.c) }, (x) => v.priceToCoordinate(x), ima);
    }
    return { t: aberturaBarra(t, tempoRef.current), preco: arredondarPreco(valor, casasRef.current) };
  }

  /** Coordenada x de um instante, mesmo fora das barras carregadas (extrapolação pelo período). */
  function xDoTempo(t: number): number | null {
    const chart = grafico.current;
    const lista = serie.candles;
    if (!chart || lista.length === 0) return null;
    const dur = duracaoTempo(tempoRef.current);
    let lo = 0;
    let hi = lista.length - 1;
    let logico: number;
    if (t <= lista[0]!.t) logico = (t - lista[0]!.t) / dur;
    else if (t >= lista[hi]!.t) logico = hi + (t - lista[hi]!.t) / dur;
    else {
      while (hi - lo > 1) {
        const m = (lo + hi) >> 1;
        if (lista[m]!.t <= t) lo = m;
        else hi = m;
      }
      const a = lista[lo]!.t;
      const b = lista[hi]!.t;
      logico = lo + (t - a) / (b - a);
    }
    return chart.timeScale().logicalToCoordinate(logico as Logical);
  }

  /** Tamanho da área de preço (painel 0) para estender retas e testar cliques. */
  function areaPreco() {
    const el = caixa.current;
    const t = grafico.current?.paneSize?.(0);
    return { largura: t?.width ?? el?.clientWidth ?? 0, altura: t?.height ?? el?.clientHeight ?? 0 };
  }

  function opcoesCena() {
    return { casas: casasRef.current, duracao: duracaoTempo(tempoRef.current) };
  }

  /** Desenho visível mais perto do ponto (tolerância de alguns pixels). */
  function desenhoEm(p: Ponto): Desenho | null {
    const prim = ancorados.current;
    if (!prim) return null;
    const a = areaPreco();
    if (p.y > a.altura || p.x > a.largura) return null;
    return acharDesenho(desenhosRef.current, p, prim.conv(a.largura, a.altura), opcoesCena());
  }

  function cenaDoSelecionado() {
    const d = desenhosRef.current.find((x) => x.id === selecionadoRef.current);
    const a = areaPreco();
    return d ? { d, cena: ancorados.current?.cenaDe(d, a.largura, a.altura) ?? null } : null;
  }

  /** Posição da mini-barra: acima do desenho selecionado (some durante arraste ou sem seleção). */
  function atualizarMini() {
    const s = emArrasteRef.current ? null : cenaDoSelecionado();
    if (!s?.cena || s.d.oculto) {
      lojaMini.definir(null);
      delete raiz.current?.dataset.caixaSel;
      return;
    }
    const c = caixaDaCena(s.cena);
    // Ajuda dos testes e2e: caixa (px do gráfico) do desenho selecionado.
    if (raiz.current) raiz.current.dataset.caixaSel = [c.x1, c.y1, c.x2, c.y2].map(Math.round).join(",");
    const larg = areaPreco().largura;
    const x = Math.round(Math.min(Math.max((c.x1 + c.x2) / 2, 150), Math.max(150, larg - 150)));
    const alt = raiz.current?.clientHeight ?? 0;
    // Acima do desenho; se não couber, abaixo; sempre dentro da área do gráfico.
    let y = c.y1 - 46 >= 6 ? c.y1 - 46 : c.y2 + 10;
    if (alt > 0) y = Math.min(y, alt - 46);
    y = Math.round(Math.max(y, 6));
    const atual = lojaMini.ler();
    if (!atual || Math.abs(atual.x - x) >= 1 || Math.abs(atual.y - y) >= 1) lojaMini.definir({ x, y });
  }

  /** Empurra o estado dos desenhos para a primitiva (e reposiciona a mini-barra). */
  function redesenharAncorados(mudanca: Partial<EstadoDesenhos> = {}) {
    estadoRef.current = { ...estadoRef.current, ...mudanca };
    ancorados.current?.definir({ ...estadoRef.current, desenhos: desenhosRef.current, selecionado: selecionadoRef.current }, opcoesCena());
    atualizarMini();
  }

  function selecionar(id: string | null) {
    if (selecionadoRef.current === id) return;
    selecionadoRef.current = id;
    lojaSel.definir(id);
    lojaMenu.definir(null);
    aoSelecionarRef.current?.(id);
    redesenharAncorados();
  }

  // Criação do gráfico (uma vez).
  useEffect(() => {
    const el = caixa.current;
    if (!el) return;
    const chart = createChart(el, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: COR.fundo },
        textColor: COR.texto,
        fontFamily: "var(--fonte-mono), ui-monospace, monospace",
        fontSize: 11,
        attributionLogo: true,
        panes: { separatorColor: COR.borda, separatorHoverColor: "#283241", enableResize: true },
      },
      grid: { vertLines: { color: COR.grade }, horzLines: { color: COR.grade } },
      crosshair: {
        mode: modoCursor(imaRef.current) === 3 ? CrosshairMode.MagnetOHLC : CrosshairMode.Normal,
        vertLine: { color: "#3a4556", labelBackgroundColor: "#283241" },
        horzLine: { color: "#3a4556", labelBackgroundColor: "#283241" },
      },
      rightPriceScale: { borderColor: COR.borda },
      timeScale: {
        borderColor: COR.borda,
        timeVisible: !TEMPOS_DIARIOS.includes(tempoRef.current),
        secondsVisible: false,
        rightOffset: 6,
        tickMarkFormatter: (time: Time, tipo: number) => rotuloMarca(time as number, tipo, tempoRef.current),
      },
      localization: { locale: "pt-BR", timeFormatter: (time: Time) => rotuloCursor(time as number, tempoRef.current) },
    });
    const v = chart.addSeries(CandlestickSeries, {
      upColor: COR.alta,
      downColor: COR.baixa,
      borderVisible: false,
      wickUpColor: COR.alta,
      wickDownColor: COR.baixa,
      // Linha e rótulo do último preço são desenhados por nós (cor da barra + contagem até o fechamento).
      lastValueVisible: false,
      priceLineVisible: false,
      priceFormat: formatoPrecoSerie(casas),
    });
    // Volume nos 18% de baixo; as velas ficam acima dele (B9).
    v.priceScale().applyOptions({ scaleMargins: { top: 0.08, bottom: 0.22 } });
    const vol = chart.addSeries(HistogramSeries, {
      priceFormat: formatoVolumeSerie(),
      priceScaleId: "volume",
      lastValueVisible: false,
      priceLineVisible: false,
    });
    vol.priceScale().applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
    const cam = new PrimitivaCamadas();
    v.attachPrimitive(cam);
    camadasPrim.current = cam;
    const vert = new PrimitivaVerticais();
    v.attachPrimitive(vert);
    const anc = new PrimitivaDesenhos(
      (t) => xDoTempo(t),
      (p) => criarFormatadorPreco(casasRef.current)(p),
      (ms) => rotuloCursor(Math.floor(ms / 1000), tempoRef.current),
    );
    v.attachPrimitive(anc);
    verticais.current = vert;
    ancorados.current = anc;
    marcas.current = createSeriesMarkers(v, []);

    const mover = (p: MouseEventParams<Time>) => {
      focoRef.current = p.time === undefined ? null : (p.time as number) * 1000;
      atualizarLegenda();
    };
    const aoMudarFaixa = (r: LogicalRange | null) => {
      if (!r) return;
      const n = serie.candles.length;
      const el2 = raiz.current;
      if (el2) {
        el2.dataset.faixaDe = r.from.toFixed(2);
        el2.dataset.faixaAte = r.to.toFixed(2);
        el2.dataset.largura = String(chart.timeScale().width());
      }
      atualizarMini();
      setTempoReal(!foraDoTempoReal(r, n));
      if (precisaHistorico(r) && buscarRef.current) void carregarAnterior();
    };
    historicoRef.current = new CarregadorHistorico((ate, sinal) => buscarRef.current?.(ate, sinal) ?? Promise.resolve([]));
    chart.subscribeCrosshairMove(mover);
    chart.timeScale().subscribeVisibleLogicalRangeChange(aoMudarFaixa);

    // ---- Interação com os desenhos: ponteiro (mouse e toque) direto no contêiner do gráfico ----
    type Arraste =
      | { modo: "alca"; id: string; alca: number; original: Desenho }
      | { modo: "corpo"; id: string; original: Desenho; inicio: Ancora };
    let arraste: Arraste | null = null;
    let descida: Ponto | null = null;
    el.style.touchAction = "none";
    const ponto = (e: PointerEvent | MouseEvent): Ponto => {
      const r = el.getBoundingClientRect();
      return { x: e.clientX - r.left, y: e.clientY - r.top };
    };
    const ima = (e: { ctrlKey: boolean; metaKey: boolean }) => imaAtivo(imaRef.current, e.ctrlKey || e.metaKey);
    const travar = (travado: boolean) =>
      chart.applyOptions(
        travado
          ? { handleScroll: false, handleScale: false }
          : ferramentaRef.current === "cursor"
            ? { handleScroll: true, handleScale: true }
            : { handleScroll: { mouseWheel: true, pressedMouseMove: false, horzTouchDrag: false, vertTouchDrag: false }, handleScale: true },
      );

    /** Âncora do ponteiro com ímã (Ctrl alterna) e Shift (horizontal em relação à primeira ponta). */
    const ancoraPonteiro = (p: Ponto, e: PointerEvent, origem: Ancora | null): Ancora | null => {
      const a = ancoraEm(p, ima(e));
      return a ? restringirHorizontal(a, origem, e.shiftKey) : null;
    };

    const rascunhoDe = (modo: Exclude<Ferramenta, "cursor">, pontos: Ancora[], atual: Ancora): Desenho | null => {
      const todos = [...pontos, atual];
      while (todos.length < PONTOS[modo]) todos.push(atual);
      return criarDesenho(modo, "rascunho", todos);
    };

    const previa = (p: Ponto, e: PointerEvent, inicio: Ancora | null) => {
      const modo = ferramentaRef.current;
      if (modo === "cursor") return;
      const pontos = inicio && pontosRef.current.length === 0 ? [inicio] : pontosRef.current;
      const a = ancoraPonteiro(p, e, pontos[0] ?? null);
      if (!a) return;
      redesenharAncorados({ rascunho: rascunhoDe(modo, pontos, a), editando: [...pontos, a], medidaEm: "rascunho" });
    };

    const concluir = (modo: Exclude<Ferramenta, "cursor">, pontos: Ancora[]) => {
      pontosRef.current = [];
      lojaPendente.definir(null);
      const d = criarDesenho(modo, novoId(), pontos);
      redesenharAncorados({ rascunho: null, editando: [], medidaEm: null });
      if (!d) return;
      aoCriarRef.current(d);
      aoTerminarRef.current?.();
      selecionar(d.id);
      if (d.tipo === "texto") lojaDialogo.definir(d.id);
    };

    /** Clique (ou toque) no modo desenho: coloca o próximo ponto; no último, conclui. */
    const colocarPonto = (p: Ponto, e: PointerEvent) => {
      const modo = ferramentaRef.current;
      if (modo === "cursor") return;
      const a = ancoraPonteiro(p, e, pontosRef.current[0] ?? null);
      if (!a) return;
      const pontos = [...pontosRef.current, a];
      if (pontos.length < PONTOS[modo]) {
        pontosRef.current = pontos;
        lojaPendente.definir(a);
        redesenharAncorados({ rascunho: rascunhoDe(modo, pontos, a), editando: pontos, medidaEm: "rascunho" });
        return;
      }
      concluir(modo, pontos);
    };

    const aoApertar = (e: PointerEvent) => {
      if (e.pointerType === "mouse" && e.button !== 0) return;
      lojaMenu.definir(null);
      const p = ponto(e);
      if (ferramentaRef.current !== "cursor") {
        descida = p;
        return;
      }
      const atual = cenaDoSelecionado();
      let alvo: Desenho | null = null;
      if (atual?.cena && !atual.d.bloqueado) {
        const i = acharAlca(p, atual.cena.alcas);
        if (i >= 0) {
          arraste = { modo: "alca", id: atual.d.id, alca: i, original: atual.d };
          alvo = atual.d;
        }
      }
      if (!arraste) {
        const d = desenhoEm(p);
        if (!d) {
          selecionar(null);
          return;
        }
        selecionar(d.id);
        const inicio = ancoraEm(p, false);
        if (!d.bloqueado && inicio) arraste = { modo: "corpo", id: d.id, original: d, inicio };
        alvo = d;
      }
      if (arraste && alvo) {
        if (raiz.current) raiz.current.dataset.arraste = arraste.modo;
        emArrasteRef.current = true;
        travar(true);
        e.preventDefault();
        atualizarMini();
      }
    };
    // Com um arraste de desenho armado, o gráfico não pode rolar junto (eventos de mouse e toque).
    const bloquearGrafico = (e: Event) => {
      if (arraste) e.stopPropagation();
    };

    const aoMoverPonteiro = (e: PointerEvent) => {
      const p = ponto(e);
      if (arraste) {
        const { original } = arraste;
        let novo: Desenho;
        if (arraste.modo === "alca") {
          const todas = ancoras(original);
          const nova = ancoraPonteiro(p, e, todas[arraste.alca === 0 ? 1 : arraste.alca - 1] ?? null);
          if (!nova) return;
          novo = comAncora(original, arraste.alca, nova);
          redesenharAncorados({ editando: [nova], medidaEm: original.id });
        } else {
          const a = ancoraEm(p, false);
          if (!a) return;
          novo = moverDesenho(original, a.t - arraste.inicio.t, e.shiftKey ? 0 : a.preco - arraste.inicio.preco);
          redesenharAncorados({ editando: ancoras(novo), medidaEm: original.id });
        }
        desenhosRef.current = desenhosRef.current.map((x) => (x.id === novo.id ? novo : x));
        redesenharAncorados();
        return;
      }
      if (ferramentaRef.current !== "cursor") {
        if (e.pointerType === "mouse" || descida) {
          const dist = descida ? Math.hypot(p.x - descida.x, p.y - descida.y) : 0;
          const inicio = descida && dist >= LIMIAR_ARRASTE ? ancoraEm(descida, ima(e)) : null;
          previa(p, e, inicio);
        }
        return;
      }
      if (e.pointerType !== "mouse" || e.buttons !== 0) return;
      const h = desenhoEm(p)?.id ?? null;
      if (h !== estadoRef.current.hover) redesenharAncorados({ hover: h });
    };

    const aoSoltar = (e: PointerEvent) => {
      if (arraste) {
        const { id, original } = arraste;
        arraste = null;
        emArrasteRef.current = false;
        delete raiz.current?.dataset.arraste;
        travar(false);
        redesenharAncorados({ editando: [], medidaEm: null });
        // Clique sem mover: nada mudou, sem passo de desfazer nem salvamento.
        if (desenhosRef.current.find((x) => x.id === id) !== original) aoMudarRef.current?.(desenhosRef.current);
        return;
      }
      if (descida && ferramentaRef.current !== "cursor") {
        const inicio = descida;
        descida = null;
        const p = ponto(e);
        const modo = ferramentaRef.current;
        if (Math.hypot(p.x - inicio.x, p.y - inicio.y) < LIMIAR_ARRASTE) colocarPonto(inicio, e);
        else if (pontosRef.current.length === 0 && PONTOS[modo] >= 2) {
          // Pressionar, arrastar e soltar também desenha (como no TradingView).
          const a = ancoraPonteiro(inicio, e, null);
          const b = a ? ancoraPonteiro(p, e, a) : null;
          if (a && b) {
            if (PONTOS[modo] === 2) concluir(modo, [a, b]);
            else {
              pontosRef.current = [a, b];
              lojaPendente.definir(b);
              redesenharAncorados({ rascunho: rascunhoDe(modo, [a, b], b), editando: [a, b], medidaEm: "rascunho" });
            }
          }
        }
      }
    };

    const aoCancelar = () => {
      if (arraste) {
        const { id, original } = arraste;
        arraste = null;
        emArrasteRef.current = false;
        travar(false);
        desenhosRef.current = desenhosRef.current.map((x) => (x.id === id ? original : x));
        redesenharAncorados({ editando: [], medidaEm: null });
      }
      descida = null;
    };

    const aoMenu = (e: MouseEvent) => {
      const p = ponto(e);
      const d = ferramentaRef.current === "cursor" ? desenhoEm(p) : null;
      if (!d) return;
      e.preventDefault();
      selecionar(d.id);
      lojaMenu.definir({ x: Math.min(p.x, Math.max(0, el.clientWidth - 200)), y: Math.min(p.y, Math.max(0, el.clientHeight - 170)), id: d.id });
    };
    const aoDuploClique = (e: MouseEvent) => {
      if (ferramentaRef.current !== "cursor") return;
      const d = desenhoEm(ponto(e));
      if (!d) return;
      selecionar(d.id);
      lojaDialogo.definir(d.id);
    };
    el.addEventListener("pointerdown", aoApertar, true);
    el.addEventListener("mousedown", bloquearGrafico, true);
    el.addEventListener("touchstart", bloquearGrafico, true);
    el.addEventListener("contextmenu", aoMenu);
    el.addEventListener("dblclick", aoDuploClique);
    window.addEventListener("pointermove", aoMoverPonteiro);
    window.addEventListener("pointerup", aoSoltar);
    window.addEventListener("pointercancel", aoCancelar);

    grafico.current = chart;
    velas.current = v;
    volume.current = vol;
    const ag = new AgrupadorQuadros<{ canal: string; tick: CandleAoVivo }>((itens) => descarregar(itens));
    agrupador.current = ag;
    return () => {
      periodoGeracao.current += 1;
      ag.descartar();
      agrupador.current = null;
      el.removeEventListener("pointerdown", aoApertar, true);
      el.removeEventListener("mousedown", bloquearGrafico, true);
      el.removeEventListener("touchstart", bloquearGrafico, true);
      el.removeEventListener("contextmenu", aoMenu);
      el.removeEventListener("dblclick", aoDuploClique);
      window.removeEventListener("pointermove", aoMoverPonteiro);
      window.removeEventListener("pointerup", aoSoltar);
      window.removeEventListener("pointercancel", aoCancelar);
      chart.timeScale().unsubscribeVisibleLogicalRangeChange(aoMudarFaixa);
      chart.unsubscribeCrosshairMove(mover);
      chart.remove();
      grafico.current = null;
      velas.current = null;
      volume.current = null;
      camadasPrim.current = null;
      ancorados.current = null;
      verticais.current = null;
      marcas.current = null;
      linhasEntrada.current = [];
      linhaPreco.current = null;
      ind.current = { lista: [] };
      canalEnquadrado.current = null;
      historicoRef.current?.reiniciar();
      historicoRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /** Página anterior do histórico (borda esquerda perto do começo). */
  /** true = entraram barras; false = nada mais antigo; null = ocupado ou descartado. */
  async function carregarAnterior(): Promise<boolean | null> {
    const chart = grafico.current;
    const c = canalRef.current;
    const historico = historicoRef.current;
    if (!chart || !c || !historico || historico.carregando) return null;
    if (historico.acabou) return false;
    const geracao = historico.geracao;
    setCarregandoHistorico(true);
    try {
      const pagina = await historico.anterior(serie.candles[0]?.t);
      if (!pagina || canalRef.current !== c || grafico.current !== chart) return null;
      const faixa = chart.timeScale().getVisibleLogicalRange();
      const inseridas = serie.prefixar(c, pagina);
      if (inseridas === 0) {
        historico.acabou = true; // nada mais antigo que o que já está na tela
        return false;
      }
      recarregarSeries();
      if (faixa) chart.timeScale().setVisibleLogicalRange(deslocarFaixa(faixa, inseridas));
      aposMudanca();
      return true;
    } catch {
      // Falha de rede: a próxima rolagem tenta de novo.
      return null;
    } finally {
      // Requisição descartada (trocou de ativo/tempo): o indicador é da busca atual, não desta.
      if (historico.geracao === geracao) setCarregandoHistorico(false);
    }
  }

  // Séries dos indicadores (recriadas quando a seleção ou a configuração muda).
  useEffect(() => {
    const chart = grafico.current;
    if (!chart) return;
    for (const s of ind.current.lista) chart.removeSeries(s);
    const novo: SeriesIndicadores = { lista: [] };
    const add = <T extends SeriesType>(s: ISeriesApi<T>) => {
      novo.lista.push(s as unknown as ISeriesApi<SeriesType>);
      return s;
    };
    const pf = { priceFormat: formatoPrecoSerie(casas) };
    const cores = config.cores;
    const r = rotulos(config);
    if (indicadores.ema) {
      novo.ema9 = add(chart.addSeries(LineSeries, { color: cores.emaRapida, lineWidth: 1, ...SEM_ROTULO, ...pf, title: r.emaRapida }));
      novo.ema21 = add(chart.addSeries(LineSeries, { color: cores.emaLenta, lineWidth: 1, ...SEM_ROTULO, ...pf, title: r.emaLenta }));
    }
    if (indicadores.bollinger) {
      novo.bbSup = add(chart.addSeries(LineSeries, { color: cores.bollinger, lineWidth: 1, ...SEM_ROTULO, ...pf }));
      novo.bbMedia = add(chart.addSeries(LineSeries, { color: cores.bollinger, lineWidth: 1, lineStyle: LineStyle.Dashed, ...SEM_ROTULO, ...pf }));
      novo.bbInf = add(chart.addSeries(LineSeries, { color: cores.bollinger, lineWidth: 1, ...SEM_ROTULO, ...pf }));
    }
    // VWAP ancorado em 00:00 UTC: só faz sentido em tempos intradiários.
    if (indicadores.vwap && !diario) {
      novo.vwap = add(chart.addSeries(LineSeries, { color: cores.vwap, lineWidth: 1, lineStyle: LineStyle.Dotted, ...SEM_ROTULO, ...pf, title: "VWAP" }));
    }
    let painel = 1;
    if (paineis && indicadores.rsi) {
      const rsi = add(chart.addSeries(LineSeries, { color: cores.rsi, lineWidth: 1, priceLineVisible: false, title: r.rsi }, painel));
      rsi.createPriceLine({ price: 70, color: "#3a4556", lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: false, title: "" });
      rsi.createPriceLine({ price: 30, color: "#3a4556", lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: false, title: "" });
      novo.rsi = rsi;
      painel += 1;
    }
    if (paineis && indicadores.macd) {
      novo.macdHist = add(chart.addSeries(HistogramSeries, { priceLineVisible: false, lastValueVisible: false }, painel));
      novo.macd = add(chart.addSeries(LineSeries, { color: COR.azul, lineWidth: 1, ...SEM_ROTULO, title: r.macd }, painel));
      novo.macdSinal = add(chart.addSeries(LineSeries, { color: COR.ouro, lineWidth: 1, ...SEM_ROTULO }, painel));
      painel += 1;
    }
    const panes = chart.panes();
    for (let i = 1; i < panes.length; i++) panes[i]?.setHeight(110);
    ind.current = novo;
    inc.configurar(config);
    preencherIndicadores(novo, inc, serie.candles.map((k) => paraTempo(k.t)));
    atualizarLegenda();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [indicadores.ema, indicadores.bollinger, indicadores.vwap, indicadores.rsi, indicadores.macd, paineis, diario, config, casas]);

  /** Topo (px, dentro do gráfico) de cada painel de indicador, para posicionar a legenda do painel. */
  function atualizarPaineis() {
    const raizEl = raiz.current;
    const panes = grafico.current?.panes?.() ?? [];
    if (!raizEl) return;
    const topo = raizEl.getBoundingClientRect().top;
    const novo: Record<string, number> = {};
    for (const e of instRef.current.values()) {
      const el = panes[e.painel]?.getHTMLElement?.();
      if (e.painel > 0 && el) novo[e.inst.id] = Math.round(el.getBoundingClientRect().top - topo);
    }
    if (JSON.stringify(novo) !== JSON.stringify(lojaPaineis.ler())) lojaPaineis.definir(novo);
  }

  // Indicadores por instância: uma série por linha; osciladores em painéis próprios (depois dos legados).
  useEffect(() => {
    const chart = grafico.current;
    if (!chart) return;
    for (const e of instRef.current.values()) for (const sr of Object.values(e.series)) chart.removeSeries(sr);
    instRef.current = new Map();
    let painel = 1 + (paineis && indicadores.rsi ? 1 : 0) + (paineis && indicadores.macd ? 1 : 0);
    for (const inst of instancias) {
      if (!visivelNoTempo(inst, tempo, diario)) continue;
      const def = DEF[inst.tipo];
      const proprio = def.painel === "proprio";
      const idx = proprio ? painel++ : 0;
      const e: InstanciaNoGrafico = { inst, motor: new MotorIndicador(inst.tipo, inst.entradas), series: {}, painel: idx };
      for (const saida of def.saidas) {
        const visible = !inst.oculto && (inst.estilo.visiveis[saida.chave] ?? true);
        const cor = inst.estilo.cores[saida.chave] ?? saida.cor;
        const base = { visible, lastValueVisible: false, priceLineVisible: false, crosshairMarkerVisible: false };
        e.series[saida.chave] =
          saida.tipo === "linha"
            ? (chart.addSeries(
                LineSeries,
                {
                  ...base,
                  color: cor,
                  lineWidth: (inst.estilo.espessuras[saida.chave] ?? 1) as 1 | 2 | 3 | 4,
                  lineStyle: ESTILO_LINHA[saida.estilo ?? "solida"],
                  ...(proprio ? {} : { priceFormat: formatoPrecoSerie(casas) }),
                },
                idx,
              ) as unknown as ISeriesApi<SeriesType>)
            : (chart.addSeries(HistogramSeries, { ...base, color: cor }, idx) as unknown as ISeriesApi<SeriesType>);
      }
      const primeira = Object.values(e.series)[0];
      if (proprio && primeira && inst.estilo.niveis) {
        for (const n of inst.estilo.niveis) primeira.createPriceLine({ price: n, color: "#3a4556", lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: false, title: "" });
      }
      instRef.current.set(inst.id, e);
    }
    preencherInstancias();
    const panes = chart.panes?.() ?? [];
    for (const e of instRef.current.values()) {
      const estado = estadoPainel[e.inst.id];
      if (e.painel > 0) panes[e.painel]?.setHeight(estado === "max" ? ALTURA_MAXIMIZADA : estado === "min" ? ALTURA_MINIMIZADA : ALTURA_PAINEL);
    }
    requestAnimationFrame(atualizarPaineis);
    atualizarLegenda();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [instancias, tempo, diario, casas, paineis, indicadores.rsi, indicadores.macd, estadoPainel]);

  // O divisor entre painéis é arrastável: reposiciona as legendas depois do arraste e ao redimensionar.
  useEffect(() => {
    const el = caixa.current;
    if (!el) return;
    const ro = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(() => atualizarPaineis());
    ro?.observe(el);
    window.addEventListener("pointerup", atualizarPaineis);
    return () => {
      ro?.disconnect();
      window.removeEventListener("pointerup", atualizarPaineis);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Formato de preço do ativo (B2) e eixo de tempo do tempo gráfico (B7).
  useEffect(() => {
    velas.current?.applyOptions({ priceFormat: formatoPrecoSerie(casas) });
    aposMudanca();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [casas]);
  useEffect(() => {
    grafico.current?.applyOptions({ timeScale: { timeVisible: !diario } });
  }, [diario]);
  useEffect(() => {
    grafico.current?.applyOptions({ crosshair: { mode: ima ? CrosshairMode.MagnetOHLC : CrosshairMode.Normal } });
  }, [ima]);

  // Histórico (REST): carga completa. Também roda após reconectar (o Terminal recarrega o REST).
  useEffect(() => {
    const chart = grafico.current;
    if (!chart || !velas.current || !canal) return;
    if (serie.canal !== canal) historicoRef.current?.reiniciar();
    serie.carregar(canal, candles);
    recarregarSeries();
    // Enquadramento na primeira carga com barras de cada série (B1): espaçamento fixo, última barra à direita.
    if (canalEnquadrado.current !== canal && serie.candles.length > 0) {
      const largura = chart.timeScale().width() || caixa.current?.clientWidth || 800;
      const f = faixaInicial(serie.candles.length, largura);
      if (f) chart.timeScale().setVisibleLogicalRange(f);
      canalEnquadrado.current = canal;
    }
    focoRef.current = null;
    aposMudanca();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [candles, canal, tempo]);

  // Ticks ao vivo: enfileirados e aplicados uma vez por quadro (sem re-render do React).
  useCanal(canal, (tick, origem) => agrupador.current?.enfileirar({ canal: origem, tick }));
  // Ao trocar de canal (cancelar a assinatura), o que ficou guardado dele é descartado.
  useEffect(() => {
    if (!canal) return;
    return () => serie.descartarEspera(canal);
  }, [canal, serie]);

  // Contagem até o fechamento no rótulo do preço.
  useEffect(() => {
    const id = setInterval(() => atualizarRotuloPreco(), 1000);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useImperativeHandle(ref, () => ({
    capturar: () => grafico.current?.takeScreenshot() ?? null,
    periodo: (p: Periodo, tempoAlvo?: TempoGrafico) => {
      const alvo = tempoAlvo ?? tempoRef.current;
      const minha = ++periodoGeracao.current;
      const simbolo0 = canalRef.current?.split(":")[1];
      let viuAlvo = false;
      return executarPeriodo(p, {
        esperar: (ms) => new Promise((r) => setTimeout(r, ms)),
        serieAlvoPronta: () => {
          const pronta = tempoRef.current === alvo && serie.candles.length > 0 && !!serie.canal?.endsWith(`:${alvo}`) && serie.canal.split(":")[1] === simbolo0;
          if (pronta) viuAlvo = true;
          return pronta;
        },
        // Outro preset, desmontagem, ativo diferente ou tempo trocado depois de chegar ao alvo.
        cancelado: () =>
          periodoGeracao.current !== minha ||
          !grafico.current ||
          (canalRef.current !== null && canalRef.current.split(":")[1] !== simbolo0) ||
          (viuAlvo && tempoRef.current !== alvo),
        tempos: () => serie.candles.map((k) => k.t),
        carregarAnterior,
        aplicar: (f) => {
          const chart = grafico.current;
          if (!chart) return;
          if (!f) chart.timeScale().fitContent();
          else chart.timeScale().setVisibleLogicalRange({ from: f.from, to: f.to } as LogicalRange);
        },
      });
    },
  }));

  // Camadas da análise (dados, liga/desliga e tempo gráfico atual).
  useEffect(() => {
    const barrasNum = serie.candles.map((k) => ({ h: numero(k.h), l: numero(k.l), c: numero(k.c) }));
    camadasPrim.current?.definir(camadas, visibilidadeCamadas, tempo, coresCamadas(tema), {
      atr: atrSimples(barrasNum),
      fechamentos: serie.candles.map((k) => ({ t: k.t, c: numero(k.c) })),
      duracaoBarra: duracaoTempo(tempo),
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [camadas, visibilidadeCamadas, tempo, tema, candles]);

  // Tema (claro/escuro), tipo de vela e escala de preço.
  useEffect(() => {
    const chart = grafico.current;
    const v = velas.current;
    if (!chart || !v) return;
    const c = coresDoTema(tema);
    chart.applyOptions({
      layout: { background: { type: ColorType.Solid, color: c.fundo }, textColor: c.texto, panes: { separatorColor: c.borda, separatorHoverColor: c.borda, enableResize: true } },
      grid: { vertLines: { color: c.grade }, horzLines: { color: c.grade } },
      crosshair: { vertLine: { color: c.cursor, labelBackgroundColor: c.borda }, horzLine: { color: c.cursor, labelBackgroundColor: c.borda } },
      rightPriceScale: { borderColor: c.borda, mode: porcentagem ? MODO_PORCENTAGEM : log ? MODO_LOG : MODO_NORMAL },
      timeScale: { borderColor: c.borda },
    });
    const vazada = tipo === "vazadas";
    v.applyOptions({
      upColor: vazada ? "rgba(0, 0, 0, 0)" : c.alta,
      downColor: c.baixa,
      borderVisible: vazada,
      borderUpColor: c.alta,
      borderDownColor: c.baixa,
      wickUpColor: c.alta,
      wickDownColor: c.baixa,
    });
  }, [tema, tipo, log, porcentagem]);

  /** Redesenha os desenhos a partir de `desenhosRef` (a primitiva desenha todos os tipos). */
  function aplicarDesenhosNoGrafico() {
    redesenharAncorados();
  }

  useEffect(() => {
    // Durante um arraste a lista local manda (um eco do servidor não pode desfazer o movimento em curso).
    if (emArrasteRef.current) return;
    desenhosRef.current = desenhos;
    if (selecionadoRef.current && !desenhos.some((d) => d.id === selecionadoRef.current)) {
      selecionadoRef.current = null;
      lojaSel.definir(null);
      aoSelecionarRef.current?.(null);
    }
    aplicarDesenhosNoGrafico();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [desenhos, casas, tempo]);

  // Seleção vinda de fora (árvore de objetos).
  useEffect(() => {
    if (selecionadoExterno === undefined || selecionadoExterno === selecionadoRef.current) return;
    selecionadoRef.current = selecionadoExterno;
    lojaSel.definir(selecionadoExterno);
    aplicarDesenhosNoGrafico();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selecionadoExterno]);

  // Trocar de ferramenta descarta o desenho pela metade; no modo desenho o gráfico não rola com o arraste.
  useEffect(() => {
    pontosRef.current = [];
    lojaPendente.definir(null);
    grafico.current?.applyOptions(
      ferramenta === "cursor"
        ? { handleScroll: true, handleScale: true }
        : { handleScroll: { mouseWheel: true, pressedMouseMove: false, horzTouchDrag: false, vertTouchDrag: false }, handleScale: true },
    );
    redesenharAncorados({ rascunho: null, editando: [], medidaEm: null });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ferramenta]);

  // Delete/Backspace apaga o desenho selecionado (se não estiver bloqueado); Esc cancela o que está em curso.
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      const alvo = e.target as HTMLElement | null;
      if (alvo && (alvo.tagName === "INPUT" || alvo.tagName === "TEXTAREA" || alvo.tagName === "SELECT" || alvo.isContentEditable)) return;
      if (e.key === "Escape") {
        lojaMenu.definir(null);
        if (pontosRef.current.length > 0 || estadoRef.current.rascunho) {
          pontosRef.current = [];
          lojaPendente.definir(null);
          redesenharAncorados({ rascunho: null, editando: [], medidaEm: null });
        } else selecionar(null);
      } else if ((e.key === "Delete" || e.key === "Backspace") && selecionadoRef.current) {
        const id = selecionadoRef.current;
        const d = desenhosRef.current.find((x) => x.id === id);
        if (!d || d.bloqueado) return;
        e.preventDefault();
        selecionar(null);
        aoMudarRef.current?.(desenhosRef.current.filter((x) => x.id !== id));
      }
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /** Ações do desenho (mini-barra, menu de contexto e diálogo): cada uma é um passo de desfazer. */
  const acoesDesenho: AcoesDesenho = {
    estilo: (id, parcial) => aoMudarRef.current?.(desenhosRef.current.map((d) => (d.id === id ? aplicarEstilo(d, parcial) : d))),
    alternarBloqueio: (id) => aoMudarRef.current?.(desenhosRef.current.map((d) => (d.id === id ? { ...d, bloqueado: !d.bloqueado } : d))),
    alternarOculto: (id) => {
      aoMudarRef.current?.(desenhosRef.current.map((d) => (d.id === id ? { ...d, oculto: !d.oculto } : d)));
    },
    clonar: (id) => {
      const d = desenhosRef.current.find((x) => x.id === id);
      if (!d) return;
      const ref = ancoras(d)[0]?.preco ?? (d.tipo === "linha" ? d.preco : d.tipo === "zona" ? d.de : 0);
      const copia = clonarDesenho(d, novoId(), 2 * duracaoTempo(tempoRef.current), ref * 0.002);
      aoMudarRef.current?.([...desenhosRef.current, copia]);
      selecionar(copia.id);
    },
    remover: (id) => {
      selecionar(null);
      aoMudarRef.current?.(desenhosRef.current.filter((d) => d.id !== id));
    },
    configurar: (id) => lojaDialogo.definir(id),
  };

  // Sinais: marcadores (entrada e resultado), linha da entrada e vertical do vencimento.
  useEffect(() => {
    const v = velas.current;
    if (!v) return;
    const cores = { alta: COR.alta, baixa: COR.baixa, neutro: COR.texto, ouro: COR.ouro } as const;
    const m = marcacoes ?? SEM_MARCACOES;
    marcacoesRef.current = m;
    marcas.current?.setMarkers(
      m.marcadores.map((x) => ({
        time: x.time as UTCTimestamp,
        position: "atPriceMiddle" as const,
        price: x.preco,
        shape: x.forma,
        color: cores[x.cor],
        text: x.texto,
      })),
    );
    for (const l of linhasEntrada.current) v.removePriceLine(l);
    linhasEntrada.current = m.linhasEntrada.map((l) =>
      v.createPriceLine({ price: l.preco, color: cores[l.cor], lineWidth: 1, lineStyle: LineStyle.Solid, axisLabelVisible: true, title: l.titulo }),
    );
    desenharVerticais();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [marcacoes]);

  function faixaAtual(): Faixa | null {
    return grafico.current?.timeScale().getVisibleLogicalRange() ?? null;
  }

  function zoom(fator: number) {
    const f = faixaAtual();
    if (f) grafico.current?.timeScale().setVisibleLogicalRange(zoomFaixa(f, fator));
  }

  function irParaTempoReal() {
    const f = faixaAtual();
    if (f) grafico.current?.timeScale().setVisibleLogicalRange(faixaTempoReal(f, serie.candles.length));
  }

  function redefinir() {
    const chart = grafico.current;
    if (!chart) return;
    const f = faixaInicial(serie.candles.length, chart.timeScale().width() || 800);
    if (f) chart.timeScale().setVisibleLogicalRange(f);
  }

  const valoresIndicadores: ValorIndicador[] = [];
  if (legenda.indice !== null && legenda.indice >= 0) {
    const p = inc.ponto(legenda.indice);
    const r = rotulos(config);
    if (indicadores.ema) {
      valoresIndicadores.push({ rotulo: r.emaRapida, cor: config.cores.emaRapida, valor: p.ema9 });
      valoresIndicadores.push({ rotulo: r.emaLenta, cor: config.cores.emaLenta, valor: p.ema21 });
    }
    if (indicadores.bollinger) valoresIndicadores.push({ rotulo: r.bollinger, cor: config.cores.bollinger, valor: p.bbMedia });
    if (indicadores.vwap && !diario) valoresIndicadores.push({ rotulo: "VWAP", cor: config.cores.vwap, valor: p.vwap });
  }

  const selecionado = desenhos.find((d) => d.id === selId) ?? null;
  const desenhoDoMenu = menu ? (desenhos.find((d) => d.id === menu.id) ?? null) : null;
  const desenhoDoDialogo = dialogoId ? (desenhos.find((d) => d.id === dialogoId) ?? null) : null;
  const alterarInst = (fn: (l: InstanciaIndicador[]) => InstanciaIndicador[]) => aoMudarInstRef.current?.(fn(instanciasRef.current));
  const acoesLegenda: AcoesLegenda = {
    alternarOculto: (id) => alterarInst((l) => l.map((x) => (x.id === id ? { ...x, oculto: !x.oculto } : x))),
    configurar: (id) => lojaCfgInd.definir(id),
    remover: (id) => alterarInst((l) => l.filter((x) => x.id !== id)),
    mover: (id, delta) => alterarInst((l) => moverPainel(l, id, delta)),
    alternarMaximizar: (id) => setEstadoPainel((s) => (s[id] === "max" ? {} : { [id]: "max" })),
    alternarMinimizar: (id) => setEstadoPainel((s) => (s[id] === "min" ? {} : { ...s, [id]: "min" })),
  };
  const linhasLegenda: (LinhaLegenda & { painel: number })[] = instancias
    .filter((i) => visivelNoTempo(i, tempo, diario))
    .map((inst) => {
      const e = instRef.current.get(inst.id);
      const proprio = DEF[inst.tipo].painel === "proprio";
      const p = e && legenda.indice !== null && legenda.indice >= 0 ? e.motor.ponto(legenda.indice) : {};
      const numeros = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 });
      return {
        inst,
        painel: proprio ? 1 : 0,
        valores: DEF[inst.tipo].saidas
          .filter((s) => inst.estilo.visiveis[s.chave] ?? true)
          .map((s) => ({ chave: s.chave, cor: inst.estilo.cores[s.chave] ?? s.cor, texto: p[s.chave] == null ? "—" : proprio ? numeros.format(p[s.chave]!) : formatar(p[s.chave]!) })),
      };
    });
  const instCfg = cfgIndId ? (instancias.find((i) => i.id === cfgIndId) ?? null) : null;
  const botao = "h-7 rounded border border-borda bg-painel/90 text-suave hover:text-texto";
  return (
    <div ref={raiz} data-testid="grafico" data-tempo={tempo} className="relative flex min-h-[340px] flex-1 flex-col">
      <div className="pointer-events-none absolute top-2 left-3 z-10 flex flex-col gap-1">
        <LegendaGrafico resumo={legenda.resumo} formatar={formatar} indicadores={valoresIndicadores} />
        {linhasLegenda
          .filter((l) => l.painel === 0)
          .map((l) => (
            <LinhaIndicador key={l.inst.id} linha={l} acoes={acoesLegenda} />
          ))}
        {pendente !== null && (
          <span className="w-fit rounded bg-ouro/15 px-1.5 py-0.5 text-[11px] text-ouro">
            Ponto em {formatar(pendente.preco)}: clique no próximo (Esc cancela; Shift = horizontal; Ctrl alterna o ímã)
          </span>
        )}
        {carregandoHistorico && (
          <span role="status" className="w-fit text-[11px] text-apagado">
            Carregando histórico…
          </span>
        )}
      </div>
      <div className="absolute right-16 bottom-8 z-10 flex gap-1">
        {!tempoReal && (
          <button type="button" onClick={irParaTempoReal} aria-label="Ir para o tempo real" title="Ir para o tempo real" className={`${botao} px-2 text-[12px]`}>
            »
          </button>
        )}
        <button type="button" onClick={() => zoom(0.7)} aria-label="Aproximar" className={`${botao} size-7 text-sm`}>
          +
        </button>
        <button type="button" onClick={() => zoom(1.4)} aria-label="Afastar" className={`${botao} size-7 text-sm`}>
          −
        </button>
        <button type="button" onClick={redefinir} aria-label="Redefinir enquadramento" className={`${botao} px-2 text-[11px]`}>
          Redefinir
        </button>
      </div>
      {linhasLegenda
        .filter((l) => l.painel === 1 && topoPaineis[l.inst.id] !== undefined)
        .map((l) => (
          <div key={l.inst.id} className="pointer-events-none absolute left-3 z-10" style={{ top: topoPaineis[l.inst.id]! + 4 }}>
            <LinhaIndicador linha={l} acoes={acoesLegenda} painel maximizado={estadoPainel[l.inst.id] === "max"} minimizado={estadoPainel[l.inst.id] === "min"} />
          </div>
        ))}
      {instCfg && (
        <ConfigInstancia
          key={instCfg.id}
          inst={instCfg}
          aoSalvar={(novo) => alterarInst((l) => l.map((x) => (x.id === novo.id ? novo : x)))}
          aoFechar={() => lojaCfgInd.definir(null)}
        />
      )}
      {selecionado && posMini && !menu && <MiniBarraDesenho key={selecionado.id} d={selecionado} x={posMini.x} y={posMini.y} acoes={acoesDesenho} />}
      {menu && desenhoDoMenu && (
        <MenuContextoDesenho d={desenhoDoMenu} x={menu.x} y={menu.y} acoes={acoesDesenho} aoFechar={() => lojaMenu.definir(null)} />
      )}
      {dialogoId && desenhoDoDialogo && (
        <DialogoDesenho
          key={desenhoDoDialogo.id}
          d={desenhoDoDialogo}
          aoSalvar={(novo) => aoMudarRef.current?.(desenhosRef.current.map((d) => (d.id === novo.id ? novo : d)))}
          aoFechar={() => lojaDialogo.definir(null)}
        />
      )}
      <div
        ref={caixa}
        role="img"
        aria-label={rotulo}
        className={`min-h-0 flex-1 ${ferramenta === "cursor" ? "" : "cursor-crosshair"}`}
      />
    </div>
  );
}
