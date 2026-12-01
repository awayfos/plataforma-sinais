import { expect, test } from "@playwright/test";
import { entrarComCookie, simularBackend } from "./mocks";

// Backend SIMULADO (e2e/mocks.ts): nenhuma operação real.
test("Entrei no terminal registra no diário, com resultado pela Binance e relatório da semana", async ({ page, context }) => {
  await entrarComCookie(context);
  const chamadas: string[] = [];
  await simularBackend(page, { aoChamar: (m, c) => chamadas.push(`${m} ${c}`) });
  await page.goto("/terminal");
  await page.getByLabel("Expiração do registro").selectOption("1m");
  await page.getByRole("button", { name: "Entrei: Venda" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Registrado" })).toContainText("43.300,50");
  expect(chamadas).toContain("POST /api/diario/entrei");

  await page.getByRole("link", { name: "Diário" }).first().click();
  await expect(page.getByRole("heading", { name: "Diário de operações" })).toBeVisible();
  await expect(page.getByText("resultado pela Binance; a corretora pode diferir")).toBeVisible();
  await expect(page.getByTestId("relatorio-semanal")).toContainText("Seu acerto real nesta semana");
  await page.screenshot({ path: "capturas/diario.jpg", type: "jpeg", quality: 70, fullPage: true });

  await page.getByRole("tab", { name: "Importar histórico" }).click();
  await page.getByLabel("Tabela copiada da corretora").fill("Data\tAtivo\tDireção\tValor\n30/11/2026 11:00\tBTC\tCompra\t10");
  await page.getByRole("button", { name: "Pré-visualizar" }).click();
  await expect(page.getByTestId("resumo-previa")).toContainText("1 válida(s)");
  await page.getByRole("button", { name: "Confirmar importação de 1" }).click();
  await expect(page.getByText("1 operação(ões) importada(s)")).toBeVisible();
});

test("gestão de risco: equilíbrio, posição fixa e aviso contra martingale", async ({ page, context }) => {
  await entrarComCookie(context);
  await simularBackend(page);
  await page.goto("/risco");
  await expect(page.getByTestId("aviso-martingale")).toContainText("Não use martingale");
  await page.getByLabel("Payout (%)").fill("86");
  await page.getByLabel("Banca (R$)").fill("1.000,00");
  await page.getByLabel("Risco por operação (%)").fill("1");
  await expect(page.getByTestId("equilibrio")).toContainText("53,76%");
  await expect(page.getByTestId("posicao")).toContainText("R$ 10,00");
  await page.screenshot({ path: "capturas/risco.jpg", type: "jpeg", quality: 70, fullPage: true });
});
