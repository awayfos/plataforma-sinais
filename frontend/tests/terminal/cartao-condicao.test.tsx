import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Secao } from "@/components/hud/Secao";
import { CartaoCondicao, DetalhesLeitura, LeituraIA, SinalValidadoBloco } from "@/components/terminal/LeituraSemaforo";
import type { Analise, EstadoCondicao } from "@/lib/api/tipos";
import { amplitudeTeste, analiseTeste, condicaoTeste, leituraTeste } from "../apoio/dados";

const comEstado = (estado: EstadoCondicao, preco = 48802.35): Analise => ({
  ...analiseTeste,
  preco,
  leitura: leituraTeste(condicaoTeste(estado)),
});

const PROIBIDO = /probabilidade|chance|taxa de acerto|opere|entre agora|entre aqui|melhor entrada|MISTO/i;

describe("Cartão de condição (semáforo)", () => {
  it.each([
    ["condicao_de_alta", "CONDIÇÃO DE ALTA", "condição de alta"],
    ["condicao_de_baixa", "CONDIÇÃO DE BAIXA", "condição de baixa"],
    ["esperar", "ESPERAR", "ESPERAR"],
    ["sem_condicao", "SEM CONDIÇÃO", "sem dados suficientes"],
  ] as const)("renderiza o estado %s com palavra, motivo, o que esperar e expiração", (estado, rotulo, expiracao) => {
    render(<CartaoCondicao analise={comEstado(estado)} />);
    const c = condicaoTeste(estado);
    expect(screen.getByTestId("cartao-condicao")).toHaveAttribute("data-estado", estado);
    expect(screen.getByTestId("condicao-estado")).toHaveTextContent(rotulo);
    expect(screen.getByTestId("condicao-subtitulo")).toHaveTextContent(c.subtitulo);
    expect(screen.getByTestId("condicao-motivo")).toHaveTextContent(c.motivo);
    expect(screen.getByTestId("condicao-esperar")).toHaveTextContent(c.o_que_esperar);
    expect(screen.getByTestId("condicao-expiracao")).toHaveTextContent("Para expiração de 5–15 min");
    expect(screen.getByTestId("condicao-expiracao")).toHaveTextContent(expiracao);
    expect(screen.getByTestId("condicao-aviso")).toHaveTextContent("Leitura descritiva — não é sinal");
  });

  it("nenhum estado usa MISTO, probabilidade, chance, opere ou entre agora", () => {
    for (const estado of ["condicao_de_alta", "condicao_de_baixa", "esperar", "sem_condicao"] as const) {
      const { unmount } = render(<CartaoCondicao analise={comEstado(estado)} />);
      expect(screen.getByTestId("cartao-condicao").textContent).not.toMatch(PROIBIDO);
      unmount();
    }
  });

  it("ESPERAR é apresentado como resultado positivo", () => {
    render(<CartaoCondicao analise={comEstado("esperar")} />);
    expect(screen.getByTestId("condicao-nota")).toHaveTextContent("Esperar agora é uma boa decisão");
  });

  it("é fixo no topo (sticky) e mostra preço e minuto fechado", () => {
    render(<CartaoCondicao analise={{ ...comEstado("esperar"), t: Date.parse("2026-11-25T13:30:00Z") }} />);
    const cartao = screen.getByTestId("cartao-condicao");
    expect(cartao.className).toMatch(/\bsticky\b/);
    expect(cartao.className).toMatch(/\btop-0\b/);
    expect(within(cartao).getAllByText("48.802,35").length).toBeGreaterThan(0);
    expect(screen.getByTestId("minuto-analise")).toHaveTextContent("10:30–10:31");
  });

  it("régua 1m 5m 15m 1h 4h 1D, com 4h e 1D em destaque", () => {
    render(<CartaoCondicao analise={comEstado("esperar")} />);
    const itens = within(screen.getByTestId("regua-tempos")).getAllByRole("listitem");
    expect(itens.map((i) => i.dataset.testid)).toEqual(["regua-1m", "regua-5m", "regua-15m", "regua-1h", "regua-4h", "regua-1D"]);
    expect(screen.getByTestId("regua-4h")).toHaveAttribute("data-peso", "maior");
    expect(screen.getByTestId("regua-1D")).toHaveAttribute("data-peso", "maior");
    expect(screen.getByTestId("regua-5m")).toHaveAttribute("data-peso", "menor");
    expect(screen.getByTestId("regua-4h").className).toMatch(/flex-\[1\.6\]/);
    expect(screen.getByTestId("regua-5m")).toHaveTextContent("alta");
    expect(screen.getByTestId("regua-15m")).toHaveTextContent("baixa");
    expect(screen.getByTestId("regua-1h")).toHaveTextContent("lateral");
  });

  it("régua com tempo sem dado diz 'sem dados', não lateral", () => {
    render(<CartaoCondicao analise={comEstado("sem_condicao")} />);
    expect(screen.getByTestId("regua-4h")).toHaveTextContent("sem dados");
    expect(screen.getByTestId("regua-4h")).not.toHaveTextContent("lateral");
  });

  it("checklist: ✓ cumprido, ✗ não cumprido e sem dados, cada um com texto", () => {
    render(<CartaoCondicao analise={comEstado("sem_condicao")} />);
    expect(screen.getByTestId("checklist-tendencia_15m")).toHaveAttribute("data-ok", "sim");
    expect(screen.getByTestId("checklist-tendencia_15m")).toHaveTextContent("Cumprido");
    expect(screen.getByTestId("checklist-rompimento")).toHaveAttribute("data-ok", "nao");
    expect(screen.getByTestId("checklist-rompimento")).toHaveTextContent("Não cumprido");
    expect(screen.getByTestId("checklist-volume")).toHaveAttribute("data-ok", "sem-dados");
    expect(screen.getByTestId("checklist-volume")).toHaveTextContent("sem dados");
    expect(screen.getByTestId("checklist-titulo")).toHaveTextContent("O que falta para uma condição clara");
    expect(screen.getByTestId("checklist-titulo")).not.toHaveTextContent("nada");
  });

  it("com todos os itens ✓, o título diz que não falta nada", () => {
    render(<CartaoCondicao analise={comEstado("condicao_de_baixa")} />);
    expect(screen.getByTestId("checklist-titulo")).toHaveTextContent("O que falta para uma condição clara: nada");
    expect(within(screen.getByTestId("checklist")).getAllByRole("listitem")).toHaveLength(5);
  });

  it("barra de preço usa as posições da API e mostra suporte, resistência e toques", () => {
    render(<CartaoCondicao analise={comEstado("esperar")} />);
    const barra = screen.getByTestId("barra-preco");
    expect(barra).toHaveTextContent("48.774,69 · 5 toques");
    expect(barra).toHaveTextContent("48.821,11 · 4 toques");
    expect(within(barra).getByRole("img")).toHaveAccessibleName(/dentro da faixa entre suporte 48\.774,69 e resistência 48\.821,11/);
  });

  it("sem faixa (regiões ausentes) mostra 'sem dados' em vez de inventar a barra", () => {
    render(<CartaoCondicao analise={comEstado("sem_condicao")} />);
    expect(screen.queryByTestId("barra-preco")).toBeNull();
    expect(screen.getByTestId("barra-preco-sem-dados")).toHaveTextContent("sem dados");
  });

  it("preço fora da faixa é dito em palavras", () => {
    const c = condicaoTeste("esperar");
    const analise = { ...analiseTeste, preco: 48900, leitura: leituraTeste({ ...c, faixa_preco: { ...c.faixa_preco!, situacao: "acima", preco_pct: 100 } }) };
    render(<CartaoCondicao analise={analise} />);
    expect(screen.getByTestId("barra-preco")).toHaveTextContent("Preço acima da resistência");
  });

  it("sem o semáforo na API: 'sem dados' e o aviso permanente", () => {
    render(<CartaoCondicao analise={{ ...analiseTeste, leitura: leituraTeste(null) }} />);
    expect(screen.getByTestId("condicao-estado")).toHaveTextContent("Condição: sem dados");
    expect(screen.getByTestId("condicao-aviso")).toHaveTextContent("Leitura descritiva — não é sinal");
  });
});

describe("Níveis de referência", () => {
  it("baixa: zona, confirmação e invalidação com distância em preço e ATR", () => {
    render(<CartaoCondicao analise={comEstado("condicao_de_baixa", 48766.1)} />);
    const bloco = screen.getByTestId("niveis-referencia");
    expect(within(bloco).getByTestId("nivel-zona")).toHaveTextContent("Zona de referência");
    expect(within(bloco).getByTestId("nivel-zona")).toHaveTextContent("48.774,69");
    expect(within(bloco).getByTestId("nivel-zona")).toHaveTextContent("a 8,59 do preço (1,72 ATR)");
    expect(within(bloco).getByTestId("nivel-zona")).toHaveTextContent("rompido há 5 min");
    expect(within(bloco).getByTestId("nivel-confirmacao")).toHaveTextContent("perda de 48.740,00 confirma a condição de baixa");
    expect(within(bloco).getByTestId("nivel-invalidacao")).toHaveTextContent("acima de 48.821,11 a condição de baixa deixa de valer");
  });

  it("alta: faixa de preços na zona", () => {
    render(<CartaoCondicao analise={comEstado("condicao_de_alta")} />);
    expect(screen.getByTestId("nivel-zona")).toHaveTextContent("48.774,69 – 48.790,00");
    expect(screen.getByTestId("nivel-confirmacao")).toHaveTextContent("rompimento de 48.821,11 confirma a condição de alta");
  });

  it("ESPERAR: o que ver acima e abaixo", () => {
    render(<CartaoCondicao analise={comEstado("esperar")} />);
    expect(screen.getByTestId("nivel-acima")).toHaveTextContent("acima de 48.821,11: condição de alta");
    expect(screen.getByTestId("nivel-abaixo")).toHaveTextContent("abaixo de 48.774,69: condição de baixa");
  });

  it("último toque que a API não tem aparece como 'sem dados'", () => {
    render(<CartaoCondicao analise={comEstado("esperar")} />);
    expect(screen.getByTestId("nivel-acima")).toHaveTextContent("último toque: sem dados");
  });

  it("SEM CONDIÇÃO: nenhum nível, só 'sem dados'", () => {
    render(<CartaoCondicao analise={comEstado("sem_condicao")} />);
    expect(screen.getByTestId("niveis-sem-dados")).toHaveTextContent("sem dados");
    expect(screen.queryByTestId("nivel-zona")).toBeNull();
  });

  it("nível ausente na API é omitido, nunca inventado; ATR ausente diz sem dados", () => {
    const c = condicaoTeste("condicao_de_baixa");
    const [zona, , invalidacao] = c.niveis.itens;
    const niveis = { ...c.niveis, itens: [{ ...zona!, distancia_atr: null }, invalidacao!] };
    render(<CartaoCondicao analise={{ ...analiseTeste, leitura: leituraTeste({ ...c, niveis }) }} />);
    expect(screen.queryByTestId("nivel-confirmacao")).toBeNull();
    expect(screen.getByTestId("nivel-zona")).toHaveTextContent("ATR: sem dados");
  });

  it("leva a microcópia 'Níveis de estrutura — não são sinal nem garantia'", () => {
    render(<CartaoCondicao analise={comEstado("condicao_de_baixa")} />);
    expect(screen.getByTestId("niveis-aviso")).toHaveTextContent("Níveis de estrutura — não são sinal nem garantia");
  });
});

describe("A favor / Contra", () => {
  it("mostra contagens e itens, sem probabilidade de acerto", () => {
    render(<LeituraIA leitura={leituraTeste()} />);
    expect(screen.getByTestId("leitura-a-favor-contagem")).toHaveTextContent("2");
    expect(screen.getByTestId("leitura-contra-contagem")).toHaveTextContent("1");
    expect(screen.getByTestId("leitura-a-favor")).toHaveTextContent("BOS de baixa há 23 min");
    expect(screen.getByTestId("leitura-vies")).toHaveTextContent("Viés vendedor fraco");
    expect(screen.getByTestId("leitura-confianca")).toHaveTextContent("Não é probabilidade de acerto");
  });

  it("lista vazia mostra — e contagem 0", () => {
    render(<LeituraIA leitura={{ ...leituraTeste(), pontos_contra: [] }} />);
    expect(screen.getByTestId("leitura-contra-contagem")).toHaveTextContent("0");
    expect(screen.getByTestId("leitura-contra")).toHaveTextContent("—");
  });

  it("mostra o alinhamento com o 4h/1D e a marca de contra a tendência maior", () => {
    render(<LeituraIA leitura={{ ...leituraTeste(), alinhamento: "contra", contra_tendencia_maior: true }} />);
    expect(screen.getByTestId("leitura-alinhamento")).toHaveTextContent("Tendência maior (4h/1D): contra");
    expect(screen.getByTestId("leitura-alinhamento")).toHaveTextContent("leitura contra a tendência maior");
  });

  it("sem alinhamento (servidor antigo ou sem 4h/1D) não mostra a linha", () => {
    render(<LeituraIA leitura={{ ...leituraTeste(), alinhamento: null }} />);
    expect(screen.queryByTestId("leitura-alinhamento")).toBeNull();
  });
});

describe("Bloco 'Sinal validado'", () => {
  it("sem estratégia aprovada (estado real do backend): trancado", () => {
    render(<SinalValidadoBloco sinal={{ aprovada: false, estrategias: [] }} />);
    expect(screen.getByTestId("sinal-validado")).toHaveAttribute("data-aprovada", "false");
    expect(screen.getByTestId("sinal-validado-texto")).toHaveTextContent("Nenhuma estratégia aprovada ainda");
  });

  it("com estratégia aprovada não diz que não há nenhuma", () => {
    render(<SinalValidadoBloco sinal={{ aprovada: true, estrategias: ["v7"] }} />);
    expect(screen.getByTestId("sinal-validado")).toHaveAttribute("data-aprovada", "true");
    expect(screen.getByTestId("sinal-validado-texto")).not.toHaveTextContent("Nenhuma estratégia aprovada");
    expect(screen.getByTestId("sinal-validado-texto")).toHaveTextContent("1 estratégia aprovada");
  });

  it("sem o campo na API: 'sem dados', nunca um valor fixo", () => {
    render(<SinalValidadoBloco sinal={null} />);
    expect(screen.getByTestId("sinal-validado")).toHaveAttribute("data-aprovada", "sem-dados");
    expect(screen.getByTestId("sinal-validado-texto")).toHaveTextContent("sem dados");
    expect(screen.getByTestId("sinal-validado-texto")).not.toHaveTextContent("Nenhuma estratégia");
  });
});

describe("Detalhes", () => {
  it("mostra regiões, estrutura, volume e fluxo e pullback (recuo raso corrigido)", () => {
    render(<DetalhesLeitura condicao={condicaoTeste("esperar")} />);
    const d = screen.getByTestId("detalhes-leitura");
    expect(d).toHaveTextContent("Regiões:");
    expect(d).toHaveTextContent("Estrutura: BOS de baixa há 23 min.");
    expect(d).toHaveTextContent("Volume e fluxo:");
    expect(d).toHaveTextContent("Pullback: de baixa no 15m — recuo raso (5%), abaixo de 23,6%.");
    expect(d).not.toHaveTextContent("perto de 23,6%");
  });

  it("sem o semáforo: sem dados", () => {
    render(<DetalhesLeitura condicao={null} />);
    expect(screen.getByText(/Detalhes: sem dados/)).toBeInTheDocument();
  });

  it("recolhido: o botão avisa e o conteúdo fica oculto", () => {
    render(
      <Secao titulo="Detalhes" aberta={false} aoAlternar={() => {}}>
        <DetalhesLeitura condicao={condicaoTeste("esperar")} />
      </Secao>,
    );
    expect(screen.getByRole("button", { name: /Detalhes/ })).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByTestId("detalhes-leitura")).not.toBeVisible();
  });
});

describe("Próximo candle (amplitude, só magnitude)", () => {
  it("calibrando: mostra a magnitude e 'calibrando (n<300)'", () => {
    render(<CartaoCondicao analise={{ ...comEstado("esperar"), amplitude: amplitudeTeste(false) }} />);
    const cinco = screen.getByTestId("amplitude-5m");
    expect(cinco).toHaveAttribute("data-calibrado", "false");
    expect(cinco).toHaveTextContent("Próximo candle (5m): amplitude esperada ±US$ 38 · volatilidade baixa · calibrando (n<300)");
    expect(screen.getByTestId("amplitude-1m")).toBeInTheDocument();
    expect(screen.getByTestId("amplitude-15m")).toBeInTheDocument();
    expect(screen.getByTestId("amplitude-aviso")).toHaveTextContent("Só a magnitude");
  });

  it("calibrado: mostra a cobertura dos últimos 30 dias", () => {
    render(<CartaoCondicao analise={{ ...comEstado("esperar"), amplitude: amplitudeTeste(true) }} />);
    const cinco = screen.getByTestId("amplitude-5m");
    expect(cinco).toHaveAttribute("data-calibrado", "true");
    expect(cinco).toHaveTextContent("intervalo de 80% acertou 79% (30d)");
    expect(cinco).not.toHaveTextContent("calibrando");
    expect(cinco).toHaveTextContent("Intervalo de 50%: US$ 23–61");
    expect(cinco).toHaveTextContent("de 80%: US$ 11–84");
  });

  it("sem amplitude na API: 'sem dados', nunca um valor inventado", () => {
    render(<CartaoCondicao analise={{ ...comEstado("esperar"), amplitude: null }} />);
    expect(screen.getByTestId("amplitude-sem-dados")).toHaveTextContent("sem dados");
    expect(screen.queryByTestId("amplitude-5m")).toBeNull();
  });

  it("só magnitude: sem direção, probabilidade ou chance no bloco", () => {
    render(<CartaoCondicao analise={{ ...comEstado("esperar"), amplitude: amplitudeTeste(true) }} />);
    const bloco = screen.getByTestId("amplitude-proximo-candle").textContent ?? "";
    expect(bloco).not.toMatch(/probabilidade|chance|compra|venda|sobe|cai|alta de|baixa de/i);
  });

  it("a dica de movimento pequeno chega no motivo do ESPERAR (texto da API)", () => {
    const c = condicaoTeste("esperar", { motivo: "Sem direção clara nos tempos gráficos. Movimento esperado pequeno — fechamento perto da entrada." });
    render(<CartaoCondicao analise={{ ...analiseTeste, leitura: leituraTeste(c) }} />);
    expect(screen.getByTestId("condicao-motivo")).toHaveTextContent("Movimento esperado pequeno — fechamento perto da entrada.");
  });
});
