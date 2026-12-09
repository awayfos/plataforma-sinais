import { act, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ProvedorSessao } from "@/components/sessao/ProvedorSessao";
import { Terminal } from "@/components/terminal/Terminal";
import type { LayoutUsuario } from "@/lib/api/tipos";
import { ProvedorTempoReal } from "@/lib/ws/ProvedorTempoReal";
import { aguardar, analiseTeste, usuarioTeste } from "../apoio/dados";
import { caminho, simularFetch, type Chamada } from "../apoio/fetch";
import { SocketFalso } from "../apoio/socket";

vi.mock("next/navigation", async () => {
  const { roteador } = await import("../apoio/navegacao");
  return { useRouter: () => roteador, usePathname: () => "/terminal" };
});
let propsGrafico: Record<string, unknown> = {};
vi.mock("@/components/terminal/Grafico", () => ({
  Grafico: (props: Record<string, unknown>) => {
    propsGrafico = props;
    return null;
  },
}));

let chamadas: Chamada[] = [];

function montar(layout: LayoutUsuario | null) {
  window.localStorage.clear();
  const sockets: SocketFalso[] = [];
  chamadas = simularFetch((c) => {
    const p = caminho(c.url);
    if (p === "/api/eu") return { corpo: { ...usuarioTeste, layout } };
    if (p === "/api/ativos") return { corpo: [{ simbolo: "BTCUSDT", nome: "Bitcoin", classe: "cripto", aberto: true }] };
    if (p === "/api/candles") return { corpo: [] };
    if (p === "/api/analise") return { corpo: analiseTeste };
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
        agendar={() => {}}
      >
        <Terminal />
      </ProvedorTempoReal>
    </ProvedorSessao>,
  );
}

const tipos = () => (propsGrafico.instancias as { tipo: string; oculto?: boolean }[]).map((i) => i.tipo);
const gravacoes = () => chamadas.filter((c) => caminho(c.url) === "/api/eu/preferencias" && c.metodo !== "GET");

beforeEach(() => {
  propsGrafico = {};
});

describe("Terminal: indicadores padrão 15m e migração", () => {
  it("usuário novo recebe o perfil 15m, sem gravar nada só por abrir", async () => {
    montar({});
    await screen.findByText(analiseTeste.resumo[0]!);
    expect(tipos()).toEqual(["ema", "ema", "vwap", "rsi", "bollinger"]);
    expect((propsGrafico.instancias as { oculto?: boolean }[])[4]!.oculto).toBe(true);
    expect(gravacoes()).toHaveLength(0);
  });

  it("não sobrescreve o layout salvo do usuário", async () => {
    montar({ instanciasIndicadores: [{ id: "a", tipo: "sma", entradas: { periodo: 50 } }], indicadoresMigrados: true });
    await screen.findByText(analiseTeste.resumo[0]!);
    expect(tipos()).toEqual(["sma"]);
    expect(gravacoes()).toHaveLength(0);
  });

  it("lista vazia salva de propósito continua vazia", async () => {
    montar({ instanciasIndicadores: [], indicadoresMigrados: true });
    await screen.findByText(analiseTeste.resumo[0]!);
    expect(tipos()).toEqual([]);
  });

  it("com 19 instâncias e EMA+RSI legados, nada é descartado: as chaves legadas ficam e o aviso aparece", async () => {
    const salvo = Array.from({ length: 19 }, (_, i) => ({ id: `s${i}`, tipo: "sma", entradas: { periodo: i + 2 } }));
    montar({ instanciasIndicadores: salvo });
    expect(await screen.findByText(/não couberam no limite de 20/i)).toBeInTheDocument();
    expect(tipos()).toHaveLength(20);
    act(() => (propsGrafico.aoMudarInstancias as (l: unknown) => void)(propsGrafico.instancias));
    await vi.waitFor(() => expect(gravacoes()).toHaveLength(1));
    const l = (gravacoes()[0]!.corpo as { layout: LayoutUsuario }).layout;
    expect(l.indicadoresMigrados).toBeUndefined();
    expect(l.indicadores).toBeUndefined(); // padrão antigo não precisa de chave: segue implícito
  });

  it("interruptores legados salvos viram instâncias e, ao mudar, saem do layout", async () => {
    montar({ indicadores: { ema: false, bollinger: true, vwap: true, rsi: false, macd: false }, configIndicadores: { bbPeriodo: 30 } });
    await screen.findByText(analiseTeste.resumo[0]!);
    expect(tipos()).toEqual(["bollinger", "vwap"]);
    expect((propsGrafico.instancias as { entradas: Record<string, number> }[])[0]!.entradas.periodo).toBe(30);
    act(() => (propsGrafico.aoMudarInstancias as (l: unknown) => void)([]));
    await vi.waitFor(() => expect(gravacoes()).toHaveLength(1));
    const salvo = (gravacoes()[0]!.corpo as { layout: LayoutUsuario }).layout;
    expect(salvo.instanciasIndicadores).toEqual([]);
    expect(salvo.indicadores).toBeUndefined();
    expect(salvo.configIndicadores).toBeUndefined();
    expect(salvo.indicadoresMigrados).toBe(true);
  });
});
