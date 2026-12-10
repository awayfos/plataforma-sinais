// Leitura da IA em semáforo de condição (dados de SIMULAÇÃO DE TESTE): o cartão fica fixo no topo do painel.
import { expect, test } from "@playwright/test";
import { entrarComCookie, simularBackend } from "./mocks";

test.use({ viewport: { width: 1440, height: 900 } });

test("o painel mostra o cartão de condição no topo, fixo, com o resto rolando por baixo", async ({ page, context }) => {
  await entrarComCookie(context);
  await simularBackend(page);
  await page.goto("/terminal");

  const painel = page.getByRole("complementary", { name: "Análise e sinais" });
  const cartao = painel.getByTestId("cartao-condicao");
  await expect(cartao).toBeVisible();
  await expect(cartao.getByTestId("condicao-estado")).toHaveText("ESPERAR");
  await expect(cartao).toContainText("Leitura descritiva — não é sinal");
  await expect(cartao).toContainText("Níveis de estrutura — não são sinal nem garantia");
  await expect(cartao).toContainText("Esperar agora é uma boa decisão");

  await expect(cartao.getByTestId("amplitude-5m")).toContainText("Próximo candle (5m): amplitude esperada ±US$ 38");
  await expect(cartao.getByTestId("amplitude-5m")).toContainText("calibrando (n<300)");

  // O cartão é o primeiro bloco do painel, encostado no topo.
  const topoPainel = (await painel.boundingBox())!.y;
  const topoCartao = async () => (await cartao.boundingBox())!.y;
  expect(Math.abs((await topoCartao()) - topoPainel)).toBeLessThan(2);

  // Rolando o painel, o cartão continua no topo (sticky).
  await painel.evaluate((el) => el.scrollTo(0, el.scrollHeight));
  await expect.poll(async () => Math.abs((await topoCartao()) - topoPainel)).toBeLessThan(2);

  // Bloco trancado com o estado real do backend; Detalhes, Ativo e Favoritos recolhidos.
  await expect(painel.getByTestId("sinal-validado-texto")).toHaveText("Nenhuma estratégia aprovada ainda");
  for (const nome of [/^Detalhes/, /^Favoritos/, /^Ativo$/]) {
    await expect(painel.getByRole("button", { name: nome })).toHaveAttribute("aria-expanded", "false");
  }
  await expect(painel.getByTestId("detalhes-leitura")).toBeHidden();
  await painel.getByRole("button", { name: /^Detalhes/ }).click();
  await expect(painel.getByTestId("detalhes-leitura")).toContainText("Pullback:");
});
