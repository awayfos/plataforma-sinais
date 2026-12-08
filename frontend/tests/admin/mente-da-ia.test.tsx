// Dados SIMULADOS de teste: nada aqui é real.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { distanciaAEntrada, MenteDaIA } from "@/components/admin/MenteDaIA";
import { ProvedorTempoReal } from "@/lib/ws/ProvedorTempoReal";
import { caminho, simularFetch } from "../apoio/fetch";
import { SocketFalso } from "../apoio/socket";

const razao = { id: "pressao", texto: "vendedores dominando (compradores 41%)", sinal: -1, forca: 0.4 };

describe("Mente da IA (admin)", () => {
  it("distância à entrada tem o sinal da operação: venda ganha quando o preço cai", () => {
    expect(distanciaAEntrada({ direcao: -1, preco_entrada_tick: "100", preco_referencia: "101" }, 99)).toBe(1);
    expect(distanciaAEntrada({ direcao: 1, preco_entrada_tick: null, preco_referencia: "100" }, 99)).toBe(-1);
    expect(distanciaAEntrada({ direcao: 1, preco_entrada_tick: "100", preco_referencia: "100" }, null)).toBeNull();
  });

  it("mostra pensamentos, operações, estatística prequencial e histórico de pesos", async () => {
    simularFetch((c) => {
      const p = caminho(c.url);
      if (p === "/api/admin/ia/feed")
        return { corpo: [{ t: 1, simbolo: "BTCUSDT", decisao: "opera", direcao: -1, pontuacao: -3.1, limiar: 2, pesos_versao: 0, contexto: "tendência", razoes: [razao], texto: "03:53 — vou vender para 04:00 (15m): vendedores dominando (compradores 41%)" }] };
      if (p === "/api/admin/ia/operacoes")
        return { corpo: [{ id: "a", simbolo: "BTCUSDT", direcao: -1, expiracao: "M15", decisao_t: 1, entrada_t: 2, vencimento_t: 3, preco_referencia: "100", preco_entrada_tick: "100", resultado: "WIN", preco_final: "99", pontuacao: -3.1, p_prevista: 0.6, pesos_versao: 0, razoes: [razao], texto: "t" }] };
      if (p === "/api/admin/ia/estatisticas")
        return { corpo: { n: 40, wins: 22, taxa: 0.55, wilson_inf: 0.4, wilson_sup: 0.69, equilibrio: 0.5376, brier: 0.25, abertas: 1, empates: 0, por_razao: [{ razao: "pressao", n: 40, wins: 22, taxa: 0.55 }], por_combinacao: [], aviso: "Paper trading não validado: nada aqui é sinal." } };
      if (p === "/api/admin/ia/pesos")
        return { corpo: [{ versao: 3, criado_em: 1, motivo: "WIN BTCUSDT", limiar: 2, valores: {}, n: {} }] };
      return undefined;
    });
    render(
      <ProvedorTempoReal criarSocket={() => new SocketFalso()}>
        <MenteDaIA />
      </ProvedorTempoReal>,
    );
    expect(await screen.findByText(/vou vender para 04:00/)).toBeInTheDocument();
    expect(await screen.findByTestId("ia-estatisticas")).toHaveTextContent("n = 40");
    expect(screen.getByTestId("ia-estatisticas")).toHaveTextContent("Wilson 95%");
    expect(screen.getByTestId("ia-estatisticas")).toHaveTextContent("53,76%");
    expect(await screen.findByTestId("ia-operacao")).toHaveTextContent("venda (papel)");
    expect(screen.getByTestId("ia-pesos")).toHaveTextContent("v3");
    expect(screen.getAllByText(/não validado/).length).toBeGreaterThan(0);
  });
});
