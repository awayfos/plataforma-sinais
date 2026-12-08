import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { Treino } from "@/components/treino/Treino";
import { caminho, simularFetch } from "../apoio/fetch";

// SIMULAÇÃO DE TESTE: backend falso do modo treino.
const T = 1_767_225_600_000;
const M = 60_000;
const velas = (n: number, de: number) =>
  Array.from({ length: n }, (_, i) => ({ t: de + i * M, o: "100.00", h: "101.00", l: "99.00", c: (100 + (i % 3) * 0.2).toFixed(2), v: "5" }));

const ESTAT = {
  rodadas: 0, operadas: 0, vitorias: 0, derrotas: 0, empates: 0, sem_dado: 0, nao_operar: 0,
  taxa: null, wilson_inf: null, wilson_sup: null, payout: 0.86, equilibrio: 0.5376, valor_esperado: null,
  sequencia_atual: 0, melhor_sequencia: 0, veredito: "sem_dados",
};
const RODADA = {
  id: 7, simbolo: "BTCUSDT", tg: "1m", preco_entrada: "100",
  candles: velas(60, -60 * M), vencimentos: { "5m": 5 * M, "15m": 15 * M, "30m": 30 * M },
};
const VENC_ABS = { "5m": T + 5 * M, "15m": T + 15 * M, "30m": T + 30 * M };

describe("modo treino", () => {
  it("mostra só o passado, envia a decisão e revela resultado, futuro, análise e estatísticas", async () => {
    const user = userEvent.setup();
    const chamadas = simularFetch((c) => {
      const p = caminho(c.url);
      if (p === "/api/treino/estatisticas") return { corpo: ESTAT };
      if (p === "/api/treino/rodadas") return { status: 201, corpo: RODADA };
      if (p === "/api/treino/rodadas/7/resposta")
        return {
          corpo: {
            id: 7, decisao: "VENDA", expiracao: "15m", corte_t: T, vencimento_t: T + 15 * M, preco_entrada: "100.40",
            candles: velas(60, T - 60 * M),
            preco_vencimento: "99.10", resultado: "WIN", finais: { "5m": "100.90", "15m": "99.10", "30m": null },
            vencimentos: VENC_ABS, futuro: velas(20, T),
            analise: { resumo: ["Tendência de baixa em 15m (teste)"] },
            estatisticas: { ...ESTAT, rodadas: 1, operadas: 1, vitorias: 1, taxa: 1, wilson_inf: 0.21, wilson_sup: 1, veredito: "amostra_pequena", sequencia_atual: 1, melhor_sequencia: 1 },
          },
        };
    });
    render(<Treino />);
    await user.click(screen.getByRole("button", { name: "Começar" }));
    expect(await screen.findByRole("img", { name: "Gráfico até o instante da decisão" })).toHaveTextContent("data oculta até a resposta");
    expect(screen.getByText(/15m · vence em 15 min/)).toBeInTheDocument();
    expect(chamadas.find((c) => c.metodo === "POST")?.corpo).toEqual({ simbolo: "BTCUSDT", tg: "1m" });

    await user.click(screen.getByRole("button", { name: "VENDA" }));
    expect(await screen.findByTestId("resultado-treino")).toHaveTextContent("WIN");
    expect(chamadas.at(-1)?.corpo).toEqual({ decisao: "VENDA", expiracao: "15m" });
    expect(screen.getByRole("img", { name: "Gráfico com o que aconteceu depois da decisão" })).toHaveTextContent("Depois da sua decisão");
    expect(screen.getByTestId("analise-naquele-momento")).toHaveTextContent("Tendência de baixa em 15m (teste)");
    expect(screen.getByText(/subiu \(COMPRA ganharia\)/)).toBeInTheDocument();
    expect(screen.getByTestId("taxa-treino")).toHaveTextContent("100");
    expect(screen.getByTestId("veredito-treino")).toHaveTextContent("Amostra pequena");
  });

  it("plano sem cursos mostra o aviso", async () => {
    simularFetch(() => ({ status: 403, corpo: { erro: { codigo: "recurso_nao_incluido", mensagem: "Fora do plano." } } }));
    render(<Treino />);
    expect(await screen.findByText("Disponível em outro plano")).toBeInTheDocument();
  });
});
