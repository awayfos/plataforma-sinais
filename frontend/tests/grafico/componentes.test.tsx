import { act, render, renderHook, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ConfigIndicadoresDialogo } from "@/components/terminal/ConfigIndicadores";
import { Estatisticas24h, Variacao24h } from "@/components/terminal/Estatisticas24h";
import { LegendaGrafico } from "@/components/terminal/LegendaGrafico";
import { filtrarAtivos, ListaObservacao } from "@/components/terminal/ListaObservacao";
import type { Ativo, Ticker24h } from "@/lib/api/tipos";
import { CacheLRU, useDadosEmCache } from "@/lib/grafico/cacheSeries";
import { CONFIG_PADRAO } from "@/lib/grafico/configIndicadores";
import { criarFormatadorPreco } from "@/lib/grafico/formatoPreco";
import { resumoLegenda } from "@/lib/grafico/legenda";
import { lerTicker, publicarTicker, redefinirTickers } from "@/lib/grafico/tickers";

const ticker = (p: Partial<Ticker24h> = {}): Ticker24h => ({
  simbolo: "BTCUSDT",
  t: 1,
  preco: "60620.54",
  abertura: "59000",
  maxima: "61500",
  minima: "58750",
  volume: "12345.678",
  variacao: "1620.54",
  variacao_pct: "2.75",
  ...p,
});

const ativos: Ativo[] = [
  { simbolo: "BTCUSDT", nome: "Bitcoin", classe: "cripto", aberto: true },
  { simbolo: "ETHUSDT", nome: "Ethereum", classe: "cripto", aberto: true },
  { simbolo: "SOLUSDT", nome: "Solana", classe: "cripto", aberto: false },
];

beforeEach(() => redefinirTickers());

describe("legenda do gráfico", () => {
  it("mostra OHLC, variação, volume e indicadores em pt-BR", () => {
    const r = resumoLegenda(
      { t: 2, o: "60000", h: "61500", l: "58750", c: "60620.54", v: "1234.5" },
      { t: 1, o: "1", h: "1", l: "1", c: "60000", v: "1" },
    );
    render(<LegendaGrafico resumo={r} formatar={criarFormatadorPreco(2)} indicadores={[{ rotulo: "EMA 9", cor: "#d6ad5c", valor: 60500 }]} />);
    expect(screen.getByTestId("ultimo-fechamento")).toHaveTextContent("60.620,54");
    expect(screen.getByTestId("legenda-variacao")).toHaveTextContent("+620,54 (+1,03%)");
    expect(screen.getByTestId("legenda-volume")).toHaveTextContent(/1,23\smil/);
    expect(screen.getByText("EMA 9")).toBeInTheDocument();
    expect(screen.getByText("60.500,00")).toBeInTheDocument();
  });

  it("sem barra mostra traços e barra parcial é sinalizada", () => {
    const { rerender } = render(<LegendaGrafico resumo={null} formatar={criarFormatadorPreco(2)} />);
    expect(screen.getByTestId("ultimo-fechamento")).toHaveTextContent("—");
    rerender(
      <LegendaGrafico
        resumo={resumoLegenda({ t: 1, o: "2", h: "2", l: "1", c: "1", v: "1", parcial: true })}
        formatar={criarFormatadorPreco(2)}
      />,
    );
    expect(screen.getByText("parcial")).toBeInTheDocument();
    expect(screen.getByTestId("legenda-variacao")).toHaveTextContent("−1,00");
  });
});

describe("estatísticas de 24 h", () => {
  it("o mais novo vence (REST atrasado não sobrescreve o canal)", () => {
    publicarTicker(ticker({ t: 10, preco: "2" }));
    publicarTicker(ticker({ t: 5, preco: "1" }));
    expect(lerTicker("BTCUSDT")?.preco).toBe("2");
  });

  it("barra com variação, máxima, mínima e volume", () => {
    render(<Estatisticas24h simbolo="BTCUSDT" base="BTC" />);
    expect(screen.getByTestId("ticker-maxima")).toHaveTextContent("—");
    act(() => publicarTicker(ticker()));
    expect(screen.getByTestId("ticker-variacao")).toHaveTextContent("+1.620,54 +2,75%");
    expect(screen.getByTestId("ticker-maxima")).toHaveTextContent("61.500,00");
    expect(screen.getByTestId("ticker-minima")).toHaveTextContent("58.750,00");
    expect(screen.getByTestId("ticker-volume")).toHaveTextContent(/12,35\smil/);
    expect(screen.getByText("Volume 24h (BTC)")).toBeInTheDocument();
    act(() => publicarTicker(ticker({ t: 2, variacao: "-10", variacao_pct: "-0.02" })));
    expect(screen.getByTestId("ticker-variacao")).toHaveTextContent("−10,00 −0,02%");
  });

  it("variação curta para a lista", () => {
    render(<Variacao24h simbolo="BTCUSDT" />);
    act(() => publicarTicker(ticker({ variacao_pct: "-1.5" })));
    expect(screen.getByTestId("variacao-BTCUSDT")).toHaveTextContent("−1,50%");
    expect(screen.getByTestId("variacao-BTCUSDT").className).toMatch(/text-baixa/);
  });
});

describe("lista de ativos com busca", () => {
  it("filtra por símbolo ou nome sem acento e põe favoritos primeiro", () => {
    expect(filtrarAtivos(ativos, "eth").map((a) => a.simbolo)).toEqual(["ETHUSDT"]);
    expect(filtrarAtivos(ativos, "SOLANA").map((a) => a.simbolo)).toEqual(["SOLUSDT"]);
    expect(filtrarAtivos([{ ...ativos[0]!, nome: "Bitcóin" }], "bitcoin")).toHaveLength(1);
    expect(filtrarAtivos(ativos, "", ["ETHUSDT"]).map((a) => a.simbolo)).toEqual(["ETHUSDT", "BTCUSDT", "SOLUSDT"]);
  });

  it("busca, escolhe e favorita", async () => {
    const aoSelecionar = vi.fn();
    const aoAlternarFavorito = vi.fn();
    render(<ListaObservacao ativos={ativos} selecionado="BTCUSDT" aoSelecionar={aoSelecionar} aoAlternarFavorito={aoAlternarFavorito} />);
    const u = userEvent.setup();
    await u.type(screen.getByLabelText("Buscar ativo"), "eth");
    const lista = screen.getByRole("list", { name: "Ativos" });
    expect(within(lista).getAllByRole("listitem")).toHaveLength(1);
    await u.click(within(lista).getByText("ETHUSDT"));
    expect(aoSelecionar).toHaveBeenCalledWith("ETHUSDT");
    await u.click(screen.getByLabelText("Favoritar ETHUSDT"));
    expect(aoAlternarFavorito).toHaveBeenCalledWith("ETHUSDT");
    await u.clear(screen.getByLabelText("Buscar ativo"));
    await u.type(screen.getByLabelText("Buscar ativo"), "xyz");
    expect(screen.getByText("Nenhum ativo encontrado.")).toBeInTheDocument();
  });
});

describe("diálogo de indicadores", () => {
  it("edita períodos, normaliza e salva", async () => {
    const aoSalvar = vi.fn();
    const aoFechar = vi.fn();
    render(<ConfigIndicadoresDialogo config={CONFIG_PADRAO} aoSalvar={aoSalvar} aoFechar={aoFechar} />);
    expect(screen.getByRole("dialog", { name: "Configurar indicadores" })).toBeInTheDocument();
    const u = userEvent.setup();
    const rapida = screen.getByLabelText("Médias móveis (EMA): Rápida");
    await u.clear(rapida);
    await u.type(rapida, "50");
    const rsi = screen.getByLabelText("RSI: Período");
    await u.clear(rsi);
    await u.type(rsi, "7");
    await u.click(screen.getByRole("button", { name: "Salvar" }));
    expect(aoSalvar).toHaveBeenCalledTimes(1);
    const salvo = aoSalvar.mock.calls[0]![0];
    expect([salvo.emaRapida, salvo.emaLenta, salvo.rsiPeriodo]).toEqual([21, 50, 7]);
    expect(aoFechar).toHaveBeenCalled();
  });

  it("restaurar padrão e cancelar com Esc", async () => {
    const aoSalvar = vi.fn();
    const aoFechar = vi.fn();
    render(<ConfigIndicadoresDialogo config={{ ...CONFIG_PADRAO, rsiPeriodo: 30 }} aoSalvar={aoSalvar} aoFechar={aoFechar} />);
    const u = userEvent.setup();
    expect(screen.getByLabelText("RSI: Período")).toHaveValue(30);
    await u.click(screen.getByRole("button", { name: "Restaurar padrão" }));
    expect(screen.getByLabelText("RSI: Período")).toHaveValue(14);
    await u.keyboard("{Escape}");
    expect(aoFechar).toHaveBeenCalled();
    expect(aoSalvar).not.toHaveBeenCalled();
  });
});

describe("cache das séries (B12)", () => {
  it("LRU com limite", () => {
    const c = new CacheLRU<number>(2);
    c.definir("a", 1);
    c.definir("b", 2);
    expect(c.obter("a")).toBe(1); // "a" vira o mais recente
    c.definir("c", 3);
    expect(c.espiar("b")).toBeUndefined();
    expect(c.espiar("a")).toBe(1);
    expect(c.tamanho).toBe(2);
  });

  it("troca de chave mantém a série anterior até a nova chegar e usa o cache na volta", async () => {
    const cache = new CacheLRU<string>();
    const pendentes = new Map<string, (v: string) => void>();
    const carregar = (chave: string) => () => new Promise<string>((r) => pendentes.set(chave, r));
    const { result, rerender } = renderHook(({ chave }) => useDadosEmCache(chave, carregar(chave), cache), {
      initialProps: { chave: "BTC:1m" },
    });
    expect(result.current.dados).toBeUndefined();
    await act(async () => pendentes.get("BTC:1m")!("serie-1m"));
    expect(result.current).toMatchObject({ dados: "serie-1m", chaveDados: "BTC:1m", carregando: false });

    rerender({ chave: "BTC:15m" });
    expect(result.current).toMatchObject({ dados: "serie-1m", chaveDados: "BTC:1m", carregando: true });
    await act(async () => pendentes.get("BTC:15m")!("serie-15m"));
    expect(result.current).toMatchObject({ dados: "serie-15m", chaveDados: "BTC:15m" });

    rerender({ chave: "BTC:1m" }); // volta: cache na hora, recarrega por trás
    expect(result.current).toMatchObject({ dados: "serie-1m", chaveDados: "BTC:1m", carregando: true });
    await act(async () => pendentes.get("BTC:1m")!("serie-1m-nova"));
    await waitFor(() => expect(result.current.dados).toBe("serie-1m-nova"));
  });
});
