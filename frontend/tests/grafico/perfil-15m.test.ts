import { describe, expect, it } from "vitest";
import { PERFIL_15M, perfilPadrao15m, resolverIndicadores, migrarLegado } from "@/lib/grafico/indicadores/migracao";
import { validarInstancias } from "@/lib/grafico/indicadores/instancias";

describe("perfil padrão 15m", () => {
  it("tem EMA 9 e 21, VWAP, RSI 14 e Bollinger 20/2 oculto", () => {
    const p = perfilPadrao15m();
    expect(p.map((i) => i.tipo)).toEqual(["ema", "ema", "vwap", "rsi", "bollinger"]);
    expect(p[0]!.entradas.periodo).toBe(9);
    expect(p[1]!.entradas.periodo).toBe(21);
    expect(p[3]!.entradas.periodo).toBe(14);
    expect(p[4]!.entradas).toMatchObject({ periodo: 20, desvios: 2 });
    expect(p[4]!.oculto).toBe(true);
    expect(p.filter((i) => i.oculto)).toHaveLength(1);
  });
  it("passa pela validação e devolve cópias independentes", () => {
    expect(validarInstancias(PERFIL_15M)).toHaveLength(5);
    const a = perfilPadrao15m();
    a[0]!.entradas.periodo = 99;
    expect(perfilPadrao15m()[0]!.entradas.periodo).toBe(9);
  });
});

describe("resolverIndicadores", () => {
  it("usuário novo (layout vazio) recebe o perfil 15m", () => {
    expect(resolverIndicadores({}).instancias.map((i) => i.tipo)).toEqual(["ema", "ema", "vwap", "rsi", "bollinger"]);
    expect(resolverIndicadores({ desenhos: {}, tempo: "5m" }).origem).toBe("perfil15m");
  });
  it("nunca sobrescreve instâncias salvas, nem a lista vazia", () => {
    const salvo = [{ id: "a", tipo: "sma", entradas: { periodo: 50 } }];
    const r = resolverIndicadores({ instanciasIndicadores: salvo, indicadoresMigrados: true });
    expect(r.instancias).toHaveLength(1);
    expect(r.instancias[0]!.tipo).toBe("sma");
    expect(r.origem).toBe("salvo");
    expect(resolverIndicadores({ instanciasIndicadores: [], indicadoresMigrados: true }).instancias).toEqual([]);
  });
  it("migra o estado legado salvo em instâncias, com períodos e cores", () => {
    const r = resolverIndicadores({
      indicadores: { ema: true, bollinger: true, vwap: false, rsi: false, macd: true },
      configIndicadores: { emaRapida: 5, emaLenta: 50, bbPeriodo: 10, bbDesvios: 2.5, macdRapida: 8, macdLenta: 17, macdSinal: 5, cores: { emaRapida: "#112233" } },
    });
    expect(r.origem).toBe("legado");
    expect(r.instancias.map((i) => [i.tipo, i.entradas.periodo ?? i.entradas.rapida])).toEqual([
      ["ema", 5],
      ["ema", 50],
      ["bollinger", 10],
      ["macd", 8],
    ]);
    expect(r.instancias[0]!.estilo.cores.ema).toBe("#112233");
    expect(r.instancias[2]!.entradas.desvios).toBe(2.5);
    expect(r.instancias[3]!.entradas).toMatchObject({ lenta: 17, sinal: 5 });
  });
  it("legado com tudo desligado vira lista vazia, não perfil 15m", () => {
    const r = resolverIndicadores({ indicadores: { ema: false, bollinger: false, vwap: false, rsi: false, macd: false } });
    expect(r.instancias).toEqual([]);
  });
  it("legado parcial usa os padrões antigos (EMA e RSI ligados)", () => {
    expect(resolverIndicadores({ indicadores: { vwap: true } }).instancias.map((i) => i.tipo)).toEqual(["ema", "ema", "vwap", "rsi"]);
  });
  it("instâncias salvas sem chave legada: os padrões antigos (EMA e RSI, com períodos customizados) são migrados", () => {
    const salvo = [{ id: "x", tipo: "sma", entradas: { periodo: 50 } }];
    const r = resolverIndicadores({ instanciasIndicadores: salvo, configIndicadores: { emaRapida: 12, emaLenta: 26, rsiPeriodo: 7 } });
    expect(r.instancias.map((i) => [i.tipo, i.entradas.periodo])).toEqual([["sma", 50], ["ema", 12], ["ema", 26], ["rsi", 7]]);
    const sem = resolverIndicadores({ instanciasIndicadores: salvo });
    expect(sem.instancias.map((i) => i.tipo)).toEqual(["sma", "ema", "ema", "rsi"]);
    expect(sem.origem).toBe("salvo+legado");
  });
  it("migrado: não reacrescenta o legado (o usuário pode ter removido)", () => {
    const r = resolverIndicadores({ instanciasIndicadores: [], indicadoresMigrados: true });
    expect(r.instancias).toEqual([]);
    expect(r.pendentes).toBe(0);
  });
  it("dedupe contra instância equivalente já salva", () => {
    const salvo = [{ id: "x", tipo: "ema", entradas: { periodo: 12 } }];
    const r = resolverIndicadores({ instanciasIndicadores: salvo, configIndicadores: { emaRapida: 12, emaLenta: 26 } });
    expect(r.instancias.map((i) => i.entradas.periodo)).toEqual([12, 26, 14]);
  });
  it("19 instâncias + EMA e RSI legados: nada se perde (cabe 1, o resto fica pendente)", () => {
    const salvo = Array.from({ length: 19 }, (_, i) => ({ id: `s${i}`, tipo: "sma", entradas: { periodo: i + 2 } }));
    const r = resolverIndicadores({ instanciasIndicadores: salvo });
    expect(r.instancias).toHaveLength(20);
    expect(r.pendentes).toBe(2);
  });
  it("legado ligado junto de instâncias salvas é acrescentado sem duplicar", () => {
    const salvo = [{ id: "x", tipo: "rsi", entradas: { periodo: 14 } }];
    const r = resolverIndicadores({ instanciasIndicadores: salvo, indicadores: { ema: false, rsi: true, vwap: true, bollinger: false, macd: false } });
    expect(r.instancias.map((i) => i.tipo)).toEqual(["rsi", "vwap"]);
    expect(r.pendentes).toBe(0);
    expect(r.origem).toBe("salvo+legado");
  });
  it("ids das instâncias migradas são estáveis", () => {
    const l = { indicadores: { ema: true } };
    expect(resolverIndicadores(l).instancias.map((i) => i.id)).toEqual(resolverIndicadores(l).instancias.map((i) => i.id));
  });
  it("migrarLegado com entrada inválida cai nos padrões antigos (EMA e RSI)", () => {
    expect(migrarLegado(undefined, null).map((i) => i.tipo)).toEqual(["ema", "ema", "rsi"]);
    expect(migrarLegado("x", 3).map((i) => i.tipo)).toEqual(["ema", "ema", "rsi"]);
  });
});
