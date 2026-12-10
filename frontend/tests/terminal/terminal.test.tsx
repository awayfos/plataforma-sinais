import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ProvedorSessao } from "@/components/sessao/ProvedorSessao";
import { Terminal } from "@/components/terminal/Terminal";
import type { Sinal } from "@/lib/api/tipos";
import { ProvedorTempoReal } from "@/lib/ws/ProvedorTempoReal";
import { aguardar, analiseTeste, usuarioTeste } from "../apoio/dados";
import { caminho, simularFetch, type Chamada } from "../apoio/fetch";
import { SocketFalso } from "../apoio/socket";

vi.mock("next/navigation", async () => {
  const { roteador } = await import("../apoio/navegacao");
  return { useRouter: () => roteador, usePathname: () => "/terminal" };
});
// O gráfico (canvas) não roda no jsdom; o resto do terminal é real.
// Guarda as props do último render para os testes acionarem os callbacks do gráfico.
let propsGrafico: Record<string, (...a: never[]) => void> = {};
vi.mock("@/components/terminal/Grafico", () => ({
  Grafico: (props: Record<string, (...a: never[]) => void>) => {
    propsGrafico = props;
    return null;
  },
}));

const compra: Sinal = {
  expiracao: "1m",
  direcao: "COMPRA",
  probabilidade: 0.57,
  n_validacao: 412,
  motivo: "",
  janela_ate: null,
  invalidacao: null,
  modelo: "m1",
};

let sockets: SocketFalso[];
let agendados: (() => void)[];
let chamadas: Chamada[];

beforeEach(() => {
  window.localStorage.clear();
  sockets = [];
  agendados = [];
  chamadas = simularFetch((c) => {
    const p = caminho(c.url);
    const simbolo = new URL(c.url, "http://x").searchParams.get("simbolo") ?? "BTCUSDT";
    if (p === "/api/eu") return { corpo: usuarioTeste };
    if (p === "/api/ativos")
      return {
        corpo: [
          { simbolo: "BTCUSDT", nome: "Bitcoin", classe: "cripto", aberto: true },
          { simbolo: "ETHUSDT", nome: "Ethereum", classe: "cripto", aberto: true },
        ],
      };
    if (p === "/api/candles") return { corpo: [] };
    if (p === "/api/analise") return { corpo: { ...analiseTeste, simbolo } };
    if (p === "/api/sinais") return { corpo: (["1m", "5m", "15m", "30m", "60m"] as const).map(aguardar) };
    if (p === "/api/sinais/historico") return { corpo: [] };
    if (p === "/api/eu/preferencias") return { corpo: usuarioTeste };
    return undefined;
  });
  render(
    <ProvedorSessao>
      <ProvedorTempoReal
        criarSocket={() => {
          const s = new SocketFalso();
          sockets.push(s);
          return s;
        }}
        agendar={(fn) => {
          agendados.push(fn);
        }}
      >
        <Terminal />
      </ProvedorTempoReal>
    </ProvedorSessao>,
  );
});

const quantas = (p: string) => chamadas.filter((c) => caminho(c.url) === p).length;

async function conectar() {
  await screen.findByTestId("cartao-condicao");
  await vi.waitFor(() => expect(sockets.length).toBeGreaterThan(0));
  act(() => sockets[0]!.abrir());
}

describe("Terminal com tempo real", () => {
  it("marca os dados como desatualizados na queda e recarrega tudo ao reconectar", async () => {
    await conectar();
    expect(screen.queryByText(/desatualizad/i)).toBeNull();
    const antes = { sinais: quantas("/api/sinais"), analise: quantas("/api/analise"), candles: quantas("/api/candles") };

    act(() => sockets[0]!.cair(1006));
    expect(await screen.findByText(/desatualizad/i)).toBeInTheDocument();

    act(() => agendados[0]!());
    act(() => sockets[1]!.abrir());
    await vi.waitFor(() => {
      expect(quantas("/api/sinais")).toBe(antes.sinais + 1);
      expect(quantas("/api/analise")).toBe(antes.analise + 1);
      expect(quantas("/api/candles")).toBe(antes.candles + 1);
    });
    await vi.waitFor(() => expect(screen.queryByText(/desatualizad/i)).toBeNull());
  });

  it("erro do canal (ativo fora do plano) aparece para o usuário", async () => {
    await conectar();
    act(() =>
      sockets[0]!.receber({ canal: "sinais:BTCUSDT", erro: { codigo: "ativo_nao_incluido", mensagem: "Ativo não incluído no seu plano." } }),
    );
    expect(await screen.findByText("Ativo não incluído no seu plano.")).toBeInTheDocument();
    expect(screen.getAllByText("AGUARDAR")).toHaveLength(5);
  });

  it("handshake recusado com sessão válida: para o laço rápido e avisa que o ao vivo está indisponível", async () => {
    await conectar();
    act(() => sockets[0]!.cair(1006));
    act(() => agendados[0]!());
    act(() => sockets[1]!.cair(1006));
    act(() => agendados[1]!());
    act(() => sockets[2]!.cair(1006));
    // 3 falhas: confere /api/eu (200) e entra no modo lento
    expect(await screen.findByText(/ao vivo indisponível/i)).toBeInTheDocument();
  });

  it("sinais antigos do WebSocket não vencem o REST novo ao voltar para o ativo", async () => {
    const user = userEvent.setup();
    await conectar();
    act(() => sockets[0]!.receber({ canal: "sinais:BTCUSDT", dados: [compra] }));
    expect(await screen.findByRole("heading", { name: /COMPRA/ })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Buscar ativo" }));
    await user.click(screen.getByRole("button", { name: /Ethereum/ }));
    await user.click(screen.getByRole("button", { name: "Buscar ativo" }));
    await user.click(screen.getByRole("button", { name: /Bitcoin/ }));

    await vi.waitFor(() => expect(screen.getAllByText("AGUARDAR")).toHaveLength(5));
    expect(screen.queryByRole("heading", { name: /COMPRA/ })).toBeNull();
  });
});

describe("Terminal: desenhos", () => {
  const linha = (id: string, preco: number) => ({ id, tipo: "linha" as const, preco });
  const salvos = () =>
    chamadas.filter((c) => caminho(c.url) === "/api/eu/preferencias" && c.metodo !== "GET").map((c) => c.corpo as { layout: { desenhos?: Record<string, unknown[]> } });

  it("limpar desenhos entra no histórico e pode ser desfeito", async () => {
    await conectar();
    act(() => (propsGrafico.aoCriarDesenho as (d: unknown) => void)(linha("a", 100)));
    fireEvent.click(screen.getByText("Remover todos"));
    await vi.waitFor(() => expect(salvos().at(-1)!.layout.desenhos!.BTCUSDT).toEqual([]));
    fireEvent.click(screen.getByRole("button", { name: "Desfazer" }));
    await vi.waitFor(() => expect(salvos().at(-1)!.layout.desenhos!.BTCUSDT).toEqual([linha("a", 100)]));
  });

  it("arredonda o preço à precisão do ativo antes de salvar", async () => {
    await conectar();
    act(() => (propsGrafico.aoCriarDesenho as (d: unknown) => void)(linha("a", 100.123456789)));
    await vi.waitFor(() => expect(salvos().at(-1)!.layout.desenhos!.BTCUSDT).toEqual([linha("a", 100.12)]));
  });

  it("recusa o desenho que estoura o limite do layout e avisa", async () => {
    await conectar();
    const grandes = Array.from({ length: 120 }, (_, i) => ({ id: `${"x".repeat(400)}${i}`, tipo: "linha" as const, preco: 1 }));
    act(() => (propsGrafico.aoMudarDesenhos as (l: unknown) => void)(grandes));
    const antes = salvos().length;
    act(() => (propsGrafico.aoCriarDesenho as (d: unknown) => void)(linha("n".repeat(6000), 5)));
    expect(await screen.findByText(/limite de desenhos atingido — apague alguns/i)).toBeInTheDocument();
    expect(salvos().length).toBe(antes);
    // favoritos/tempo continuam salvando
    fireEvent.click(screen.getByRole("button", { name: "5m" }));
    await vi.waitFor(() => expect(salvos().length).toBe(antes + 1));
  });

  it("edição de texto que estoura o limite é recusada; o resto continua salvando", async () => {
    await conectar();
    const base = Array.from({ length: 120 }, (_, i) => ({ id: `${"x".repeat(400)}${i}`, tipo: "linha" as const, preco: 1 }));
    act(() => (propsGrafico.aoMudarDesenhos as (l: unknown) => void)(base));
    const antes = salvos().length;
    const comTexto = [...base, { id: "t", tipo: "texto" as const, a: { t: 1, preco: 1 }, texto: "y".repeat(200) }, ...Array.from({ length: 40 }, (_, i) => ({ id: `${"z".repeat(400)}${i}`, tipo: "linha" as const, preco: 2 }))];
    act(() => (propsGrafico.aoMudarDesenhos as (l: unknown) => void)(comTexto));
    expect(await screen.findByText(/limite de desenhos atingido/i)).toBeInTheDocument();
    expect(salvos().length).toBe(antes);
    fireEvent.click(screen.getByRole("button", { name: "5m" }));
    await vi.waitFor(() => expect(salvos().length).toBe(antes + 1));
  });

  it("o 201º desenho é recusado com aviso e sem passo de desfazer", async () => {
    await conectar();
    const duzentos = Array.from({ length: 200 }, (_, i) => linha(`d${i}`, i + 1));
    act(() => (propsGrafico.aoMudarDesenhos as (l: unknown) => void)(duzentos));
    const antes = salvos().length;
    act(() => (propsGrafico.aoCriarDesenho as (d: unknown) => void)(linha("d200", 999)));
    expect(await screen.findByText(/limite de desenhos atingido/i)).toBeInTheDocument();
    expect(salvos().length).toBe(antes);
    act(() => (propsGrafico.aoMudarDesenhos as (l: unknown) => void)([]));
    fireEvent.click(screen.getByRole("button", { name: "Desfazer" }));
    await vi.waitFor(() => expect(salvos().at(-1)!.layout.desenhos!.BTCUSDT).toHaveLength(200));
  });

  it("instâncias de indicadores também respeitam o limite, sem travar o resto", async () => {
    await conectar();
    const antes = salvos().length;
    act(() => (propsGrafico.aoMudarInstancias as (l: unknown) => void)([{ id: "i".repeat(70_000), tipo: "rsi", entradas: {}, estilo: {} }]));
    expect(await screen.findByText(/limite do layout atingido/i)).toBeInTheDocument();
    expect(salvos().length).toBe(antes);
    fireEvent.click(screen.getByRole("button", { name: "5m" }));
    await vi.waitFor(() => expect(salvos().length).toBe(antes + 1));
  });
});

describe("Terminal: painel da Leitura em semáforo", () => {
  it("cartão no topo, bloco trancado e Detalhes, Ativo e Favoritos recolhidos no fim", async () => {
    await screen.findByTestId("cartao-condicao");
    const cartao = screen.getByTestId("cartao-condicao");
    expect(cartao.className).toMatch(/\bsticky\b/);
    expect(cartao).toHaveTextContent("ESPERAR");
    const favoritos = screen.getByRole("button", { name: /^Favoritos/ });
    const ativo = screen.getByRole("button", { name: /^Ativo$/ });
    const detalhes = screen.getByRole("button", { name: /^Detalhes/ });
    for (const botao of [favoritos, ativo, detalhes]) {
      expect(botao).toHaveAttribute("aria-expanded", "false");
      expect(cartao.compareDocumentPosition(botao) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
    // Ativo e Favoritos ficam depois de Detalhes
    expect(detalhes.compareDocumentPosition(ativo) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(detalhes.compareDocumentPosition(favoritos) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByTestId("sinal-validado-texto")).toHaveTextContent("Nenhuma estratégia aprovada ainda");
    expect(screen.getByTestId("leitura-a-favor-contagem")).toHaveTextContent("2");
    // a lista de frases duplicada do topo saiu
    expect(screen.queryByText(analiseTeste.resumo[0]!)).toBeNull();
  });
});
