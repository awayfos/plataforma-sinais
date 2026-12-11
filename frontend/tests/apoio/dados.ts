// Dados FICTÍCIOS só para testes automatizados (rotulados; nunca exibidos na aplicação).
import type { AmplitudeProximoCandle, Analise, Condicao, EstadoCondicao, Leitura, Sinal, Usuario } from "@/lib/api/tipos";

export const usuarioTeste: Usuario = {
  id: 1,
  email: "cliente@teste.local",
  nome: "Cliente de Teste",
  papel: "cliente",
  modo: "essencial",
  assinatura: { plano: "Mensal", status: "ativa", vence_em: Date.parse("2026-12-25T03:00:00Z") },
};

const regua = (d: Condicao["regua"][number]["direcao"][]): Condicao["regua"] =>
  (["1m", "5m", "15m", "1h", "4h", "1D"] as const).map((tempo, i) => ({
    tempo,
    direcao: d[i]!,
    peso: tempo === "4h" || tempo === "1D" ? "maior" : "menor",
  }));

const item = (id: Condicao["checklist"][number]["id"], rotulo: string, ok: boolean | null) => ({ id, rotulo, ok });
const NOTA_ESPERAR = "Esperar agora é uma boa decisão: sem direção clara, ficar de fora também é uma escolha válida.";
const NOTA_FAVORAVEL = "Condição favorável não é garantia: o preço pode voltar para a faixa. Esperar continua sendo uma decisão válida.";

/** Semáforo FICTÍCIO por estado (a API real calcula isto no backend). */
export function condicaoTeste(estado: EstadoCondicao, sobre: Partial<Condicao> = {}): Condicao {
  const base = {
    faixa_preco: { suporte: 48774.69, resistencia: 48821.11, suporte_toques: 5, resistencia_toques: 4, preco_pct: 56, suporte_pct: 18.8, resistencia_pct: 81.2, situacao: "dentro" as const },
    detalhes: {
      regioes: "faixa de consolidação — resistência 48.821,11 (4 toques); suporte 48.774,69 (5 toques).",
      estrutura: "BOS de baixa há 23 min.",
      volume_fluxo: "agressão vendedora predominante; volume abaixo da média.",
      pullback: "de baixa no 15m — recuo raso (5%), abaixo de 23,6%.",
    },
    aviso: "Leitura descritiva — não é sinal",
  };
  const aviso = "Níveis de estrutura — não são sinal nem garantia";
  const nivel = (papel: "zona" | "confirmacao" | "invalidacao" | "acima" | "abaixo", rotulo: string, de: number, texto: string, origem: string, extra = {}) => ({
    papel,
    rotulo,
    de,
    ate: null,
    origem,
    texto,
    distancia: 8.59,
    distancia_atr: 1.72,
    toques: null,
    rompido_ha_min: null,
    ...extra,
  });
  const casos: Record<EstadoCondicao, Condicao> = {
    esperar: {
      ...base,
      estado: "esperar",
      rotulo: "ESPERAR",
      subtitulo: "Sem direção clara — melhor esperar",
      motivo: "Contexto 4h/1D, 15m e estrutura recente em baixa, mas 5m em alta.",
      o_que_esperar: "Rompimento de 48.821,11 com volume — ou perda de 48.774,69 com volume",
      regua: regua(["lateral", "alta", "baixa", "lateral", "baixa", "baixa"]),
      expiracao: { faixa: "5–15 min", estado: "esperar", texto: "ESPERAR" },
      checklist: [
        item("contexto_maior", "4h/1D de baixa", true),
        item("tendencia_15m", "Tendência 15m", true),
        item("rompimento", "Rompimento confirmado", false),
        item("volume", "Volume", false),
        item("cinco_alinhado", "5m alinhado ao 15m", false),
      ],
      falta: ["Rompimento confirmado", "Volume", "5m alinhado ao 15m"],
      niveis: {
        itens: [
          nivel("acima", "Acima", 48821.11, "acima de 48.821,11: condição de alta", "topo da faixa de consolidação", { toques: 4 }),
          nivel("abaixo", "Abaixo", 48774.69, "abaixo de 48.774,69: condição de baixa", "base da faixa de consolidação", { toques: 5 }),
        ],
        sem_dados: false,
        aviso,
      },
      nota: NOTA_ESPERAR,
    },
    condicao_de_baixa: {
      ...base,
      estado: "condicao_de_baixa",
      rotulo: "CONDIÇÃO DE BAIXA",
      subtitulo: "Condições favoráveis à baixa",
      motivo: "4h/1D, 15m e 5m em baixa, com rompimento recente e volume acima da média.",
      o_que_esperar: "Acompanhar se o preço se mantém abaixo de 48.821,11. Fechamento de 1m acima desse nível desfaz a leitura.",
      regua: regua(["baixa", "baixa", "baixa", "lateral", "baixa", "baixa"]),
      expiracao: { faixa: "5–15 min", estado: "condicao_de_baixa", texto: "condição de baixa" },
      checklist: [
        item("contexto_maior", "4h/1D de baixa", true),
        item("tendencia_15m", "Tendência 15m", true),
        item("rompimento", "Rompimento confirmado", true),
        item("volume", "Volume", true),
        item("cinco_alinhado", "5m alinhado ao 15m", true),
      ],
      falta: [],
      niveis: {
        itens: [
          nivel("zona", "Zona de referência", 48774.69, "48.774,69", "nível do BOS/CHoCH rompido", { rompido_ha_min: 5 }),
          nivel("confirmacao", "Confirmação", 48740, "perda de 48.740,00 confirma a condição de baixa", "suporte", { toques: 3 }),
          nivel("invalidacao", "Invalidação", 48821.11, "acima de 48.821,11 a condição de baixa deixa de valer", "resistência", { toques: 4 }),
        ],
        sem_dados: false,
        aviso,
      },
      nota: NOTA_FAVORAVEL,
    },
    condicao_de_alta: {
      ...base,
      estado: "condicao_de_alta",
      rotulo: "CONDIÇÃO DE ALTA",
      subtitulo: "Condições favoráveis à alta",
      motivo: "4h/1D, 15m e 5m em alta, com rompimento recente e volume acima da média.",
      o_que_esperar: "Acompanhar se o preço se mantém acima de 48.774,69. Fechamento de 1m abaixo desse nível desfaz a leitura.",
      regua: regua(["alta", "alta", "alta", "lateral", "alta", "alta"]),
      expiracao: { faixa: "5–15 min", estado: "condicao_de_alta", texto: "condição de alta" },
      checklist: [
        item("contexto_maior", "4h/1D de alta", true),
        item("tendencia_15m", "Tendência 15m", true),
        item("rompimento", "Rompimento confirmado", true),
        item("volume", "Volume", true),
        item("cinco_alinhado", "5m alinhado ao 15m", true),
      ],
      falta: [],
      niveis: {
        itens: [
          nivel("zona", "Zona de referência", 48774.69, "48.774,69 – 48.790,00", "suporte", { ate: 48790, toques: 5 }),
          nivel("confirmacao", "Confirmação", 48821.11, "rompimento de 48.821,11 confirma a condição de alta", "resistência", { toques: 4 }),
          nivel("invalidacao", "Invalidação", 48740, "abaixo de 48.740,00 a condição de alta deixa de valer", "fundo da estrutura"),
        ],
        sem_dados: false,
        aviso,
      },
      nota: NOTA_FAVORAVEL,
    },
    sem_condicao: {
      ...base,
      estado: "sem_condicao",
      rotulo: "SEM CONDIÇÃO",
      subtitulo: "Sem dados suficientes para ler a condição",
      motivo: "Sem dados suficientes de 4h/1D.",
      o_que_esperar: "Aguardar os dados dos tempos gráficos: sem dados suficientes por enquanto.",
      faixa_preco: null,
      regua: regua(["lateral", "alta", "baixa", "lateral", "sem_dados", "sem_dados"]),
      expiracao: { faixa: "5–15 min", estado: "sem_condicao", texto: "sem dados suficientes" },
      checklist: [
        item("contexto_maior", "4h/1D de baixa", null),
        item("tendencia_15m", "Tendência 15m", true),
        item("rompimento", "Rompimento confirmado", false),
        item("volume", "Volume", null),
        item("cinco_alinhado", "5m alinhado ao 15m", false),
      ],
      falta: ["4h/1D de baixa (sem dados)", "Rompimento confirmado", "Volume (sem dados)", "5m alinhado ao 15m"],
      niveis: { itens: [], sem_dados: true, aviso },
      nota: "Sem dados suficientes, não há condição a ler. Esperar os dados chegarem é uma decisão válida.",
    },
  };
  return { ...casos[estado], ...sobre };
}

/** Amplitude FICTÍCIA do próximo candle; `calibrado` troca o texto de cobertura. */
export function amplitudeTeste(calibrado: boolean): AmplitudeProximoCandle {
  const cobertura = calibrado
    ? { amostras: 1200, acerto: 0.79, acerto_faixa: 0.74, calibrado: true, janela_dias: 30, minimo_amostras: 300, texto: "intervalo de 80% acertou 79% (30d)" }
    : { amostras: 120, acerto: null, acerto_faixa: null, calibrado: false, janela_dias: 30, minimo_amostras: 300, texto: "calibrando (n<300)" };
  const q = (m: number) => ({ q10: m * 0.3, q25: m * 0.6, q50: m, q75: m * 1.6, q90: m * 2.2 });
  const item = (tempo: "1m" | "5m" | "15m", m: number) => ({
    tempo,
    amplitude: q(m),
    faixa: q(m * 1.8),
    regime: "baixa" as const,
    percentil_volatilidade: 12,
    cobertura,
    texto: `Próximo candle (${tempo}): amplitude esperada ±US$ ${m} · volatilidade baixa · ${cobertura.texto}`,
  });
  return {
    itens: [item("1m", 18), item("5m", 38), item("15m", 66)],
    limiar_empate: 5,
    aviso: "Só a magnitude esperada do movimento — não é previsão de sentido nem de resultado",
  };
}

export function leituraTeste(condicao: Condicao | null = condicaoTeste("esperar")): Leitura {
  return {
    vies: "vendedor",
    forca: "fraco",
    contexto: "zona_de_decisao",
    pontuacao: -0.3,
    pontos_a_favor: ["Tendência de baixa em 15m", "BOS de baixa há 23 min"],
    pontos_contra: ["Tendência de alta no 5m"],
    o_que_esperar: "Zona de decisão: aguardar rompimento com volume",
    nivel_de_confianca_da_leitura: "media",
    sinais_concordantes: 3,
    sinais_considerados: 4,
    aviso: "Leitura descritiva — não é sinal",
    condicao,
  };
}

export const analiseTeste: Analise = {
  simbolo: "BTCUSDT",
  t: Date.parse("2026-11-25T13:30:00Z"),
  preco: 43250.5,
  tendencia: { "1m": 1, "5m": 1, "15m": 0, "1h": -1 },
  forca_tendencia: 27.4,
  regioes: {
    resistencia: { preco: 43400, distancia_atr: 0.4, toques: 5 },
    suporte: { preco: 43010, distancia_atr: 1.2, toques: 2 },
  },
  estrutura: { ultimo_evento: "BOS_ALTA", topo: 43380, fundo: 42900 },
  volume: { relativo: 1.8, pressao_compradora: 0.24, parcela_compradora: 0.62 },
  indicadores: { rsi: 61.2, macd_hist: 4.1, estoc_k: 78, bb_pct: 0.81, atr: 38.5 },
  price_action: { impulso: 0.7, desaceleracao: 0.2, lateral: false },
  resumo: ["Tendência de alta em 1m e 5m", "Preço a 0,4 ATR de uma resistência tocada 5 vezes"],
  leitura: leituraTeste(),
  sinal_validado: { aprovada: false, estrategias: [] },
  amplitude: amplitudeTeste(false),
};

export function aguardar(expiracao: Sinal["expiracao"]): Sinal {
  return {
    expiracao,
    direcao: "AGUARDAR",
    probabilidade: null,
    n_validacao: null,
    motivo: "Nenhum modelo validado para esta expiração",
    janela_ate: null,
    invalidacao: null,
    modelo: null,
  };
}
