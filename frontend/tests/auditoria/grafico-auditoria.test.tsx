// Auditoria do terminal: reproduções dos problemas do gráfico (docs/auditoria/2026-12-01-terminal-pro.md),
// agora corrigidos na fase 2 (eram `it.fails` na fase 1).
//
// O Lightweight Charts é substituído por um falso que só registra as chamadas (o canvas não roda no jsdom).
import { act, render } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { Grafico } from "@/components/terminal/Grafico";
import type { Candle, IndicadoresGrafico, TempoGrafico } from "@/lib/api/tipos";

vi.mock("next/navigation", async () => {
  const { roteador } = await import("../apoio/navegacao");
  return { useRouter: () => roteador, usePathname: () => "/terminal" };
});

type Opcoes = Record<string, unknown> & {
  localization?: { priceFormatter?: (p: number) => string };
  timeScale?: { timeVisible?: boolean };
  priceFormat?: { type?: string; formatter?: (p: number) => string };
};

const registro = vi.hoisted(() => ({
  opcoesGrafico: [] as unknown[],
  opcoesAplicadas: [] as unknown[],
  opcoesSeries: [] as unknown[],
  faixas: [] as unknown[],
  assinaturasFaixa: 0,
  aoMudarFaixa: null as null | ((r: { from: number; to: number }) => void),
  dadosVelas: [] as unknown[][],
}));

vi.mock("lightweight-charts", () => {
  const serie = (opcoes: unknown) => {
    registro.opcoesSeries.push(opcoes);
    const ehVelas = registro.opcoesSeries.length === 1;
    return {
      setData: vi.fn((d: unknown[]) => void (ehVelas && registro.dadosVelas.push(d))),
      update: vi.fn(),
      applyOptions: vi.fn(),
      createPriceLine: vi.fn(() => ({ applyOptions: vi.fn() })),
      removePriceLine: vi.fn(),
      priceScale: () => ({ applyOptions: vi.fn() }),
      attachPrimitive: vi.fn(),
      coordinateToPrice: vi.fn(() => null),
      priceToCoordinate: vi.fn(() => null),
      priceFormatter: () => ({ format: (p: number) => String(p) }),
    };
  };
  const timeScale = {
    setVisibleLogicalRange: vi.fn((r: unknown) => void registro.faixas.push(r)),
    getVisibleLogicalRange: vi.fn(() => ({ from: 10, to: 110 })),
    fitContent: vi.fn(),
    scrollToRealTime: vi.fn(),
    width: () => 800,
    logicalToCoordinate: vi.fn(() => null),
    coordinateToLogical: vi.fn(() => null),
    applyOptions: vi.fn((o: unknown) => void registro.opcoesAplicadas.push({ timeScale: o })),
    subscribeVisibleLogicalRangeChange: vi.fn((fn: (r: { from: number; to: number }) => void) => {
      registro.assinaturasFaixa += 1;
      registro.aoMudarFaixa = fn;
    }),
    unsubscribeVisibleLogicalRangeChange: vi.fn(),
  };
  return {
    CandlestickSeries: "Candlestick",
    HistogramSeries: "Histogram",
    LineSeries: "Line",
    ColorType: { Solid: "solid" },
    CrosshairMode: { Normal: 0, Magnet: 1, Hidden: 2, MagnetOHLC: 3 },
    createSeriesMarkers: vi.fn(() => ({ setMarkers: vi.fn() })),
    LineStyle: { Solid: 0, Dotted: 1, Dashed: 2 },
    createChart: vi.fn((_el: unknown, opcoes: unknown) => {
      registro.opcoesGrafico.push(opcoes);
      return {
        addSeries: vi.fn((_tipo: unknown, o: unknown) => serie(o)),
        removeSeries: vi.fn(),
        timeScale: () => timeScale,
        applyOptions: vi.fn((o: unknown) => void registro.opcoesAplicadas.push(o)),
        subscribeClick: vi.fn(),
        unsubscribeClick: vi.fn(),
        subscribeCrosshairMove: vi.fn(),
        unsubscribeCrosshairMove: vi.fn(),
        remove: vi.fn(),
        panes: () => [],
      };
    }),
  };
});

const INDICADORES: IndicadoresGrafico = { ema: false, bollinger: false, vwap: false, rsi: false, macd: false };
const QUINZE = 15 * 60_000;
const T0 = Date.parse("2026-11-23T00:00:00Z");

function velas(n: number, passo = QUINZE): Candle[] {
  return Array.from({ length: n }, (_, i) => ({ t: T0 + i * passo, o: "60000", h: "60100", l: "59900", c: "60620.54", v: "1" }));
}

function grafico(candles: Candle[], tempo: TempoGrafico = "15m", buscarHistorico?: (ate: number) => Promise<Candle[]>) {
  return (
    <Grafico
      buscarHistorico={buscarHistorico}
      candles={candles}
      canal={`candles:BTCUSDT:${tempo}`}
      tempo={tempo}
      indicadores={INDICADORES}
      paineis={false}
      desenhos={[]}
      ferramenta="cursor"
      aoCriarDesenho={() => {}}
      rotulo="teste"
    />
  );
}

beforeEach(() => {
  registro.opcoesGrafico.length = 0;
  registro.opcoesAplicadas.length = 0;
  registro.opcoesSeries.length = 0;
  registro.faixas.length = 0;
  registro.assinaturasFaixa = 0;
  registro.aoMudarFaixa = null;
  registro.dadosVelas.length = 0;
});

describe("Auditoria do gráfico (corrigidos)", () => {
  it("controle: com o histórico já na primeira renderização, a faixa inicial é aplicada (8 px por barra)", () => {
    render(grafico(velas(500)));
    expect(registro.faixas).toEqual([{ from: 405, to: 505 }]);
  });

  // B1 — Grafico.tsx:421-425: `canalCarregado` é gravado mesmo com 0 barras. O useDados sempre começa sem
  // dados para uma chave nova (troca de ativo/tempo, primeira carga), então a faixa inicial nunca é aplicada
  // e o zoom/deslocamento do tempo gráfico anterior (ou o padrão da lib) fica valendo.
  it("B1: aplica a faixa inicial quando o REST chega depois da renderização vazia (troca de tempo)", () => {
    const { rerender } = render(grafico([]));
    rerender(grafico(velas(500)));
    expect(registro.faixas.length).toBeGreaterThan(0);
  });

  // B2 — Grafico.tsx:288 só define `locale`; sem `priceFormatter`/`priceFormat` custom o eixo usa o
  // formatador padrão da lib (ponto decimal, sem milhar): "60620.54" contra "60.620,54" no cabeçalho.
  it("B2: eixo de preço no formato pt-BR do cabeçalho (60.620,54)", () => {
    render(grafico(velas(10)));
    const opcoes = registro.opcoesGrafico[0] as Opcoes;
    const velasOpcoes = registro.opcoesSeries[0] as Opcoes;
    const formatar = opcoes.localization?.priceFormatter ?? velasOpcoes.priceFormat?.formatter;
    expect(formatar?.(60620.54)).toBe("60.620,54");
  });

  // B6 — só 500 barras (Terminal.tsx:21) e nenhuma carga ao rolar para a esquerda: o `ate` do REST existe
  // mas não é usado. Afastar o zoom mostra espaço vazio à esquerda em vez de mais histórico.
  it("B6: carrega histórico mais antigo ao rolar (assina a faixa lógica visível)", () => {
    render(grafico(velas(500)));
    expect(registro.assinaturasFaixa).toBeGreaterThan(0);
  });

  it("B6: borda esquerda perto do começo pede a página anterior (ate = primeira barra) e mantém a janela", async () => {
    const antigas = velas(1000).map((k) => ({ ...k, t: k.t - 1000 * QUINZE }));
    const buscar = vi.fn(async () => antigas);
    render(grafico(velas(500), "15m", buscar));
    registro.faixas.length = 0;
    await act(async () => registro.aoMudarFaixa?.({ from: 10, to: 110 }));
    expect(buscar).toHaveBeenCalledWith(T0, expect.anything());
    expect(registro.dadosVelas.at(-1)).toHaveLength(1500);
    expect(registro.faixas.at(-1)).toEqual({ from: 1010, to: 1110 });
  });

  // B7 — Grafico.tsx:287: `timeVisible: true` fixo; em 1d/1w o cursor mostra "00:00" como a hora da barra.
  it("B7: 1d e 1w sem hora no eixo de tempo", () => {
    render(grafico(velas(30, 86_400_000), "1d"));
    const todas = [...registro.opcoesGrafico, ...registro.opcoesAplicadas] as Opcoes[];
    const ultima = todas.map((o) => o.timeScale?.timeVisible).filter((v) => v !== undefined).at(-1);
    expect(ultima).toBe(false);
  });
});
