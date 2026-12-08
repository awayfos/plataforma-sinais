import { describe, expect, it } from "vitest";
import type { Sinal, SinalAoVivo } from "@/lib/api/tipos";
import { MARGEM_JANELA_MS } from "@/lib/relogio";
import {
  MOTIVO_ESPERAR_PADRAO,
  MOTIVO_JANELA_ENCERRADA,
  cartaoSimples,
  faixaDePreco,
  motivoEsperar,
  novosSinais,
  ultimosLiquidados,
} from "@/lib/simples";

const T = 1_800_000_000_000;
const esperar = (motivo = ""): Sinal => ({ expiracao: "5m", direcao: "AGUARDAR", probabilidade: null, n_validacao: null, motivo, janela_ate: null, invalidacao: null, modelo: null });
const venda: Sinal = {
  expiracao: "15m",
  direcao: "VENDA",
  probabilidade: null,
  n_validacao: null,
  motivo: "Sinal da estratégia aprovada x",
  janela_ate: T + 600_000,
  invalidacao: null,
  modelo: "x",
  tolerancia_preco: 15,
  preco_referencia: "60255",
  vencimento_t: T + 900_000,
};

describe("cartaoSimples", () => {
  it("AGUARDAR vira ESPERAR com o texto padrão (mensagens internas de modelo/motor não aparecem)", () => {
    expect(cartaoSimples(esperar("Nenhum modelo validado para esta expiração"), T)).toMatchObject({ acao: "ESPERAR", motivo: MOTIVO_ESPERAR_PADRAO, rotulo: "5 min" });
    expect(cartaoSimples(esperar("Modelo validado, mas o motor de sinais ao vivo ainda não está ativo"), T).motivo).toBe(MOTIVO_ESPERAR_PADRAO);
    expect(cartaoSimples(esperar(""), T).motivo).toBe(MOTIVO_ESPERAR_PADRAO);
  });

  it("usa o motivo do backend quando ele é uma frase própria", () => {
    expect(motivoEsperar("Mercado lateral, sem direção clara")).toBe("Mercado lateral, sem direção clara");
  });

  it("VENDA dentro da janela vira VENDER com faixa, limite de entrada e vencimento", () => {
    const c = cartaoSimples(venda, T);
    expect(c).toMatchObject({ acao: "VENDER", faixa: { de: 60240, ate: 60270 }, entreAte: T + 600_000 - MARGEM_JANELA_MS, vencimento: T + 900_000 });
  });

  it("COMPRA vira COMPRAR; sem vencimento do servidor não inventa um", () => {
    const c = cartaoSimples({ ...venda, direcao: "COMPRA", vencimento_t: undefined }, T);
    expect(c.acao).toBe("COMPRAR");
    expect(c.vencimento).toBeNull();
  });

  it("janela vencida (relógio do servidor) volta a ESPERAR", () => {
    expect(cartaoSimples(venda, T + 600_000 - MARGEM_JANELA_MS + 1)).toMatchObject({ acao: "ESPERAR", motivo: MOTIVO_JANELA_ENCERRADA });
    expect(cartaoSimples({ ...venda, janela_ate: null }, T).acao).toBe("ESPERAR");
  });

  it("faixa sem tolerância é só o preço de referência", () => {
    expect(faixaDePreco("100.5", null)).toEqual({ de: 100.5, ate: 100.5 });
    expect(faixaDePreco(null, 3)).toBeNull();
  });
});

describe("novosSinais (aviso)", () => {
  it("avisa uma vez por sinal e ignora ESPERAR e janela vencida", () => {
    const vistos = new Set<string>();
    expect(novosSinais("BTCUSDT", [esperar(), venda], T, vistos)).toHaveLength(1);
    expect(novosSinais("BTCUSDT", [esperar(), venda], T, vistos)).toHaveLength(0);
    expect(novosSinais("BTCUSDT", [{ ...venda, expiracao: "30m" }], T + 700_000, new Set())).toHaveLength(0);
  });
});

describe("ultimosLiquidados", () => {
  const base = { estrategia: "x", simbolo: "BTCUSDT", expiracao: "15m", modo: "publico", janela_ate: 0, preco_referencia: "1", tolerancia: null, vencimento_t: 0, entrada_t: 0, preco_entrada: null, preco_final: null, liquidado_em: null } as const;
  const linha = (id: string, resultado: SinalAoVivo["resultado"], decisao_t: number, modo: "publico" | "sombra" = "publico"): SinalAoVivo => ({ ...base, id, direcao: "COMPRA", decisao_t, resultado, modo });
  it("só públicos com WIN/LOSS, do mais novo ao mais antigo", () => {
    const r = ultimosLiquidados([linha("a", "WIN", 1), linha("b", null, 5), linha("c", "LOSS", 3), linha("d", "EMPATE", 4), linha("e", "WIN", 9, "sombra")]);
    expect(r.map((x) => x.id)).toEqual(["c", "a"]);
  });
});
