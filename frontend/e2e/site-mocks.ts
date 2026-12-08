// SIMULAÇÃO DE TESTE: API pública falsa para os testes do site.
import type { Page } from "@playwright/test";

export const PLANOS_TESTE = [
  {
    id: 3,
    nome: "Mensal (teste)",
    duracao_dias: 30,
    preco_centavos: 4990,
    recursos: { ativos: ["BTCUSDT", "ETHUSDT"], expiracoes: ["1m", "5m"], modo_avancado: false, cursos: false },
  },
  {
    id: 4,
    nome: "Anual (teste)",
    duracao_dias: 360,
    preco_centavos: 39900,
    recursos: { ativos: ["BTCUSDT", "ETHUSDT"], expiracoes: ["1m", "5m", "15m"], modo_avancado: true, cursos: true },
  },
];

export async function simularSitePublico(page: Page, opcoes: { pagamentos?: boolean; planos?: unknown[] } = {}) {
  await page.route("**/api/publico/**", (route) => {
    const p = new URL(route.request().url()).pathname;
    const corpo =
      p === "/api/publico/planos"
        ? (opcoes.planos ?? PLANOS_TESTE)
        : p === "/api/publico/config"
          ? { cadastro: true, pagamentos: opcoes.pagamentos ?? true, pagamentos_teste: false }
          : [];
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(corpo) });
  });
}
