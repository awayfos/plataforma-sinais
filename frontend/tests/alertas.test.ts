import { describe, expect, it } from "vitest";
import { avaliarAlerta, type EstadoMercado } from "@/lib/alertas";
import type { AlertaUsuario } from "@/lib/api/tipos";
import { analiseTeste } from "./apoio/dados";

const base: AlertaUsuario = {
  id: "a1",
  simbolo: "BTCUSDT",
  tipo: "preco",
  parametros: { nivel: 100, sentido: "acima" },
  ativo: true,
  criado_em: 0,
  disparado_em: null,
};
const mercado = (m: Partial<EstadoMercado> = {}): EstadoMercado => ({
  preco: 101,
  precoAnterior: 99,
  analise: null,
  situacoes: null,
  ...m,
});

describe("avaliarAlerta", () => {
  it("preço: dispara só no cruzamento, nos dois sentidos", () => {
    expect(avaliarAlerta(base, mercado(), new Set())).toMatch(/cruzou acima/);
    expect(avaliarAlerta(base, mercado({ precoAnterior: 100.5 }), new Set())).toBeNull();
    const abaixo = { ...base, parametros: { nivel: 100, sentido: "abaixo" } };
    expect(avaliarAlerta(abaixo, mercado({ preco: 99, precoAnterior: 101 }), new Set())).toMatch(/cruzou abaixo/);
    expect(avaliarAlerta(base, mercado({ precoAnterior: null }), new Set())).toBeNull();
  });

  it("alerta inativo nunca dispara", () => {
    expect(avaliarAlerta({ ...base, ativo: false }, mercado(), new Set())).toBeNull();
  });

  it("situação: avisa uma vez por situação detectada, descritivo", () => {
    const a: AlertaUsuario = { ...base, tipo: "situacao", parametros: { variacao: null } };
    const situacoes = {
      simbolo: "BTCUSDT",
      t: 1,
      aviso: "x",
      itens: [
        { variacao: "S1", nome: "Exaustão", aponta_para: "baixa" as const, fundamento: "f", decisao_t: 10, ha_min: 0, nivel: null, conflito: false, confluencias: 0, historico: null },
      ],
    };
    const vistas = new Set<string>();
    const msg = avaliarAlerta(a, mercado({ situacoes }), vistas);
    expect(msg).toMatch(/situação detectada/);
    expect(msg).toMatch(/não é sinal/);
    expect(msg).not.toMatch(/compra|venda/i);
    expect(avaliarAlerta(a, mercado({ situacoes }), vistas)).toBeNull();
    expect(avaliarAlerta({ ...a, parametros: { variacao: "S2" } }, mercado({ situacoes }), new Set())).toBeNull();
  });

  it("região forte: só com 3+ toques e dentro da margem", () => {
    const a: AlertaUsuario = { ...base, tipo: "regiao", parametros: { margem_atr: 0.5 } };
    const analise = { ...analiseTeste, regioes: { resistencia: { preco: 43400, distancia_atr: 0.4, toques: 5 }, suporte: { preco: 43010, distancia_atr: 0.3, toques: 2 } } };
    const msg = avaliarAlerta(a, mercado({ analise }), new Set());
    expect(msg).toMatch(/resistência/);
    expect(msg).toMatch(/5 toques/);
    const longe = { ...analise, regioes: { ...analise.regioes, resistencia: { preco: 43400, distancia_atr: 1.4, toques: 5 } } };
    expect(avaliarAlerta(a, mercado({ analise: longe }), new Set())).toBeNull();
  });

  it("rompimento: só quando o evento é do último candle", () => {
    const a: AlertaUsuario = { ...base, tipo: "rompimento", parametros: {} };
    const novo = { ...analiseTeste, estrutura: { ...analiseTeste.estrutura, evento_ha_min: 0 } };
    const vistas = new Set<string>();
    expect(avaliarAlerta(a, mercado({ analise: novo }), vistas)).toMatch(/BOS de alta/);
    expect(avaliarAlerta(a, mercado({ analise: novo }), vistas)).toBeNull();
    const velho = { ...analiseTeste, estrutura: { ...analiseTeste.estrutura, evento_ha_min: 4 } };
    expect(avaliarAlerta(a, mercado({ analise: velho }), new Set())).toBeNull();
  });
});
