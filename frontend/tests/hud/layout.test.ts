import { describe, expect, it } from "vitest";
import { alternarCamada, alternarSecao, LAYOUT_HUD_PADRAO, lerLayoutHud, mesclarLayoutHud } from "@/lib/hud/layout";

describe("layout do HUD", () => {
  it("usa o padrão quando não há nada salvo ou o valor é inválido", () => {
    expect(lerLayoutHud(undefined)).toEqual(LAYOUT_HUD_PADRAO);
    expect(lerLayoutHud("lixo")).toEqual(LAYOUT_HUD_PADRAO);
    expect(lerLayoutHud({ camadas: { zonas: "sim" }, tema: "roxo", doca: "xyz" })).toEqual(LAYOUT_HUD_PADRAO);
  });

  it("aproveita só os campos válidos e completa o resto com o padrão", () => {
    const l = lerLayoutHud({ camadas: { zonas: false, pivos: true }, tema: "claro", docaAberta: false, secoes: { favoritos: false, x: 1 } });
    expect(l.camadas.zonas).toBe(false);
    expect(l.camadas.estrutura).toBe(LAYOUT_HUD_PADRAO.camadas.estrutura);
    expect(l.tema).toBe("claro");
    expect(l.docaAberta).toBe(false);
    expect(l.secoes.favoritos).toBe(false);
    expect("x" in l.secoes).toBe(false);
  });

  it("alterna camadas e seções sem mutar o original", () => {
    const a = alternarCamada(LAYOUT_HUD_PADRAO, "regimes");
    expect(a.camadas.regimes).toBe(!LAYOUT_HUD_PADRAO.camadas.regimes);
    expect(LAYOUT_HUD_PADRAO.camadas.regimes).toBe(false);
    const b = alternarSecao(a, "leitura");
    expect(b.secoes.leitura).toBe(!a.secoes.leitura);
  });

  it("mesclar devolve o parcial pronto para salvar dentro do layout do usuário", () => {
    const m = mesclarLayoutHud({ simbolo: "BTCUSDT" }, alternarCamada(LAYOUT_HUD_PADRAO, "zonas"));
    expect(m.simbolo).toBeUndefined();
    expect(m.hud?.camadas.zonas).toBe(!LAYOUT_HUD_PADRAO.camadas.zonas);
  });
});
