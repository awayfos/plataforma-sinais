import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PainelAnalise } from "@/components/terminal/PainelAnalise";
import { analiseTeste } from "../apoio/dados";

describe("PainelAnalise", () => {
  it("mostra as frases do resumo", () => {
    render(<PainelAnalise analise={analiseTeste} modo="essencial" aberto />);
    for (const frase of analiseTeste.resumo) expect(screen.getByText(frase)).toBeInTheDocument();
  });

  it("resistência tocada 3+ vezes é difícil de romper; suporte com 2 toques não", () => {
    render(<PainelAnalise analise={analiseTeste} modo="essencial" aberto />);
    const res = screen.getByTestId("regiao-resistencia");
    expect(res).toHaveTextContent("difícil de romper");
    expect(res).toHaveTextContent("5 toques");
    expect(screen.getByTestId("regiao-suporte")).not.toHaveTextContent("difícil de romper");
  });

  it("tendência por tempo gráfico em texto (não só cor)", () => {
    render(<PainelAnalise analise={analiseTeste} modo="essencial" aberto />);
    expect(screen.getByTestId("tendencia-1m")).toHaveTextContent("Alta");
    expect(screen.getByTestId("tendencia-15m")).toHaveTextContent("Lateral");
    expect(screen.getByTestId("tendencia-1h")).toHaveTextContent("Baixa");
  });

  it("tempo gráfico ausente na análise mostra — e não Lateral", () => {
    const { "1h": _omitido, ...semUmaHora } = analiseTeste.tendencia;
    void _omitido;
    const analise = { ...analiseTeste, tendencia: semUmaHora as typeof analiseTeste.tendencia };
    render(<PainelAnalise analise={analise} modo="essencial" aberto />);
    expect(screen.getByTestId("tendencia-1h")).toHaveTextContent("—");
    expect(screen.getByTestId("tendencia-1h")).not.toHaveTextContent("Lateral");
  });

  it("valores nulos da análise aparecem como — sem quebrar", () => {
    const analise = {
      ...analiseTeste,
      forca_tendencia: null,
      volume: { relativo: null, pressao_compradora: null },
      indicadores: { rsi: null, macd_hist: null, estoc_k: null, bb_pct: null, atr: null },
      price_action: { impulso: null, desaceleracao: null, lateral: false },
    };
    render(<PainelAnalise analise={analise} modo="avancado" aberto />);
    expect(screen.getByTestId("volume-relativo")).toHaveTextContent("—");
    expect(screen.getByTestId("pressao-compradora")).toHaveTextContent("—");
    expect(screen.queryByRole("img", { name: /Compradores/ })).toBeNull();
    expect(screen.getByText("RSI").closest("div")).toHaveTextContent("—");
    expect(screen.queryByText(/NaN/)).toBeNull();
  });

  it("t é a abertura do último candle de 1m fechado: mostra o intervalo do minuto", () => {
    render(<PainelAnalise analise={{ ...analiseTeste, t: Date.parse("2026-11-25T13:30:00Z") }} modo="essencial" aberto />);
    expect(screen.getByTestId("minuto-analise")).toHaveTextContent("10:30–10:31");
  });

  it("evento de estrutura legível", () => {
    render(<PainelAnalise analise={analiseTeste} modo="essencial" aberto />);
    expect(screen.getByText(/Rompimento de estrutura para cima/)).toBeInTheDocument();
  });

  it("modo Essencial esconde os indicadores; Avançado mostra", () => {
    const { rerender } = render(<PainelAnalise analise={analiseTeste} modo="essencial" aberto />);
    expect(screen.queryByText("RSI")).toBeNull();
    rerender(<PainelAnalise analise={analiseTeste} modo="avancado" aberto />);
    expect(screen.getByText("RSI")).toBeInTheDocument();
    expect(screen.getByText("61,2")).toBeInTheDocument();
  });

  it("mercado fechado não mostra análise", () => {
    render(<PainelAnalise analise={null} modo="essencial" aberto={false} />);
    expect(screen.getByText(/Mercado fechado/)).toBeInTheDocument();
  });

  it("pressão: parcela compradora de 0 a 100% com linha de 50% e rótulo, nunca negativa", () => {
    const analise = { ...analiseTeste, volume: { relativo: 1, pressao_compradora: -0.17, parcela_compradora: 0.415 } };
    render(<PainelAnalise analise={analise} modo="essencial" aberto />);
    expect(screen.getByTestId("pressao-compradora")).toHaveTextContent("Compradores 42%");
    expect(screen.getByTestId("pressao-compradora")).not.toHaveTextContent("-");
    expect(screen.getByTestId("pressao-rotulo")).toHaveTextContent("vendedores dominando");
    expect(screen.getByTestId("linha-50")).toBeInTheDocument();
  });

  it("payload antigo (só o saldo -1..1) também vira parcela 0–100%", () => {
    const analise = { ...analiseTeste, volume: { relativo: 1, pressao_compradora: -0.17 } };
    render(<PainelAnalise analise={analise} modo="essencial" aberto />);
    expect(screen.getByTestId("pressao-compradora")).toHaveTextContent("Compradores 42%");
  });

  it("impulso e desaceleração aparecem como uma frase só", () => {
    const analise = { ...analiseTeste, price_action: { impulso: 0.9, desaceleracao: -0.3, lateral: false } };
    render(<PainelAnalise analise={analise} modo="essencial" aberto />);
    expect(screen.getByTestId("fase-price-action")).toHaveTextContent("Impulso forte perdendo força");
    expect(screen.queryByText("Desacelerando")).toBeNull();
  });

  it("ADX diz de qual tempo gráfico é", () => {
    render(<PainelAnalise analise={{ ...analiseTeste, forca_tendencia_tempo: "1m" }} modo="avancado" aberto />);
    expect(screen.getByText(/Força \(ADX do 1m\)/)).toBeInTheDocument();
  });

  it("S/R colados viram uma faixa de consolidação, sem dois 'difícil de romper'", () => {
    const analise = {
      ...analiseTeste,
      regioes: {
        resistencia: { preco: 47429.54, distancia_atr: 0.4, toques: 7 },
        suporte: { preco: 47393.79, distancia_atr: 0.4, toques: 7 },
        faixa: { inferior: 47393.79, superior: 47429.54, largura_atr_15m: 0.3, toques_inferior: 7, toques_superior: 7 },
      },
    };
    render(<PainelAnalise analise={analise} modo="essencial" aberto />);
    expect(screen.getByTestId("regiao-faixa")).toHaveTextContent("Faixa de consolidação");
    expect(screen.queryByTestId("regiao-resistencia")).toBeNull();
    expect(screen.queryByText("difícil de romper")).toBeNull();
  });

  it("Leitura da IA no topo: descritiva, com aviso, a favor e contra", () => {
    const leitura = {
      vies: "vendedor" as const,
      forca: "moderado" as const,
      contexto: "zona_de_decisao" as const,
      pontuacao: -0.4,
      pontos_a_favor: ["Tendência de baixa em 1m e 15m"],
      pontos_contra: ["CHoCH de alta há 3 min"],
      o_que_esperar: "Zona de decisão: aguardar rompimento com volume",
      nivel_de_confianca_da_leitura: "media" as const,
      sinais_concordantes: 3,
      sinais_considerados: 4,
      aviso: "Leitura descritiva — não é sinal",
    };
    render(<PainelAnalise analise={{ ...analiseTeste, leitura }} modo="essencial" aberto />);
    expect(screen.getByTestId("leitura-aviso")).toHaveTextContent("Leitura descritiva — não é sinal");
    expect(screen.getByTestId("leitura-vies")).toHaveTextContent("Viés vendedor moderado");
    expect(screen.getByTestId("leitura-confianca")).toHaveTextContent("Não é probabilidade de acerto");
    expect(screen.getByTestId("leitura-esperar")).toHaveTextContent("Zona de decisão");
    expect(screen.getByTestId("leitura-a-favor")).toHaveTextContent("Tendência de baixa");
    expect(screen.getByTestId("leitura-contra")).toHaveTextContent("CHoCH de alta");
    expect(screen.queryByText(/COMPRA|VENDA/)).toBeNull();
  });

  it("mostra o alinhamento com o 4h/1D e a marca de contra a tendência maior", () => {
    const leitura = {
      vies: "comprador" as const,
      forca: "fraco" as const,
      contexto: "tendencia" as const,
      pontuacao: 0.2,
      pontos_a_favor: [],
      pontos_contra: ["Leitura contra a tendência maior (4h/1D em baixa): peso reduzido pela metade"],
      o_que_esperar: "Viés comprador em tendência",
      nivel_de_confianca_da_leitura: "baixa" as const,
      sinais_concordantes: 2,
      sinais_considerados: 3,
      aviso: "Leitura descritiva — não é sinal",
      alinhamento: "contra" as const,
      contra_tendencia_maior: true,
    };
    render(<PainelAnalise analise={{ ...analiseTeste, leitura }} modo="essencial" aberto />);
    expect(screen.getByTestId("leitura-alinhamento")).toHaveTextContent("Tendência maior (4h/1D): contra");
    expect(screen.getByTestId("leitura-alinhamento")).toHaveTextContent("contra a tendência maior, peso reduzido");
  });

  it("sem alinhamento (servidor antigo ou sem 4h/1D) não mostra a linha", () => {
    const leitura = {
      vies: "neutro" as const,
      forca: "fraco" as const,
      contexto: "lateral" as const,
      pontuacao: 0,
      pontos_a_favor: [],
      pontos_contra: [],
      o_que_esperar: "Sinais em conflito",
      nivel_de_confianca_da_leitura: "baixa" as const,
      sinais_concordantes: 0,
      sinais_considerados: 0,
      aviso: "Leitura descritiva — não é sinal",
      alinhamento: null,
    };
    render(<PainelAnalise analise={{ ...analiseTeste, leitura }} modo="essencial" aberto />);
    expect(screen.queryByTestId("leitura-alinhamento")).toBeNull();
  });
});
