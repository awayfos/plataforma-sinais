import { describe, expect, it } from "vitest";
import type { Desenho } from "@/lib/api/tipos";
import { HistoricoDesenhos, MAX_TEXTO, aplicarEstilo, limitarTexto, mesmaLista, tempoDoIndice, textoFinal, validarDesenhos } from "@/lib/grafico/desenhos";

const A = { t: 1_000, preco: 100 };

describe("QA desenhos: texto", () => {
  it("o limite conta pontos de código e não corta emoji ao meio", () => {
    const s = limitarTexto("😀".repeat(MAX_TEXTO + 5));
    expect(Array.from(s)).toHaveLength(MAX_TEXTO);
    expect(JSON.parse(JSON.stringify(s))).toBe(s);
    expect(/[\ud800-\udbff](?![\udc00-\udfff])/.test(s)).toBe(false);
  });
  it("mantém acentos e troca quebras de linha por espaço", () => {
    expect(limitarTexto("Ação\nem\r\nalta\tagora")).toBe("Ação em alta agora");
  });
  it("texto vazio ou só espaços mantém o anterior (ou o padrão)", () => {
    expect(textoFinal("   ", "Resistência")).toBe("Resistência");
    expect(textoFinal("", "")).toBe("Texto");
    expect(textoFinal("  novo  ", "x")).toBe("novo");
  });
  it("o layout nunca devolve anotação em branco nem texto longo demais", () => {
    const [vazio, longo] = validarDesenhos([
      { id: "a", tipo: "texto", a: A, texto: "" },
      { id: "b", tipo: "texto", a: A, texto: "😀".repeat(500) },
    ]) as Extract<Desenho, { tipo: "texto" }>[];
    expect(vazio!.texto).toBe("Texto");
    expect(Array.from(longo!.texto)).toHaveLength(MAX_TEXTO);
  });
  it("<script> segue como texto simples (nada é interpretado)", () => {
    const [d] = validarDesenhos([{ id: "a", tipo: "texto", a: A, texto: "<img src=x onerror=alert(1)>" }]) as Extract<Desenho, { tipo: "texto" }>[];
    expect(d!.texto).toBe("<img src=x onerror=alert(1)>");
  });
});

describe("QA desenhos: histórico e âncoras", () => {
  it("ocultar e reexibir não zera o desfazer (layout descarta oculto:false)", () => {
    const base: Desenho = { id: "1", tipo: "linha", preco: 10 };
    const comFalse: Desenho[] = [{ ...base, oculto: false }];
    expect(mesmaLista(comFalse, validarDesenhos(comFalse))).toBe(true);
    const h = new HistoricoDesenhos([base]);
    h.aplicar([{ ...base, oculto: true }]);
    h.aplicar(comFalse);
    expect(mesmaLista(h.lista, validarDesenhos(h.lista))).toBe(true);
    expect(h.podeDesfazer).toBe(true);
  });
  it("a ordem das chaves não conta como mudança externa", () => {
    const a: Desenho = { id: "1", tipo: "linha", preco: 10, bloqueado: true, oculto: true };
    expect(mesmaLista([a], validarDesenhos([a]))).toBe(true);
    const b = aplicarEstilo(a, { cor: "#ffffff" });
    expect(mesmaLista([b], validarDesenhos([b]))).toBe(true);
  });
  it("mudança real de conteúdo é detectada", () => {
    expect(mesmaLista([{ id: "1", tipo: "linha", preco: 10 }], [{ id: "1", tipo: "linha", preco: 11 }])).toBe(false);
  });
  it("tempoDoIndice extrapola à esquerda do histórico e à direita da última barra", () => {
    const t = [1000, 1060, 1120];
    expect(tempoDoIndice(t, 1, 60)).toBe(1060);
    expect(tempoDoIndice(t, -3, 60)).toBe(820);
    expect(tempoDoIndice(t, 3, 60)).toBe(1180);
    expect(tempoDoIndice(t, 6, 60)).toBe(1360);
  });
});
