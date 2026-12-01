// Auditoria do terminal (fase 1): reproduções dos problemas do gráfico (docs/auditoria/2026-12-01-terminal-pro.md).
//
// O Lightweight Charts é substituído por um falso que só registra as chamadas (o canvas não roda no jsdom).
// Os casos com `it.fails` reproduzem um bug aberto: passam enquanto o bug existir. Quando a correção entrar,
// o caso passa a falhar no CI — aí é só trocar `it.fails` por `it`.
import { render } from "@testing-library/react";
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
}));

vi.mock("lightweight-charts", () => {
  const serie = (opcoes: unknown) => {
    registro.opcoesSeries.push(opcoes);
    return {
      setData: vi.fn(),
      update: vi.fn(),
      applyOptions: vi.fn(),
      createPriceLine: vi.fn(() => ({ applyOptions: vi.fn() })),
      removePriceLine: vi.fn(),
      priceScale: () => ({ applyOptions: vi.fn() }),
      attachPrimitive: vi.fn(),
      coordinateToPrice: vi.fn(() => null),
    };
  };
  const timeScale = {
    setVisibleLogicalRange: vi.fn((r: unknown) => void registro.faixas.push(r)),
    getVisibleLogicalRange: vi.fn(() => null),
    fitContent: vi.fn(),
    scrollToRealTime: vi.fn(),
    applyOptions: vi.fn((o: unknown) => void registro.opcoesAplicadas.push({ timeScale: o })),
    subscribeVisibleLogicalRangeChange: vi.fn(() => void (registro.assinaturasFaixa += 1)),
    unsubscribeVisibleLogicalRangeChange: vi.fn(),
  };
  return {
    CandlestickSeries: "Candlestick",
    HistogramSeries: "Histogram",
    LineSeries: "Line",
    ColorType: { Solid: "solid" },
    CrosshairMode: { Normal: 0, Magnet: 1 },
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

function grafico(candles: Candle[], tempo: TempoGrafico = "15m") {
  return (
    <Grafico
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
});

describe("Auditoria do gráfico (reproduções)", () => {
  it("controle: com o histórico já na primeira renderização, a faixa inicial é aplicada", () => {
    render(grafico(velas(500)));
    expect(registro.faixas).toEqual([{ from: 360, to: 504 }]);
  });

  // B1 — Grafico.tsx:421-425: `canalCarregado` é gravado mesmo com 0 barras. O useDados sempre começa sem
  // dados para uma chave nova (troca de ativo/tempo, primeira carga), então a faixa inicial nunca é aplicada
  // e o zoom/deslocamento do tempo gráfico anterior (ou o padrão da lib) fica valendo.
  it.fails("B1: aplica a faixa inicial quando o REST chega depois da renderização vazia (troca de tempo)", () => {
    const { rerender } = render(grafico([]));
    rerender(grafico(velas(500)));
    expect(registro.faixas.length).toBeGreaterThan(0);
  });

  // B2 — Grafico.tsx:288 só define `locale`; sem `priceFormatter`/`priceFormat` custom o eixo usa o
  // formatador padrão da lib (ponto decimal, sem milhar): "60620.54" contra "60.620,54" no cabeçalho.
  it.fails("B2: eixo de preço no formato pt-BR do cabeçalho (60.620,54)", () => {
    render(grafico(velas(10)));
    const opcoes = registro.opcoesGrafico[0] as Opcoes;
    const velasOpcoes = registro.opcoesSeries[0] as Opcoes;
    const formatar = opcoes.localization?.priceFormatter ?? velasOpcoes.priceFormat?.formatter;
    expect(formatar?.(60620.54)).toBe("60.620,54");
  });

  // B6 — só 500 barras (Terminal.tsx:21) e nenhuma carga ao rolar para a esquerda: o `ate` do REST existe
  // mas não é usado. Afastar o zoom mostra espaço vazio à esquerda em vez de mais histórico.
  it.fails("B6: carrega histórico mais antigo ao rolar (assina a faixa lógica visível)", () => {
    render(grafico(velas(500)));
    expect(registro.assinaturasFaixa).toBeGreaterThan(0);
  });

  // B7 — Grafico.tsx:287: `timeVisible: true` fixo; em 1d/1w o cursor mostra "00:00" como a hora da barra.
  it.fails("B7: 1d e 1w sem hora no eixo de tempo", () => {
    render(grafico(velas(30, 86_400_000), "1d"));
    const todas = [...registro.opcoesGrafico, ...registro.opcoesAplicadas] as Opcoes[];
    const ultima = todas.map((o) => o.timeScale?.timeVisible).filter((v) => v !== undefined).at(-1);
    expect(ultima).toBe(false);
  });
});
