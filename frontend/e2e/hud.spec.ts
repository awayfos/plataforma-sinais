// HUD do terminal (dados de SIMULAÇÃO DE TESTE): capturas em escuro/claro, desktop/celular, camadas e layout.
import { expect, test, type Page } from "@playwright/test";
import { entrarComCookie, simularBackend, usuarioCliente } from "./mocks";

async function abrir(page: Page, context: Parameters<typeof entrarComCookie>[0]) {
  await entrarComCookie(context);
  await simularBackend(page, { usuario: { ...usuarioCliente, modo: "avancado" } });
  await page.goto("/terminal");
  await expect(page.getByTestId("ultimo-fechamento")).toHaveText("43.300,50");
  await page.waitForTimeout(600);
}

test.describe("desktop", () => {
  test.use({ viewport: { width: 1440, height: 900 } });

  test("escuro e claro, com a barra superior, painel direito e doca", async ({ page, context }) => {
    await abrir(page, context);
    await expect(page.getByRole("navigation", { name: "Ferramentas de desenho" })).toBeVisible();
    await expect(page.getByRole("tablist", { name: "Painéis" })).toBeVisible();
    await expect(page.getByRole("group", { name: "Período" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Favoritos" })).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("data-tema", "escuro");
    await page.screenshot({ path: "capturas/hud-desktop-escuro.jpg", type: "jpeg", quality: 80 });

    await page.getByRole("button", { name: "Menu do usuário" }).click();
    await page.getByRole("menuitem", { name: "Tema claro" }).click();
    await expect(page.locator("html")).toHaveAttribute("data-tema", "claro");
    await page.waitForTimeout(400);
    await page.screenshot({ path: "capturas/hud-desktop-claro.jpg", type: "jpeg", quality: 80 });
  });

  test("camadas ligam e desligam e o estado sobrevive ao recarregar", async ({ page, context }) => {
    await abrir(page, context);
    await page.locator("summary", { hasText: "Indicadores" }).click();
    const regime = page.getByRole("checkbox", { name: /Regime de tendência/ });
    await expect(page.getByRole("checkbox", { name: /Zonas de oferta e demanda/ })).toBeChecked();
    await expect(regime).not.toBeChecked();
    await regime.check();
    await page.getByRole("checkbox", { name: /Zonas de oferta e demanda/ }).uncheck();
    await page.waitForTimeout(300);
    await page.reload();
    await expect(page.getByTestId("ultimo-fechamento")).toHaveText("43.300,50");
    await page.locator("summary", { hasText: "Indicadores" }).click();
    await expect(page.getByRole("checkbox", { name: /Regime de tendência/ })).toBeChecked();
    await expect(page.getByRole("checkbox", { name: /Zonas de oferta e demanda/ })).not.toBeChecked();
  });

  test("atalhos: 3 muda para 15m, T troca o tema, B recolhe o painel direito", async ({ page, context }) => {
    await abrir(page, context);
    await page.keyboard.press("3");
    await expect(page.getByRole("group", { name: "Tempo gráfico" }).getByRole("button", { name: "15m" })).toHaveAttribute("aria-pressed", "true");
    await page.keyboard.press("t");
    await expect(page.locator("html")).toHaveAttribute("data-tema", "claro");
    await page.keyboard.press("b");
    await expect(page.getByRole("complementary", { name: "Análise e sinais" })).toBeHidden();
  });

  test("seção do painel recolhe e a busca de ativo abre com /", async ({ page, context }) => {
    await abrir(page, context);
    const botao = page.getByRole("button", { name: /^Sinais por expiração/ });
    await expect(botao).toHaveAttribute("aria-expanded", "true");
    await botao.click();
    await expect(botao).toHaveAttribute("aria-expanded", "false");
    await page.keyboard.press("/");
    await expect(page.getByRole("dialog", { name: "Buscar ativo" })).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog", { name: "Buscar ativo" })).toBeHidden();
  });
});

test.describe("celular", () => {
  test.use({ viewport: { width: 390, height: 844 } });

  test("gráfico em largura total e painéis em abas, escuro e claro", async ({ page, context }) => {
    await abrir(page, context);
    await expect(page.getByRole("navigation", { name: "Seções" })).toBeVisible();
    await page.screenshot({ path: "capturas/hud-celular-escuro.jpg", type: "jpeg", quality: 80 });
    await page.getByRole("button", { name: "Análise", exact: true }).click();
    await expect(page.getByRole("complementary", { name: "Análise e sinais" })).toBeVisible();
    await page.getByRole("button", { name: "Menu do usuário" }).click();
    await page.getByRole("menuitem", { name: "Tema claro" }).click();
    await page.keyboard.press("Escape");
    await page.waitForTimeout(300);
    await page.screenshot({ path: "capturas/hud-celular-claro.jpg", type: "jpeg", quality: 80 });
  });
});
