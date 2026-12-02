// Dados SIMULADOS de teste.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ModoSombra, situacaoLinha } from "@/components/admin/ModoSombra";
import type { LinhaResumoSombra } from "@/lib/api/tipos";
import { caminho, simularFetch } from "../apoio/fetch";

const linha: LinhaResumoSombra = {
  estrategia: "situacao:S1:topo", simbolo: "BTCUSDT", expiracao: "15m", modo: "sombra", n: 121, win: 50, loss: 70,
  empate: 1, sem_dado: 2, fora_da_janela: 0, fora_da_tolerancia: 0, pendentes: 1, taxa: 50 / 120, wilson_inf: 0.33, wilson_sup: 0.5, n_100: 100, taxa_100: 0.4,
  wilson_inf_100: 0.31, wilson_sup_100: 0.5, p_estrela: 1 / 1.86, ligada: true,
};

describe("Modo sombra (admin)", () => {
  it("classifica pelo Wilson dos últimos 100 contra o equilíbrio", () => {
    expect(situacaoLinha(linha).texto).toBe("Abaixo do equilíbrio");
    expect(situacaoLinha({ ...linha, wilson_inf_100: 0.55, wilson_sup_100: 0.7 }).texto).toBe("Acima do equilíbrio");
    expect(situacaoLinha({ ...linha, wilson_inf_100: 0.5, wilson_sup_100: 0.6 }).texto).toBe("Inconclusivo");
    expect(situacaoLinha({ ...linha, n_100: 40 }).texto).toBe("Coletando (40/100)");
  });

  it("mostra o resumo com IC, o equilíbrio, os alertas e a lista ao vivo", async () => {
    simularFetch((c) => {
      const p = caminho(c.url);
      if (p === "/api/admin/sombra/resumo") return { corpo: [linha] };
      if (p === "/api/admin/sombra/sinais") return { corpo: [] };
      if (p === "/api/admin/alertas")
        return { corpo: [{ id: 1, t: Date.UTC(2026, 10, 30), nivel: "desligamento", estrategia: "x", simbolo: "BTCUSDT", expiracao: "1m", mensagem: "Desligada automaticamente" }] };
      return undefined;
    });
    render(<ModoSombra />);
    expect(await screen.findByText("situacao:S1:topo")).toBeInTheDocument();
    expect(screen.getByText("Abaixo do equilíbrio")).toBeInTheDocument();
    expect(screen.getByText("53,76%")).toBeInTheDocument();
    expect(screen.getByText("120 (50/70/1)")).toBeInTheDocument();
    expect(await screen.findByText(/Desligada automaticamente/)).toBeInTheDocument();
    expect(await screen.findByText("Nenhum sinal ainda.")).toBeInTheDocument();
  });
});
