// Dados SIMULADOS de teste: nenhum sinal real (não há estratégia aprovada).
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AreaSinais } from "@/components/sinais/AreaSinais";
import type { SinalAoVivo } from "@/lib/api/tipos";

const T = Date.UTC(2026, 10, 30, 15, 0, 0);
const ativo: SinalAoVivo = {
  id: "a", estrategia: "modelo_v2:v1", simbolo: "BTCUSDT", expiracao: "15m", direcao: "VENDA", modo: "publico",
  decisao_t: T, janela_ate: T + 5 * 60_000, preco_referencia: "43120.55", tolerancia: "12.5",
  vencimento_t: T + 15 * 60_000, entrada_t: T + 5_000, preco_entrada: null, preco_final: null, resultado: null, liquidado_em: null,
};
const liquidados: SinalAoVivo[] = [
  { ...ativo, id: "w", direcao: "COMPRA", decisao_t: T - 3_600_000, resultado: "WIN", preco_final: "43200.1" },
  { ...ativo, id: "l", decisao_t: T - 7_200_000, resultado: "LOSS", preco_final: "43300" },
  { ...ativo, id: "e", decisao_t: T - 9_000_000, resultado: "EMPATE", preco_final: "43120.55" },
];

describe("Área de sinais", () => {
  it("cartão do sinal ativo com entrada, contagem da janela, vencimento e preço final pendente", () => {
    render(<AreaSinais sinais={[ativo]} agora={T + 60_000} />);
    const cartao = screen.getByRole("article", { name: "VENDA · BTCUSDT · 15 min" });
    expect(within(cartao).getByText("43.120,55")).toBeInTheDocument();
    expect(within(cartao).getByTestId("contagem-entrada")).toHaveTextContent("4:00");
    expect(within(cartao).getByText("12:15:00")).toBeInTheDocument(); // vencimento em Brasília
    expect(within(cartao).getByTestId("preco-final")).toHaveTextContent("—");
    expect(within(cartao).getByText("EM ANDAMENTO")).toBeInTheDocument();
  });

  it("fora da janela avisa para não entrar; vencido aguarda a liquidação", () => {
    const { rerender } = render(<AreaSinais sinais={[ativo]} agora={T + 6 * 60_000} />);
    expect(screen.getByText("Fora da janela, não entre")).toBeInTheDocument();
    rerender(<AreaSinais sinais={[ativo]} agora={T + 16 * 60_000} />);
    expect(screen.getByText("Vencido: aguardando a liquidação")).toBeInTheDocument();
  });

  it("histórico com WIN/LOSS/EMPATE, preço final, taxa de acerto com IC e n (empate fora)", () => {
    render(<AreaSinais sinais={[ativo, ...liquidados]} agora={T} />);
    expect(screen.getByTestId("resumo-area")).toHaveTextContent("50,0%");
    expect(screen.getByTestId("resumo-area")).toHaveTextContent("n = 2");
    expect(screen.getByTestId("resumo-area")).toHaveTextContent("1 empates");
    const tabela = screen.getByRole("table");
    expect(within(tabela).getByText("WIN")).toBeInTheDocument();
    expect(within(tabela).getByText("LOSS")).toBeInTheDocument();
    expect(within(tabela).getByText("EMPATE")).toBeInTheDocument();
    expect(within(tabela).getByText("43.200,10")).toBeInTheDocument();
  });

  it("vazio explica que não há estratégia aprovada; sombra é rotulada", () => {
    const { rerender } = render(<AreaSinais sinais={[]} agora={T} vazio="Nenhum sinal publicado: nenhuma estratégia aprovada ainda." />);
    expect(screen.getByText("Nenhum sinal publicado: nenhuma estratégia aprovada ainda.")).toBeInTheDocument();
    rerender(<AreaSinais sinais={[{ ...ativo, modo: "sombra" }]} agora={T} />);
    expect(screen.getByText("Sombra")).toBeInTheDocument();
  });
});
