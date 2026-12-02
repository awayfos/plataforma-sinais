// Dados SIMULADOS de teste (nenhum sinal real).
import { describe, expect, it } from "vitest";
import type { SinalAoVivo } from "@/lib/api/tipos";
import { marcacoesDeSinais } from "@/lib/marcadores";

const T = Date.UTC(2026, 10, 30, 15, 0, 0); // 12:00 em Brasília
const base: SinalAoVivo = {
  id: "s1", estrategia: "modelo_v2:v1", simbolo: "BTCUSDT", expiracao: "15m", direcao: "VENDA",
  modo: "publico", decisao_t: T, janela_ate: T + 5 * 60_000, preco_referencia: "43120.55",
  tolerancia: "12.5", vencimento_t: T + 15 * 60_000, entrada_t: T + 5_000, preco_entrada: null, preco_final: null,
  resultado: null, liquidado_em: null,
};

describe("marcações dos sinais no gráfico", () => {
  it("sinal ativo: entrada no candle e no preço, linha de entrada e vertical do vencimento", () => {
    const m = marcacoesDeSinais([base], "1m");
    expect(m.marcadores).toHaveLength(1);
    const [e] = m.marcadores;
    expect(e).toMatchObject({ preco: 43120.55, forma: "arrowDown", texto: "VENDA 15 min", cor: "baixa" });
    expect(e!.time).toBe(T / 1000 - 3 * 3600); // eixo em Brasília
    expect(m.linhasEntrada).toEqual([{ preco: 43120.55, titulo: "Entrada VENDA", cor: "baixa" }]);
    expect(m.verticais).toEqual([{ time: (T + 15 * 60_000) / 1000 - 3 * 3600, rotulo: "Vence 12:15", cor: "ouro" }]);
  });

  it("sinal liquidado: marca o resultado no vencimento e no preço final, sem linha de entrada", () => {
    const m = marcacoesDeSinais([{ ...base, resultado: "WIN", preco_final: "43000", liquidado_em: T + 16 * 60_000 }], "5m");
    expect(m.linhasEntrada).toEqual([]);
    const r = m.marcadores.find((x) => x.texto === "WIN")!;
    expect(r).toMatchObject({ preco: 43000, forma: "circle", cor: "alta" });
    expect(r.time).toBe((T + 15 * 60_000) / 1000 - 3 * 3600);
    expect(m.marcadores.map((x) => x.texto)).toEqual(["VENDA 15 min", "WIN"]);
  });

  it("alinha ao candle do tempo gráfico e ordena por tempo; outros ativos ficam fora pelo chamador", () => {
    const outro = { ...base, id: "s0", decisao_t: T - 7 * 60_000, direcao: "COMPRA" as const, resultado: "LOSS" as const, preco_final: "1" };
    const m = marcacoesDeSinais([base, outro], "15m");
    const tempos = m.marcadores.map((x) => x.time);
    expect([...tempos].sort((a, b) => a - b)).toEqual(tempos);
    expect(m.marcadores[0]!.time % 900).toBe(0);
    expect(m.marcadores.find((x) => x.texto === "LOSS")!.cor).toBe("baixa");
  });
});
