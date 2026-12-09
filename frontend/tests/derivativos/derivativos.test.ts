import { describe, expect, it } from "vitest";
import {
  MSG_SEM_DADOS,
  formatarFunding,
  formatarRazao,
  formatarUsd,
  formatarVariacao,
  idadeSegundos,
  rotuloIdade,
  segundosAteFunding,
  blocoValido,
  rotuloCobertura,
} from "@/lib/derivativos";

describe("idade e frescor", () => {
  it("soma o tempo desde o recebimento à idade informada pelo servidor", () => {
    expect(idadeSegundos(3, 10_000, 14_500)).toBe(7);
    expect(idadeSegundos(0, 10_000, 9_000)).toBe(0); // relógio local voltou: nunca negativa
  });
  it("rótulo 'atualizado há X s'", () => {
    expect(rotuloIdade(5)).toBe("atualizado há 5 s");
    expect(rotuloIdade(125)).toBe("atualizado há 2 min");
    expect(rotuloIdade(7200)).toBe("atualizado há 2 h");
  });
  it("bloco ausente ou velho demais é inválido", () => {
    expect(blocoValido(null, 100, 0, 0)).toBe(false);
    expect(blocoValido({ atualizado_ha_s: 10 }, 180, 0, 0)).toBe(true);
    expect(blocoValido({ atualizado_ha_s: 10 }, 180, 0, 200_000)).toBe(false);
  });
  it("mensagem de dado ausente é a combinada", () => {
    expect(MSG_SEM_DADOS).toBe("Sem dados da Binance Futures no momento");
  });
});

describe("formatação pt-BR", () => {
  it("funding em %", () => {
    expect(formatarFunding(0.0001)).toBe("0,0100%");
    expect(formatarFunding(-0.000213)).toBe("-0,0213%");
  });
  it("USD compacto", () => {
    expect(formatarUsd(1_234_567)).toBe("US$ 1,23 mi");
    expect(formatarUsd(98_500)).toBe("US$ 98,5 mil");
    expect(formatarUsd(0)).toBe("US$ 0");
  });
  it("variação com sinal explícito e nulo vira traço", () => {
    expect(formatarVariacao(1.234)).toBe("+1,23%");
    expect(formatarVariacao(-0.5)).toBe("-0,50%");
    expect(formatarVariacao(null)).toBe("—");
  });
  it("razão long/short com 2 casas", () => {
    expect(formatarRazao(1.8)).toBe("1,80");
  });
});

describe("contagem até o próximo funding", () => {
  it("desconta o tempo local desde o recebimento e não fica negativa", () => {
    expect(segundosAteFunding(600, 1_000, 31_000)).toBe(570);
    expect(segundosAteFunding(10, 1_000, 91_000)).toBe(0);
  });
});

describe("cobertura das janelas", () => {
  it("completa não tem rótulo; parcial diz quanto cobre", () => {
    expect(rotuloCobertura(3600, 3600)).toBeNull();
    expect(rotuloCobertura(3600, 1800)).toBe("parcial (últimos 30 min)");
    expect(rotuloCobertura(86400, 5 * 3600)).toBe("parcial (últimas 5 h)");
    expect(rotuloCobertura(3600, 20)).toBe("parcial (menos de 1 min)");
  });
});
