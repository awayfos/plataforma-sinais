// SIMULAÇÃO DE TESTE: backend falso para os testes ponta a ponta (Playwright).
// Nenhum destes dados aparece na aplicação real; eles só existem durante os testes.
import type { BrowserContext, Page, Route } from "@playwright/test";

export const BASE = "http://127.0.0.1:3100";

export const usuarioCliente = {
  id: 1,
  email: "cliente@teste.local",
  nome: "Cliente de Teste",
  papel: "cliente",
  modo: "essencial",
  assinatura: { plano: "Mensal (teste)", status: "ativa", vence_em: Date.now() + 20 * 86_400_000 },
};

export const usuarioAdmin = { ...usuarioCliente, id: 2, email: "admin@teste.local", nome: "Admin de Teste", papel: "admin" };

const MOTIVO = "Nenhum modelo validado para esta expiração";
export const sinaisAguardar = ["1m", "5m", "15m", "30m", "60m"].map((expiracao) => ({
  expiracao,
  direcao: "AGUARDAR",
  probabilidade: null,
  n_validacao: null,
  motivo: MOTIVO,
  janela_ate: null,
  invalidacao: null,
  modelo: null,
}));

export function candlesTeste(n = 120) {
  const ultimo = Math.floor(Date.now() / 60_000) * 60_000 - 60_000;
  return Array.from({ length: n }, (_, i) => {
    const base = 43_000 + Math.round(Math.sin(i / 7) * 120);
    return {
      t: ultimo - (n - 1 - i) * 60_000,
      o: `${base}.00`,
      h: `${base + 25}.00`,
      l: `${base - 25}.00`,
      c: `${base + (i % 2 ? 10 : -10)}.00`,
      v: "12.5",
    };
  });
}

/** SIMULAÇÃO: camadas de análise (zonas, BOS/CHoCH, pivôs, regimes) alinhadas às 120 velas de `candlesTeste`. */
export function camadasTeste(n = 120) {
  const ultimo = Math.floor(Date.now() / 60_000) * 60_000 - 60_000;
  const t = (i: number) => ultimo - (n - 1 - i) * 60_000;
  return {
    pivos: [
      { t: t(11), preco: 43144, rotulo: "HH" },
      { t: t(25), preco: 43040, rotulo: "HL" },
      { t: t(39), preco: 43120, rotulo: "LH" },
      { t: t(53), preco: 42880, rotulo: "LL" },
    ],
    eventos: [
      { tipo: "BOS", sentido: 1, preco: 43144, t_origem: t(11), t: t(30) },
      { tipo: "CHOCH", sentido: -1, preco: 43040, t_origem: t(25), t: t(60) },
    ],
    zonas: [
      { tipo: "oferta", de: 43130, ate: 43150, toques: 4, forca: "forte", t_inicio: t(5) },
      { tipo: "demanda", de: 42870, ate: 42890, toques: 3, forca: "moderada", t_inicio: t(40) },
    ],
    regimes: [
      { t_ini: t(0), t_fim: t(30), tendencia: 1 },
      { t_ini: t(31), t_fim: t(70), tendencia: -1 },
    ],
  };
}

/** SIMULAÇÃO: semáforo de condição (a API real calcula no backend). */
export const leituraTeste = {
  vies: "neutro",
  forca: "fraco",
  contexto: "lateral",
  pontuacao: 0.05,
  pontos_a_favor: ["Tendência de alta em 1m e 5m (teste)"],
  pontos_contra: ["Tendência de baixa em 1h (teste)"],
  o_que_esperar: "Sinais em conflito: aguardar alinhamento entre os tempos gráficos",
  nivel_de_confianca_da_leitura: "baixa",
  sinais_concordantes: 1,
  sinais_considerados: 2,
  aviso: "Leitura descritiva — não é sinal",
  alinhamento: null,
  contra_tendencia_maior: false,
  condicao: {
    estado: "esperar",
    rotulo: "ESPERAR",
    subtitulo: "Sem direção clara — melhor esperar",
    motivo: "Sem direção clara nos tempos gráficos (teste).",
    o_que_esperar: "Rompimento de 43.400,00 com volume — ou perda de 43.010,00 com volume",
    faixa_preco: { suporte: 43_010, resistencia: 43_400, suporte_toques: 2, resistencia_toques: 5, preco_pct: 50, suporte_pct: 20, resistencia_pct: 80, situacao: "dentro" },
    regua: [
      { tempo: "1m", direcao: "alta", peso: "menor" },
      { tempo: "5m", direcao: "alta", peso: "menor" },
      { tempo: "15m", direcao: "lateral", peso: "menor" },
      { tempo: "1h", direcao: "baixa", peso: "menor" },
      { tempo: "4h", direcao: "sem_dados", peso: "maior" },
      { tempo: "1D", direcao: "sem_dados", peso: "maior" },
    ],
    expiracao: { faixa: "5–15 min", estado: "esperar", texto: "ESPERAR" },
    checklist: [
      { id: "contexto_maior", rotulo: "4h/1D com direção", ok: null },
      { id: "tendencia_15m", rotulo: "Tendência 15m", ok: false },
      { id: "rompimento", rotulo: "Rompimento confirmado", ok: false },
      { id: "volume", rotulo: "Volume", ok: true },
      { id: "cinco_alinhado", rotulo: "5m alinhado ao 15m", ok: false },
    ],
    falta: ["4h/1D com direção (sem dados)", "Tendência 15m", "Rompimento confirmado", "5m alinhado ao 15m"],
    niveis: {
      itens: [
        { papel: "acima", rotulo: "Acima", de: 43_400, ate: null, origem: "resistência", texto: "acima de 43.400,00: condição de alta", distancia: 279.5, distancia_atr: 7.26, toques: 5, rompido_ha_min: null },
        { papel: "abaixo", rotulo: "Abaixo", de: 43_010, ate: null, origem: "suporte", texto: "abaixo de 43.010,00: condição de baixa", distancia: 110.5, distancia_atr: 2.87, toques: 2, rompido_ha_min: null },
      ],
      sem_dados: false,
      aviso: "Níveis de estrutura — não são sinal nem garantia",
    },
    nota: "Esperar agora é uma boa decisão: sem direção clara, ficar de fora também é uma escolha válida.",
    detalhes: {
      regioes: "regiões — resistência 43.400,00 (5 toques); suporte 43.010,00 (2 toques).",
      estrutura: "BOS de alta.",
      volume_fluxo: "agressão compradora predominante; volume acima da média.",
      pullback: "sem pullback em andamento.",
    },
    aviso: "Leitura descritiva — não é sinal",
  },
};

/** SIMULAÇÃO: amplitude esperada do próximo candle (só magnitude), ainda calibrando. */
const coberturaTeste = { amostras: 120, acerto: null, acerto_faixa: null, calibrado: false, janela_dias: 30, minimo_amostras: 300, texto: "calibrando (n<300)" };
const quantisTeste = (m: number) => ({ q10: m * 0.3, q25: m * 0.6, q50: m, q75: m * 1.6, q90: m * 2.2 });
const amplitudeTeste = {
  itens: (["1m", "5m", "15m"] as const).map((tempo, i) => ({
    tempo,
    amplitude: quantisTeste([18, 38, 66][i]!),
    faixa: quantisTeste([30, 70, 120][i]!),
    regime: "baixa",
    percentil_volatilidade: 12,
    cobertura: coberturaTeste,
    texto: `Próximo candle (${tempo}): amplitude esperada ±US$ ${[18, 38, 66][i]} · volatilidade baixa · calibrando (n<300)`,
  })),
  limiar_empate: 5,
  aviso: "Só a magnitude esperada do movimento — não é previsão de sentido nem de resultado",
};

export const analiseTeste = {
  simbolo: "BTCUSDT",
  t: Date.now() - 60_000,
  preco: 43_120.5,
  tendencia: { "1m": 1, "5m": 1, "15m": 0, "1h": -1 },
  forca_tendencia: 27.4,
  regioes: {
    resistencia: { preco: 43_400, distancia_atr: 0.4, toques: 5 },
    suporte: { preco: 43_010, distancia_atr: 1.2, toques: 2 },
  },
  estrutura: { ultimo_evento: "BOS_ALTA", topo: 43_380, fundo: 42_900 },
  volume: { relativo: 1.8, pressao_compradora: 0.24, parcela_compradora: 0.62 },
  indicadores: { rsi: 61.2, macd_hist: 4.1, estoc_k: 78, bb_pct: 0.81, atr: 38.5 },
  price_action: { impulso: 0.7, desaceleracao: 0.2, lateral: false },
  resumo: ["Tendência de alta em 1m e 5m (teste)", "Preço a 0,4 ATR de uma resistência tocada 5 vezes (teste)"],
  camadas: camadasTeste(),
  leitura: leituraTeste,
  sinal_validado: { aprovada: false, estrategias: [] },
  amplitude: amplitudeTeste,
};

export const usuariosAdmin = [
  { id: 7, email: "ana@teste.local", nome: "Ana Souza", papel: "cliente", status: "ativo", assinatura: { plano: "Mensal", status: "ativa", vence_em: Date.now() + 86_400_000 } },
];

export async function entrarComCookie(context: BrowserContext) {
  await context.addCookies([
    { name: "sinais_sessao", value: "sessao-de-teste", url: BASE },
    { name: "sinais_csrf", value: "csrf-de-teste", url: BASE },
  ]);
}

export interface OpcoesBackend {
  usuario?: Record<string, unknown>;
  /** Ticks do candle em formação enviados a cada 100 ms após o snapshot (todos no mesmo t). */
  ticks?: number;
  statusEu?: number;
  aoChamar?: (metodo: string, caminho: string, corpo: unknown) => void;
  /** Sinais públicos SIMULADOS da área de sinais (vazio = nenhuma estratégia aprovada). */
  sinaisArea?: unknown[];
  /** Barras mais antigas que as 120 iniciais, servidas pelo `ate` (histórico infinito). 0 = não há mais. */
  historicoExtra?: number;
  /** Sinais SIMULADOS de /api/sinais (padrão: AGUARDAR em todas as expirações). */
  sinais?: unknown[];
  /** Histórico SIMULADO de sinais liquidados (/api/sinais/historico). */
  historico?: unknown[];
}

const AGORA_TESTE = Date.now();
/** SIMULAÇÃO: sinal público ativo e um liquidado, só para os testes da área de sinais. */
export function sinaisPublicosTeste() {
  const d = Math.floor(AGORA_TESTE / 60_000) * 60_000;
  const base = {
    estrategia: "modelo_v2:teste", simbolo: "BTCUSDT", expiracao: "15m", modo: "publico", tolerancia: "12.5",
    preco_entrada: null, liquidado_em: null,
  };
  return [
    { ...base, id: "ativo", direcao: "VENDA", decisao_t: d, janela_ate: d + 10 * 60_000, preco_referencia: "43120.55", vencimento_t: d + 15 * 60_000, preco_final: null, resultado: null },
    { ...base, id: "velho", direcao: "COMPRA", decisao_t: d - 3_600_000, janela_ate: d - 3_300_000, preco_referencia: "43000", vencimento_t: d - 2_700_000, preco_final: "43050.5", resultado: "WIN" },
  ];
}

function resumoVazio() {
  return { n: 0, win: 0, loss: 0, empate: 0, sem_dado: 0, pendentes: 0, taxa: null, wilson_inf: null, wilson_sup: null, lucro_centavos: 0, apostado_centavos: 0, payout_medio: null, equilibrio: null, acima_do_equilibrio: null, maior_seq_win: 0, maior_seq_loss: 0, seq_atual: 0, por_expiracao: [], por_hora: [], por_dia_semana: [], por_setup: [] };
}

function json(route: Route, status: number, corpo: unknown) {
  return route.fulfill({ status, contentType: "application/json", body: JSON.stringify(corpo) });
}

export async function simularBackend(page: Page, opcoes: OpcoesBackend = {}) {
  let usuario = { ...(opcoes.usuario ?? usuarioCliente) };
  const candles = candlesTeste();
  // Série longa SIMULADA: as 120 do começo são as mesmas de `candlesTeste()`; o resto só sai com `ate`.
  const todas = candlesTeste(candles.length + (opcoes.historicoExtra ?? 0));
  // Diário SIMULADO em memória (só durante o teste).
  const operacoes: Record<string, unknown>[] = [];
  let prefs = { corretora: "exnova", payout: null, valor_centavos: 1000, banca_centavos: null, risco_pct: 1, stop_perda_centavos: null, stop_ganho_centavos: null, max_perdas_seguidas: 3, consentimento_dados: false, consentimento_em: null, mapeamentos: {} };

  await page.route("**/api/**", async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const caminho = url.pathname;
    const metodo = req.method();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    let corpo: any;
    try {
      corpo = req.postData() ? JSON.parse(req.postData()!) : undefined;
    } catch {
      corpo = undefined; // corpo binário (print)
    }
    opcoes.aoChamar?.(metodo, caminho, corpo);

    if (opcoes.statusEu && caminho !== "/api/auth/logout") {
      return json(route, opcoes.statusEu, { erro: { codigo: "assinatura_vencida", mensagem: "Sua assinatura venceu." } });
    }
    switch (caminho) {
      case "/api/eu":
        return json(route, 200, usuario);
      case "/api/eu/preferencias":
        usuario = { ...usuario, ...(corpo?.modo ? { modo: corpo.modo } : {}), ...(corpo?.layout ? { layout: corpo.layout } : {}) };
        return json(route, 200, usuario);
      case "/api/auth/logout":
        return route.fulfill({ status: 204 });
      case "/api/ativos":
        return json(route, 200, [
          { simbolo: "BTCUSDT", nome: "Bitcoin", classe: "cripto", aberto: true },
          { simbolo: "ETHUSDT", nome: "Ethereum", classe: "cripto", aberto: true },
        ]);
      case "/api/candles": {
        const ate = url.searchParams.get("ate");
        if (ate === null) return json(route, 200, candles);
        const limite = Number(url.searchParams.get("limite") ?? 500);
        return json(route, 200, todas.filter((k) => k.t < Number(ate)).slice(-limite));
      }
      case "/api/ticker24h":
        return json(route, 200, {
          simbolo: url.searchParams.get("simbolo"),
          t: Date.now(),
          preco: "43300.50",
          abertura: "42100.00",
          maxima: "43520.25",
          minima: "41980.00",
          volume: "18234.5",
          variacao: "1200.50",
          variacao_pct: "2.85",
        });
      case "/api/analise":
        return json(route, 200, { ...analiseTeste, simbolo: url.searchParams.get("simbolo") });
      case "/api/sinais":
        return json(route, 200, opcoes.sinais ?? sinaisAguardar);
      case "/api/sinais/historico":
        return json(route, 200, opcoes.historico ?? []);
      case "/api/alertas":
        return json(route, 200, []);
      case "/api/situacoes":
        return json(route, 403, { erro: { codigo: "recurso_nao_incluido", mensagem: "Fora do plano." } });
      case "/api/admin/usuarios":
        return json(route, 200, usuariosAdmin);
      case "/api/admin/planos":
        return json(route, 200, []);
      case "/api/sinais/area":
        return json(route, 200, opcoes.sinaisArea ?? []);
      case "/api/diario/entrei": {
        const t = Date.now();
        const op = {
          id: operacoes.length + 1, simbolo: corpo?.simbolo, direcao: corpo?.direcao, expiracao: corpo?.expiracao, corretora: "exnova",
          entrada_t: t, vencimento_t: t + 60_000, preco_entrada: "43300.5", valor_centavos: 1000, payout: 0.86, origem: "toque", nota: "", setup: "",
          sinal_id: corpo?.sinal_id ?? null, print_id: null, resultado: "WIN", resultado_fonte: "binance", preco_entrada_binance: "43300.5",
          preco_final: "43290", lucro_centavos: 860, criado_em: t, editavel_ate: t + 300_000,
        };
        operacoes.unshift(op);
        return json(route, 201, op);
      }
      case "/api/diario/operacoes":
        return json(route, 200, operacoes);
      case "/api/diario/estatisticas":
      case "/api/diario/relatorio-semanal": {
        const r = { ...resumoVazio(), n: operacoes.length, win: operacoes.length, taxa: operacoes.length ? 1 : null, lucro_centavos: 860 * operacoes.length };
        if (caminho === "/api/diario/estatisticas") return json(route, 200, r);
        return json(route, 200, { inicio: Date.now() - 86_400_000, fim: Date.now() + 6 * 86_400_000, resumo: r, anterior: resumoVazio() });
      }
      case "/api/diario/risco":
        return json(route, 200, { dia_inicio: 0, operacoes_dia: operacoes.length, resultado_dia_centavos: 0, perdas_seguidas: 0, stop_perda_atingido: false, stop_ganho_atingido: false, pare_por_hoje: false, mensagens: [] });
      case "/api/diario/preferencias":
        if (metodo === "PUT") prefs = { ...prefs, ...(corpo as object) };
        return json(route, 200, prefs);
      case "/api/diario/importar/previa":
        return json(route, 200, {
          validas: 1, invalidas: 0, duplicadas: 0, possiveis_duplicadas: 0, excedentes: 0,
          linhas: [{ numero: 2, colunas: [], valida: true, erros: [], duplicada: false, possivel_duplicada: false, dados: { simbolo: "BTCUSDT", direcao: "COMPRA", expiracao: "5m", entrada_t: Date.now() - 3_600_000, valor_centavos: 1000, resultado: "LOSS", payout: null, preco_entrada: null } }],
        });
      case "/api/diario/importar":
        return json(route, 200, { importadas: 1, ignoradas: 0 });
      case "/api/admin/sombra/resumo":
        return json(route, 200, [
          { estrategia: "situacao:S6a:topo", simbolo: "BTCUSDT", expiracao: "15m", modo: "sombra", n: 12, win: 5, loss: 6, empate: 1, sem_dado: 0, fora_da_janela: 2, fora_da_tolerancia: 0, pendentes: 1, taxa: 5 / 11, wilson_inf: 0.21, wilson_sup: 0.72, n_100: 11, taxa_100: 5 / 11, wilson_inf_100: 0.21, wilson_sup_100: 0.72, p_estrela: 1 / 1.86, ligada: true },
        ]);
      case "/api/admin/sombra/sinais":
        return json(route, 200, (opcoes.sinaisArea ?? sinaisPublicosTeste()).map((x) => ({ ...(x as object), modo: "sombra" })));
      case "/api/admin/alertas":
        return json(route, 200, []);
      default:
        return json(route, 404, { erro: { codigo: "nao_encontrado", mensagem: `Rota simulada ausente: ${caminho}` } });
    }
  });

  await page.routeWebSocket(/\/api\/ws$/, (ws) => {
    ws.onMessage((mensagem) => {
      const msg = JSON.parse(String(mensagem)) as { acao: string; canal: string };
      if (msg.acao === "assinar" && msg.canal.startsWith("candles:")) {
        const t = candles.at(-1)!.t + 60_000;
        // Snapshot imediato do candle em formação.
        ws.send(
          JSON.stringify({
            canal: msg.canal,
            dados: { t, o: "43300.00", h: "43320.00", l: "43290.00", c: "43300.50", v: "3.2", fechado: false },
          }),
        );
        let i = 0;
        const total = opcoes.ticks ?? 0;
        if (total > 0) {
          const id = setInterval(() => {
            i += 1;
            const c = (43300 + i * 0.5).toFixed(2);
            ws.send(
              JSON.stringify({
                canal: msg.canal,
                dados: { t, o: "43300.00", h: (43320 + i * 0.5).toFixed(2), l: "43290.00", c, v: (3.2 + i * 0.1).toFixed(1), fechado: false },
              }),
            );
            if (i >= total) clearInterval(id);
          }, 100);
        }
      }
    });
  });

  return candles;
}
