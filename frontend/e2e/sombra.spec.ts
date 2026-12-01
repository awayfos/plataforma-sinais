import { expect, test } from "@playwright/test";
import { entrarComCookie, simularBackend, sinaisPublicosTeste, usuarioAdmin } from "./mocks";

// Sinais SIMULADOS: hoje nenhuma estratégia está aprovada; isto só exercita a tela.
test("área de sinais mostra o cartão do sinal público com entrada, vencimento e histórico", async ({ page, context }) => {
  await entrarComCookie(context);
  await simularBackend(page, { sinaisArea: sinaisPublicosTeste() });
  await page.goto("/terminal");
  const cartao = page.getByRole("article", { name: "VENDA · BTCUSDT · 15 min" });
  await expect(cartao).toBeVisible();
  await expect(cartao).toContainText("43.120,55");
  await expect(cartao.getByTestId("contagem-entrada")).toBeVisible();
  await expect(cartao.getByRole("button", { name: "Entrei" })).toBeVisible();
  await expect(page.getByTestId("resumo-area")).toContainText("n = 1");
  await page.screenshot({ path: "capturas/area-sinais.jpg", type: "jpeg", quality: 70, fullPage: true });
});

test("sem estratégia aprovada o cliente não vê área de sinais", async ({ page, context }) => {
  await entrarComCookie(context);
  await simularBackend(page);
  await page.goto("/terminal");
  await expect(page.getByRole("heading", { name: "Registrar minha operação" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Área de sinais" })).toHaveCount(0);
});

test("admin vê o modo sombra com Wilson e equilíbrio", async ({ page, context }) => {
  await entrarComCookie(context);
  await simularBackend(page, { usuario: usuarioAdmin });
  await page.goto("/admin/sombra");
  await expect(page.getByRole("heading", { name: "Modo sombra" })).toBeVisible();
  await expect(page.getByText("situacao:S6a:topo")).toBeVisible();
  await expect(page.getByText("53,76%")).toBeVisible();
  await expect(page.getByText("Coletando (11/100)")).toBeVisible();
  await page.screenshot({ path: "capturas/modo-sombra.jpg", type: "jpeg", quality: 70, fullPage: true });
});
