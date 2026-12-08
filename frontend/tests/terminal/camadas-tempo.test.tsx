import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ProvedorSessao } from "@/components/sessao/ProvedorSessao";
import { Terminal } from "@/components/terminal/Terminal";
import type { CamadasAnalise } from "@/lib/hud/camadas";
import { ProvedorTempoReal } from "@/lib/ws/ProvedorTempoReal";
import { analiseTeste, usuarioTeste } from "../apoio/dados";
import { caminho, simularFetch, type Chamada } from "../apoio/fetch";
import { SocketFalso } from "../apoio/socket";

vi.mock("next/navigation", async () => {
  const { roteador } = await import("../apoio/navegacao");
  return { useRouter: () => roteador, usePathname: () => "/terminal" };
});
let propsGrafico: { camadas?: CamadasAnalise | null } = {};
vi.mock("@/components/terminal/Grafico", () => ({
  Grafico: (props: typeof propsGrafico) => {
    propsGrafico = props;
    return null;
  },
}));

const H = 3_600_000;
const camadas1h: CamadasAnalise = { pivos: [{ t: 100 * H, preco: 1, rotulo: "HH" }], eventos: [], zonas: [], regimes: [] };
const camadas1m: CamadasAnalise = { pivos: [{ t: 60_000, preco: 2, rotulo: "LL" }], eventos: [], zonas: [], regimes: [] };

let chamadas: Chamada[];

function montar(tempo: "1m" | "1h") {
  window.localStorage.clear();
  chamadas = simularFetch((c) => {
    const p = caminho(c.url);
    if (p === "/api/eu") return { corpo: { ...usuarioTeste, layout: { tempo, simbolo: "BTCUSDT" } } };
    if (p === "/api/ativos") return { corpo: [{ simbolo: "BTCUSDT", nome: "Bitcoin", classe: "cripto", aberto: true }] };
    if (p === "/api/candles") return { corpo: [{ t: 100 * H, o: "1", h: "2", l: "1", c: "2", v: "1", n: 60, parcial: false }] };
    if (p === "/api/analise") return { corpo: { ...analiseTeste, simbolo: "BTCUSDT", camadas: camadas1m } };
    if (p === "/api/camadas") return { corpo: camadas1h };
    if (p === "/api/sinais") return { corpo: [] };
    if (p === "/api/sinais/historico" || p === "/api/sinais/area") return { corpo: [] };
    return undefined;
  });
  render(
    <ProvedorSessao>
      <ProvedorTempoReal criarSocket={() => new SocketFalso()} agendar={() => {}}>
        <Terminal />
      </ProvedorTempoReal>
    </ProvedorSessao>,
  );
}

const pedidosCamadas = () => chamadas.filter((c) => caminho(c.url) === "/api/camadas");

describe("camadas do gráfico por tempo gráfico", () => {
  beforeEach(() => {
    propsGrafico = {};
  });

  it("em 1h pede /api/camadas?tg=1h e entrega ao gráfico as camadas do tempo (não as de 1m)", async () => {
    montar("1h");
    await vi.waitFor(() => expect(propsGrafico.camadas).toEqual(camadas1h));
    expect(new URL(pedidosCamadas()[0]!.url, "http://x").searchParams.get("tg")).toBe("1h");
  });

  it("em 1m usa as camadas da análise e não chama /api/camadas", async () => {
    montar("1m");
    await screen.findByText(analiseTeste.resumo[0]!);
    await vi.waitFor(() => expect(propsGrafico.camadas).toEqual(camadas1m));
    expect(pedidosCamadas()).toHaveLength(0);
  });
});
