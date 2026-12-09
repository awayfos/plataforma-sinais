import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { FundingDoca, LiquidacoesDoca, LongShortDoca, OpenInterestDoca } from "@/components/terminal/DerivativosDoca";
import type { DerivativosFuturos } from "@/lib/api/tipos";
import { caminho, simularFetch } from "../apoio/fetch";

const T = Date.parse("2026-12-09T12:00:00Z");

function resposta(sobre: Partial<DerivativosFuturos> = {}): DerivativosFuturos {
  return {
    simbolo: "BTCUSDT",
    t: T,
    funding: { taxa: 0.0001, proximo_ms: T + 3_600_000, faltam_s: 3600, atualizado_ms: T - 3000, atualizado_ha_s: 3 },
    liquidacoes: {
      itens: [
        { t: T - 60_000, lado: "long", preco: 60_000, qtd: 2, valor_usd: 120_000 },
        { t: T - 120_000, lado: "short", preco: 61_000, qtd: 0.5, valor_usd: 30_500 },
      ],
      h1: { long_usd: 120_000, short_usd: 30_500, n_long: 1, n_short: 1 },
      h24: { long_usd: 1_200_000, short_usd: 900_000, n_long: 8, n_short: 6 },
      atualizado_ms: T - 3000,
      atualizado_ha_s: 3,
    },
    open_interest: { valor: 81_234.5, variacao_1h_pct: 1.5, variacao_24h_pct: -2.25, atualizado_ms: T - 30_000, atualizado_ha_s: 30 },
    long_short: { top_posicoes: 1.8, contas: 2.4, taker_compra_venda: 0.9, carimbo_ms: T - 300_000, atualizado_ms: T - 120_000, atualizado_ha_s: 120 },
    aviso: "Dados públicos da Binance Futures, só leitura. Descritivo — não é sinal.",
    ...sobre,
  };
}

function servir(corpo: DerivativosFuturos | null, status = 200, erro?: { codigo: string; mensagem: string }) {
  simularFetch((c) => {
    if (caminho(c.url) !== "/api/derivativos") return undefined;
    return status === 200 ? { corpo } : { status, corpo: { erro } };
  });
}

beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["setInterval", "clearInterval", "Date"] }));
afterEach(() => vi.useRealTimers());

describe("Funding", () => {
  it("mostra a taxa, a contagem até o próximo funding e a frescura", async () => {
    servir(resposta());
    render(<FundingDoca simbolo="BTCUSDT" />);
    expect(await screen.findByTestId("funding-taxa")).toHaveTextContent("0,0100%");
    expect(screen.getByTestId("funding-contagem")).toHaveTextContent("1h 00min 00s");
    expect(screen.getByTestId("frescor")).toHaveTextContent("atualizado há 3 s");
  });

  it("a frescura e a contagem andam com o relógio local", async () => {
    servir(resposta());
    render(<FundingDoca simbolo="BTCUSDT" />);
    await screen.findByTestId("funding-taxa");
    act(() => {
      vi.advanceTimersByTime(4000);
    });
    expect(screen.getByTestId("frescor")).toHaveTextContent("atualizado há 7 s");
    expect(screen.getByTestId("funding-contagem")).toHaveTextContent("59min 56s");
  });

  it("sem dados: mensagem combinada e nenhum número", async () => {
    servir(resposta({ funding: null }));
    render(<FundingDoca simbolo="BTCUSDT" />);
    expect(await screen.findByText("Sem dados da Binance Futures no momento")).toBeInTheDocument();
    expect(screen.queryByTestId("funding-taxa")).toBeNull();
    expect(screen.queryByTestId("frescor")).toBeNull();
  });

  it("defasado no cliente (sem resposta nova por muito tempo) também some", async () => {
    servir(resposta());
    render(<FundingDoca simbolo="BTCUSDT" />);
    await screen.findByTestId("funding-taxa");
    // A busca seguinte falha: o dado antigo envelhece além do limite e não fica na tela.
    simularFetch(() => ({ status: 500, corpo: { erro: { codigo: "interno", mensagem: "falhou" } } }));
    act(() => {
      vi.advanceTimersByTime(200_000);
    });
    expect(await screen.findByText("Sem dados da Binance Futures no momento")).toBeInTheDocument();
    expect(screen.queryByTestId("funding-taxa")).toBeNull();
  });

  it("plano sem modo avançado mostra a mensagem do servidor", async () => {
    servir(null, 403, { codigo: "recurso_nao_incluido", mensagem: "Os derivativos não estão incluídos no seu plano." });
    render(<FundingDoca simbolo="BTCUSDT" />);
    expect(await screen.findByText("Os derivativos não estão incluídos no seu plano.")).toBeInTheDocument();
  });
});

describe("Liquidações", () => {
  it("totais long × short em 1 h e 24 h e a lista", async () => {
    servir(resposta());
    render(<LiquidacoesDoca simbolo="BTCUSDT" />);
    const totais = await screen.findByRole("table", { name: "Totais de liquidações" });
    expect(totais).toHaveTextContent("US$ 120,0 mil (1)");
    expect(totais).toHaveTextContent("US$ 1,20 mi (8)");
    expect(totais).toHaveTextContent("US$ 900,0 mil (6)");
    const lista = screen.getByRole("table", { name: "Liquidações recentes de BTCUSDT" });
    expect(lista.querySelectorAll("tbody tr")).toHaveLength(2);
    expect(lista.querySelector("tr[data-lado=long]")).not.toBeNull();
  });

  it("sem liquidações no período: diz isso, sem inventar linhas", async () => {
    const r = resposta();
    servir({ ...r, liquidacoes: { ...r.liquidacoes!, itens: [], h1: { long_usd: 0, short_usd: 0, n_long: 0, n_short: 0 } } });
    render(<LiquidacoesDoca simbolo="BTCUSDT" />);
    expect(await screen.findByText("Nenhuma liquidação registrada nas últimas 24 h.")).toBeInTheDocument();
  });

  it("bloco nulo: sem dados", async () => {
    servir(resposta({ liquidacoes: null }));
    render(<LiquidacoesDoca simbolo="BTCUSDT" />);
    expect(await screen.findByText("Sem dados da Binance Futures no momento")).toBeInTheDocument();
  });
});

describe("Open interest", () => {
  it("valor e variações em 1 h e 24 h", async () => {
    servir(resposta());
    render(<OpenInterestDoca simbolo="BTCUSDT" />);
    expect(await screen.findByTestId("oi-valor")).toHaveTextContent("81.234,50 BTC");
    expect(screen.getByTestId("oi-1h")).toHaveTextContent("+1,50%");
    expect(screen.getByTestId("oi-24h")).toHaveTextContent("-2,25%");
  });

  it("variação sem base comparável aparece como traço, não como 0", async () => {
    const r = resposta();
    servir({ ...r, open_interest: { ...r.open_interest!, variacao_1h_pct: null, variacao_24h_pct: null } });
    render(<OpenInterestDoca simbolo="ETHUSDT" />);
    expect(await screen.findByTestId("oi-1h")).toHaveTextContent("—");
    expect(screen.getByTestId("oi-24h")).toHaveTextContent("—");
  });
});

describe("Long/Short", () => {
  it("razões e frescura em minutos", async () => {
    servir(resposta());
    render(<LongShortDoca simbolo="BTCUSDT" />);
    expect(await screen.findByTestId("ls-top")).toHaveTextContent("1,80");
    expect(screen.getByTestId("ls-contas")).toHaveTextContent("2,40");
    expect(screen.getByTestId("ls-taker")).toHaveTextContent("0,90");
    expect(screen.getByTestId("frescor")).toHaveTextContent("atualizado há 2 min");
  });

  it("sem dados da Binance Futures (ex.: bloqueio): mensagem e nenhuma razão", async () => {
    servir(resposta({ long_short: null, funding: null, liquidacoes: null, open_interest: null }));
    render(<LongShortDoca simbolo="BTCUSDT" />);
    expect(await screen.findByText("Sem dados da Binance Futures no momento")).toBeInTheDocument();
    expect(screen.queryByTestId("ls-top")).toBeNull();
  });
});
