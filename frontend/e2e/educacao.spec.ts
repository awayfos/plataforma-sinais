// Ponta a ponta de /aprender e /treino com backend SIMULADO (as aulas servidas são as reais do repositório,
// lidas do disco e sem gabarito, como o backend faz). Nenhum dado daqui aparece na aplicação real.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type Page, type Route } from "@playwright/test";
import { entrarComCookie, simularBackend } from "./mocks";

const PASTA = join(__dirname, "..", "..", "backend", "src", "sinais", "aprender", "conteudo");
const M = 60_000;

function json(route: Route, status: number, corpo: unknown) {
  return route.fulfill({ status, contentType: "application/json", body: JSON.stringify(corpo) });
}

function aulaReal(id: string) {
  const texto = readFileSync(join(PASTA, "aulas", `${id}.md`), "utf-8");
  const fim = texto.indexOf("\n---\n", 4);
  const cab = JSON.parse(texto.slice(4, fim));
  const corpo = texto.slice(fim + 5);
  const figuras: Record<string, unknown> = {};
  for (const m of corpo.matchAll(/\[\[figura:([a-z0-9-]+)\]\]/g)) {
    figuras[m[1]!] = JSON.parse(readFileSync(join(PASTA, "figuras", `${m[1]}.json`), "utf-8"));
  }
  return {
    gabarito: cab.quiz.map((p: { correta: number }) => p.correta) as number[],
    publica: {
      ...cab,
      corpo,
      figuras,
      quiz: cab.quiz.map((p: { pergunta: string; alternativas: string[] }) => ({ pergunta: p.pergunta, alternativas: p.alternativas })),
      anterior: null,
      proxima: "leitura-de-candles",
      progresso: null,
    },
  };
}

async function simularEducacao(page: Page) {
  const aula = aulaReal("opcao-binaria-e-payout");
  await page.route("**/api/aprender/**", async (route) => {
    const req = route.request();
    const caminho = new URL(req.url()).pathname;
    if (caminho === "/api/aprender/trilhas") {
      return json(route, 200, {
        nota_minima: 0.7,
        trilhas: [
          {
            id: "iniciante",
            titulo: "Iniciante",
            descricao: "Trilha de teste.",
            concluidas: 0,
            certificado: null,
            aulas: [{ id: aula.publica.id, titulo: aula.publica.titulo, descricao: "d", minutos: 14, versao: 1, concluida: false, melhor_nota: null }],
          },
        ],
      });
    }
    if (caminho === `/api/aprender/aulas/${aula.publica.id}`) return json(route, 200, aula.publica);
    if (caminho === `/api/aprender/aulas/${aula.publica.id}/quiz`) {
      const respostas = (req.postDataJSON() as { respostas: number[] }).respostas;
      const correcao = respostas.map((r, i) => ({ escolhida: r, correta: aula.gabarito[i]!, acertou: r === aula.gabarito[i], explicacao: "Explicação do servidor (teste)." }));
      const acertos = correcao.filter((c) => c.acertou).length;
      return json(route, 200, {
        acertos,
        total: respostas.length,
        nota: acertos / respostas.length,
        aprovada: acertos / respostas.length >= 0.7,
        correcao,
        progresso: { aula_id: aula.publica.id, versao: 1, tentativas: 1, melhor_nota: acertos / respostas.length, concluida_em: Date.now() },
        certificado_novo: null,
      });
    }
    return json(route, 404, { erro: { codigo: "nao_encontrado", mensagem: "Rota simulada ausente" } });
  });
  return aula;
}

test("/aprender lista a trilha, abre a aula real com figura padronizada e corrige o quiz no 'servidor'", async ({ page, context }) => {
  test.setTimeout(60_000);
  await entrarComCookie(context);
  await simularBackend(page);
  const aula = await simularEducacao(page);
  await test.step("lista de trilhas", async () => {
    await page.goto("/aprender");
    await expect(page.getByRole("heading", { name: "Aprender", level: 1 })).toBeVisible();
    await page.getByRole("link", { name: aula.publica.titulo }).click({ timeout: 10_000 });
  });
  await test.step("aula real com figura, resumo e fontes", async () => {
    await expect(page.getByRole("heading", { name: aula.publica.titulo, level: 1 })).toBeVisible({ timeout: 15_000 });
    const figura = page.getByTestId("figura-fig-operacao-binaria");
    await expect(figura).toBeVisible();
    await expect(figura).toContainText("Ilustrativo");
    await expect(page.getByTestId("cartao-resumo")).toBeVisible();
    await expect(page.getByRole("heading", { name: "Erros comuns" })).toBeVisible();
    await expect(page.getByRole("link", { name: aula.publica.fontes[0].titulo })).toHaveAttribute("href", aula.publica.fontes[0].url);
  });
  await test.step("quiz corrigido", async () => {
    const quiz = page.getByRole("region", { name: "Teste da aula" });
    for (let i = 0; i < aula.gabarito.length; i++) {
      await quiz.locator("fieldset").nth(i).locator('input[type="radio"]').nth(aula.gabarito[i]!).check({ timeout: 10_000 });
    }
    await quiz.getByRole("button", { name: "Enviar respostas" }).click({ timeout: 10_000 });
    await expect(quiz.getByRole("status")).toContainText("Aula concluída", { timeout: 10_000 });
  });
});

test("ícone aprenda do terminal leva à aula do termo", async ({ page, context }) => {
  await entrarComCookie(context);
  await simularBackend(page);
  await simularEducacao(page);
  await page.goto("/terminal");
  await page.getByRole("button", { name: /^Análise completa/ }).click({ timeout: 15_000 });
  await page.getByRole("button", { name: "Aprenda: Resistência" }).first().click({ timeout: 15_000 });
  await expect(page.getByRole("link", { name: /Ver aula completa/ })).toHaveAttribute("href", "/aprender/suporte-e-resistencia");
});

test("/treino: passado primeiro, futuro só depois da resposta", async ({ page, context }) => {
  await entrarComCookie(context);
  await simularBackend(page);
  const T = Math.floor(Date.now() / M) * M - 3 * 86_400_000;
  const velas = (n: number, de: number) =>
    Array.from({ length: n }, (_, i) => {
      const b = 43_000 + Math.round(Math.sin(i / 6) * 80);
      return { t: de + i * M, o: `${b}.00`, h: `${b + 30}.00`, l: `${b - 30}.00`, c: `${b + (i % 2 ? 12 : -12)}.00`, v: "8.5" };
    });
  const estat = {
    rodadas: 0, operadas: 0, vitorias: 0, derrotas: 0, empates: 0, sem_dado: 0, nao_operar: 0, taxa: null, wilson_inf: null,
    wilson_sup: null, payout: 0.86, equilibrio: 0.5376, valor_esperado: null, sequencia_atual: 0, melhor_sequencia: 0, veredito: "sem_dados",
  };
  const vencimentos = { "5m": T + 5 * M, "15m": T + 15 * M, "30m": T + 30 * M };
  const relativos = { "5m": 5 * M, "15m": 15 * M, "30m": 30 * M };
  let respostas = 0;
  await page.route("**/api/treino/**", async (route) => {
    const caminho = new URL(route.request().url()).pathname;
    if (caminho === "/api/treino/estatisticas") return json(route, 200, estat);
    if (caminho === "/api/treino/rodadas") {
      return json(route, 201, { id: 1, simbolo: "BTCUSDT", tg: "1m", preco_entrada: "100", candles: velas(120, -120 * M), vencimentos: relativos });
    }
    if (caminho === "/api/treino/rodadas/1/resposta") {
      respostas += 1;
      if (respostas > 1) return json(route, 409, { erro: { codigo: "rodada_respondida", mensagem: "Esta rodada já foi respondida." } });
      return json(route, 200, {
        id: 1, decisao: "COMPRA", expiracao: "15m", corte_t: T, vencimento_t: T + 15 * M, preco_entrada: "43012.00", candles: velas(120, T - 120 * M), preco_vencimento: "43050.00",
        resultado: "WIN", finais: { "5m": "42990.00", "15m": "43050.00", "30m": "43100.00" }, vencimentos, futuro: velas(33, T),
        analise: { resumo: ["Tendência de alta em 1m e 5m (teste)"] },
        estatisticas: { ...estat, rodadas: 1, operadas: 1, vitorias: 1, taxa: 1, wilson_inf: 0.2065, wilson_sup: 1, veredito: "amostra_pequena", sequencia_atual: 1, melhor_sequencia: 1 },
      });
    }
    return json(route, 404, { erro: { codigo: "nao_encontrado", mensagem: "Rota simulada ausente" } });
  });

  await page.goto("/treino");
  await page.getByRole("button", { name: "Começar" }).click();
  await expect(page.getByRole("img", { name: "Gráfico até o instante da decisão" })).toBeVisible();
  await expect(page.getByText("Data oculta até a resposta.")).toBeVisible();
  await expect(page.getByTestId("resultado-treino")).toHaveCount(0);
  await page.getByText(/15m · vence em 15 min/).click();
  await page.getByRole("button", { name: "COMPRA" }).click();

  await expect(page.getByTestId("resultado-treino")).toContainText("WIN");
  await expect(page.getByRole("img", { name: "Gráfico com o que aconteceu depois da decisão" })).toBeVisible();
  await expect(page.getByTestId("analise-naquele-momento")).toContainText("Tendência de alta em 1m e 5m (teste)");
  await expect(page.getByTestId("veredito-treino")).toContainText("Amostra pequena");
  await page.screenshot({ path: "capturas/treino-revelado.jpg", type: "jpeg", quality: 70, fullPage: true });
});
