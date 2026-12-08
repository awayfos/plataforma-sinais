import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ProvedorSessao } from "@/components/sessao/ProvedorSessao";
import { EntradaTerminal } from "@/components/simples/EntradaTerminal";
import type { LayoutUsuario, Sinal, SinalAoVivo, SinalHistorico } from "@/lib/api/tipos";
import { agoraServidor, redefinirRelogio, registrarHoraServidor } from "@/lib/relogio";
import { ProvedorTempoReal } from "@/lib/ws/ProvedorTempoReal";
import { aguardar, usuarioTeste } from "../apoio/dados";
import { caminho, simularFetch, type Chamada } from "../apoio/fetch";
import { SocketFalso } from "../apoio/socket";

vi.mock("next/navigation", async () => {
  const { roteador } = await import("../apoio/navegacao");
  return { useRouter: () => roteador, usePathname: () => "/terminal" };
});
// O terminal completo (canvas) não roda no jsdom; aqui só interessa saber qual das telas foi escolhida.
vi.mock("@/components/terminal/Terminal", () => ({ Terminal: () => <div data-testid="terminal-completo" /> }));

const EXPIRACOES = ["1m", "5m", "15m", "30m", "60m"] as const;
let chamadas: Chamada[];
let sockets: SocketFalso[];

interface Cenario {
  layout?: LayoutUsuario;
  sinais?: Sinal[];
  historico?: SinalHistorico[];
  area?: SinalAoVivo[];
}

function montar(c: Cenario = {}) {
  window.localStorage.clear();
  document.cookie = "sinais_csrf=abc; path=/";
  sockets = [];
  chamadas = simularFetch((x) => {
    const p = caminho(x.url);
    if (p === "/api/eu") return { corpo: { ...usuarioTeste, layout: { simples: true, simbolo: "BTCUSDT", ...c.layout } } };
    if (p === "/api/eu/preferencias") return { corpo: usuarioTeste };
    if (p === "/api/ativos")
      return {
        corpo: [
          { simbolo: "BTCUSDT", nome: "Bitcoin", classe: "cripto", aberto: true },
          { simbolo: "ETHUSDT", nome: "Ethereum", classe: "cripto", aberto: true },
        ],
      };
    if (p === "/api/sinais") return { corpo: c.sinais ?? EXPIRACOES.map(aguardar) };
    if (p === "/api/sinais/historico") return { corpo: c.historico ?? [] };
    if (p === "/api/sinais/area") return { corpo: c.area ?? [] };
    if (p === "/api/candles") return { corpo: [1, 2, 3].map((i) => ({ t: i * 3_600_000, o: "1", h: "2", l: "1", c: String(10 + i), v: "1", n: 60, parcial: false })) };
    if (p === "/api/ticker24h")
      return { corpo: { simbolo: "BTCUSDT", t: Date.now(), preco: "60230.00", abertura: "59500", maxima: "60500", minima: "59000", volume: "1", variacao: "730", variacao_pct: "1.23" } };
    return undefined;
  });
  return render(
    <ProvedorSessao>
      <ProvedorTempoReal
        criarSocket={() => {
          const s = new SocketFalso();
          sockets.push(s);
          return s;
        }}
        agendar={() => {}}
      >
        <EntradaTerminal />
      </ProvedorTempoReal>
    </ProvedorSessao>,
  );
}

const venda = (janela_ate: number): Sinal => ({
  expiracao: "15m",
  direcao: "VENDA",
  probabilidade: null,
  n_validacao: null,
  motivo: "Sinal da estratégia aprovada x",
  janela_ate,
  invalidacao: null,
  modelo: "x",
  tolerancia_preco: 15,
  preco_referencia: "60255",
  vencimento_t: janela_ate + 5 * 60_000,
});
const hist = (expiracao: SinalHistorico["expiracao"], resultado: "WIN" | "LOSS", i: number): SinalHistorico => ({
  id: `h${expiracao}${i}`, simbolo: "BTCUSDT", expiracao, direcao: "VENDA", gerado_em: i, preco_referencia: "1", resultado, apertado: false,
});
const ao = (id: string, resultado: "WIN" | "LOSS", decisao_t: number): SinalAoVivo => ({
  id, estrategia: "x", simbolo: "BTCUSDT", expiracao: "15m", direcao: "COMPRA", modo: "publico", decisao_t, janela_ate: decisao_t, preco_referencia: "1", tolerancia: null,
  vencimento_t: decisao_t, entrada_t: decisao_t, preco_entrada: null, preco_final: null, resultado, liquidado_em: null,
});
const proibidos = () => chamadas.filter((c) => ["/api/analise", "/api/situacoes"].includes(caminho(c.url)));

afterEach(() => redefinirRelogio());
beforeEach(() => vi.stubGlobal("Notification", Object.assign(vi.fn(), { permission: "default", requestPermission: vi.fn(async () => "granted") })));

describe("Modo Simples", () => {
  it("mostra ESPERAR nas 5 expirações com a frase em português claro", async () => {
    montar();
    const cartoes = await screen.findAllByRole("article");
    expect(cartoes).toHaveLength(5);
    for (const c of cartoes) {
      expect(within(c).getByText("ESPERAR")).toBeInTheDocument();
      expect(within(c).getByText("Sem vantagem comprovada agora.")).toBeInTheDocument();
    }
    expect(screen.queryByText("COMPRAR")).toBeNull();
    expect(screen.queryByRole("button", { name: "Entrei" })).toBeNull();
  });

  it("não mostra Leitura da IA, situações nem busca análise/situações", async () => {
    montar();
    await screen.findAllByRole("article");
    expect(screen.queryByText(/leitura/i)).toBeNull();
    expect(screen.queryByText(/situa(ç|c)(ã|a)o|situa(ç|c)(õ|o)es/i)).toBeNull();
    expect(screen.queryByText(/aponta para/i)).toBeNull();
    expect(proibidos()).toHaveLength(0);
  });

  it("COMPRAR/VENDER traz faixa, entre até, vencimento, acerto com n e o botão Entrei", async () => {
    const janela = Date.now() + 5 * 60_000;
    const h = [...Array.from({ length: 3 }, (_, i) => hist("15m", "WIN", i)), hist("15m", "LOSS", 9), hist("5m", "LOSS", 10)];
    montar({ sinais: [...EXPIRACOES.filter((e) => e !== "15m").map(aguardar), venda(janela)], historico: h });
    const cartao = await screen.findByRole("article", { name: /15 min: VENDER/ });
    expect(within(cartao).getByText("VENDER")).toBeInTheDocument();
    expect(within(cartao).getByText(/Entre até/)).toBeInTheDocument();
    expect(within(cartao).getByText(/vence/)).toBeInTheDocument();
    expect(within(cartao).getByText(/Faixa de venda 60\.240.*60\.270/)).toBeInTheDocument();
    expect(await within(cartao).findByTestId("acerto-historico")).toHaveTextContent("Acerto histórico 75% · 4 casos");
    expect(within(cartao).getByRole("button", { name: "Entrei" })).toBeEnabled();
    expect(screen.getAllByText("ESPERAR")).toHaveLength(4);
  });

  it("a contagem usa o relógio do servidor (não o da máquina)", async () => {
    // Servidor 60 s à frente da máquina: a janela de 30 s no relógio dele tem de mostrar ~0:30, não 1:30.
    registrarHoraServidor(new Date(Date.now() + 60_000).toUTCString(), Date.now());
    const servidor = agoraServidor(Date.now());
    montar({ sinais: [...EXPIRACOES.filter((e) => e !== "15m").map(aguardar), venda(servidor + 31_000)] });
    const contagem = await screen.findByTestId("contagem-simples");
    expect(contagem.textContent).toMatch(/^0:(29|30|31)$/);
  });

  it("janela vencida no relógio do servidor volta a ESPERAR", async () => {
    registrarHoraServidor(new Date(Date.now() + 120_000).toUTCString(), Date.now());
    montar({ sinais: [...EXPIRACOES.filter((e) => e !== "15m").map(aguardar), venda(Date.now() + 60_000)] });
    const cartao = await screen.findByRole("article", { name: /15 min/ });
    expect(within(cartao).getByText("ESPERAR")).toBeInTheDocument();
    expect(within(cartao).queryByRole("button", { name: "Entrei" })).toBeNull();
  });

  it("sinal novo pelo WebSocket vira COMPRAR", async () => {
    montar();
    await screen.findAllByRole("article");
    await vi.waitFor(() => expect(sockets.length).toBeGreaterThan(0));
    act(() => sockets[0]!.abrir());
    act(() => sockets[0]!.receber({ canal: "sinais:BTCUSDT", dados: [{ ...venda(Date.now() + 300_000), direcao: "COMPRA" }] }));
    expect(await screen.findByRole("article", { name: /15 min: COMPRAR/ })).toBeInTheDocument();
  });

  it("Últimos sinais: estado vazio honesto e lista com WIN/LOSS", async () => {
    const { unmount } = montar();
    await waitFor(() => expect(screen.getByText("Ainda não há sinais encerrados.")).toBeInTheDocument(), { timeout: 4000 });
    unmount();
    montar({ area: [ao("a", "WIN", 2), ao("b", "LOSS", 1)] });
    await waitFor(() => expect(screen.getByText("WIN")).toBeInTheDocument(), { timeout: 4000 });
    expect(screen.getByText("LOSS")).toBeInTheDocument();
  });

  it("mostra o rodapé de risco", async () => {
    montar();
    expect(await screen.findByTestId("rodape-risco-simples")).toHaveTextContent(/alto risco/i);
  });
});

describe("alternador Simples / Completo", () => {
  const patches = () => chamadas.filter((c) => c.metodo === "PATCH");

  it("a preferência salva abre o Modo Simples; sem ela abre o terminal completo", async () => {
    const { unmount } = montar({ layout: { simples: true } });
    expect(await screen.findByRole("heading", { name: "O que fazer agora" })).toBeInTheDocument();
    expect(screen.queryByTestId("terminal-completo")).toBeNull();
    unmount();
    montar({ layout: { simples: false } });
    expect(await screen.findByTestId("terminal-completo")).toBeInTheDocument();
  });

  it("clicar em Completo salva simples:false nas preferências e troca de tela", async () => {
    const user = userEvent.setup();
    montar();
    await user.click(await screen.findByRole("radio", { name: "Completo" }));
    expect(await screen.findByTestId("terminal-completo")).toBeInTheDocument();
    await vi.waitFor(() => expect(patches()).toHaveLength(1), { timeout: 2000 });
    expect(patches()[0]!.corpo).toEqual({ layout: { simples: false, simbolo: "BTCUSDT" } });
  });

  it("ligar o aviso pede permissão e salva avisarSinais", async () => {
    const user = userEvent.setup();
    montar();
    await user.click(await screen.findByRole("switch", { name: /Avisar quando aparecer COMPRAR ou VENDER/ }));
    await vi.waitFor(() => expect(patches()).toHaveLength(1), { timeout: 2000 });
    expect(patches()[0]!.corpo).toMatchObject({ layout: { avisarSinais: true } });
    expect((Notification as unknown as { requestPermission: () => unknown }).requestPermission).toHaveBeenCalled();
  });
});
