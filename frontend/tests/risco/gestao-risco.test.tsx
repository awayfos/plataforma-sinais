import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { GestaoRisco } from "@/components/risco/GestaoRisco";
import { caminho, simularFetch } from "../apoio/fetch";

const prefs = {
  corretora: "exnova", payout: null, valor_centavos: null, banca_centavos: null, risco_pct: 1,
  stop_perda_centavos: 2000, stop_ganho_centavos: null, max_perdas_seguidas: 3, consentimento_dados: false,
  consentimento_em: null, mapeamentos: {},
};

describe("Gestão de risco", () => {
  it("equilíbrio, valor esperado, posição fixa, aviso contra martingale e alertas do dia", async () => {
    simularFetch((c) => {
      const p = caminho(c.url);
      if (p === "/api/diario/preferencias") return { corpo: prefs };
      if (p === "/api/diario/risco")
        return { corpo: { dia_inicio: 0, operacoes_dia: 4, resultado_dia_centavos: -2140, perdas_seguidas: 3, stop_perda_atingido: true, stop_ganho_atingido: false, pare_por_hoje: true, mensagens: ["Sequência de 3 perdas — pare por hoje."] } };
      return undefined;
    });
    const user = userEvent.setup();
    render(<GestaoRisco />);
    // sem estatísticas no diário: campos vazios (nenhum número de exemplo)
    expect(screen.getByLabelText("Payout (%)")).toHaveValue("");
    await user.type(screen.getByLabelText("Payout (%)"), "86");
    await user.type(screen.getByLabelText("Sua taxa de acerto (%)"), "55");
    await user.type(screen.getByLabelText("Banca (R$)"), "1.000,00");
    await vi.waitFor(() => expect(screen.getByLabelText("Risco por operação (%)")).toHaveValue("1")); // salvo nas preferências
    expect(screen.getByTestId("equilibrio")).toHaveTextContent("53,76%");
    expect(screen.getByTestId("valor-esperado")).toHaveTextContent("2,3%");
    expect(screen.getByTestId("posicao")).toHaveTextContent("R$ 10,00");
    expect(screen.getByTestId("aviso-martingale")).toHaveTextContent("Não use martingale");
    await user.clear(screen.getByLabelText("Risco por operação (%)"));
    await user.type(screen.getByLabelText("Risco por operação (%)"), "2");
    expect(screen.getByTestId("posicao")).toHaveTextContent("R$ 20,00");
    await user.clear(screen.getByLabelText("Sua taxa de acerto (%)"));
    await user.type(screen.getByLabelText("Sua taxa de acerto (%)"), "50");
    expect(screen.getByTestId("valor-esperado")).toHaveTextContent("-7,0%");
    expect(await screen.findByText("Sequência de 3 perdas — pare por hoje.")).toBeInTheDocument();
  });
});
