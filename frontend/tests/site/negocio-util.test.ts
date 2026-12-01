import { describe, expect, it } from "vitest";
import { descreverDuracao, precoMensalCentavos, tokenDoFragmento } from "@/lib/api/negocio";

describe("utilitários do negócio", () => {
  it("lê o token só do fragmento e recusa lixo", () => {
    expect(tokenDoFragmento("#token=abcDEF_123-xyz")).toBe("abcDEF_123-xyz");
    expect(tokenDoFragmento("")).toBeNull();
    expect(tokenDoFragmento("#token=curto")).toBeNull();
    expect(tokenDoFragmento("#token=<script>alert(1)</script>")).toBeNull();
  });

  it("preço mensal equivalente e nome do período", () => {
    expect(precoMensalCentavos({ preco_centavos: 36000, duracao_dias: 360 })).toBe(3000);
    expect(descreverDuracao(30)).toBe("mensal");
    expect(descreverDuracao(365)).toBe("anual");
    expect(descreverDuracao(45)).toBe("45 dias");
  });
});
