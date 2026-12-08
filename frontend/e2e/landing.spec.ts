// Landing RAVORA (API pública de SIMULAÇÃO DE TESTE).
import { expect, test } from "@playwright/test";
import { simularSitePublico } from "./site-mocks";

test("seções da landing renderizam", async ({ page }) => {
  await simularSitePublico(page);
  await page.goto("/");
  for (const nome of [
    "O mercado fala. A RAVORA traduz.",
    "Tudo o que um trader sério precisa. Nada do que engana.",
    "Enquanto outros vendem sinais, a gente mede.",
    "Escolha como quer operar",
    "Dúvidas",
    "Pare de operar no escuro.",
  ]) {
    await expect(page.getByRole("heading", { name: nome })).toBeVisible();
  }
  await expect(page.getByRole("heading", { level: 3 })).toHaveCount(8); // 6 recursos + 2 planos
  // Gráfico do herói é ilustração rotulada, nunca "ao vivo".
  await expect(page.getByText("Ilustração", { exact: true })).toBeVisible();
  await expect(page.getByText(/Ao vivo$/)).toHaveCount(0);
  // FAQ usa <details>.
  expect(await page.locator("#faq details").count()).toBe(5);
  // Rodapé: páginas legais e transparência.
  const rodape = page.getByRole("contentinfo");
  await expect(rodape.getByRole("link", { name: "Termos de uso" })).toHaveAttribute("href", "/termos");
  await expect(rodape.getByRole("link", { name: "Privacidade" })).toHaveAttribute("href", "/privacidade");
  await expect(rodape.getByRole("link", { name: "Aviso de risco" })).toHaveAttribute("href", "/aviso-de-risco");
  await expect(page.getByRole("link", { name: /estatísticas públicas/ })).toHaveAttribute("href", "/transparencia");
});

test("CTAs levam ao cadastro e ao checkout", async ({ page }) => {
  await simularSitePublico(page);
  await page.goto("/");
  await expect(page.getByRole("banner").getByRole("link", { name: "Criar conta" })).toHaveAttribute("href", "/cadastro");
  await expect(page.getByRole("link", { name: "Criar minha conta" })).toHaveAttribute("href", "/cadastro");
  const pix = page.getByRole("link", { name: "Assinar com Pix" });
  await expect(pix).toHaveCount(2);
  await expect(pix.nth(0)).toHaveAttribute("href", "/checkout/3");
  await expect(pix.nth(1)).toHaveAttribute("href", "/checkout/4");
  await pix.nth(1).click();
  await expect(page).toHaveURL(/\/checkout\/4/);
});

test("sem planos na API mostra 'Em breve', sem preço", async ({ page }) => {
  await simularSitePublico(page, { planos: [] });
  await page.goto("/");
  await expect(page.getByTestId("planos-vazio")).toContainText("Em breve");
  await expect(page.getByRole("link", { name: "Assinar com Pix" })).toHaveCount(0);
  await expect(page.locator("#planos")).not.toContainText("R$");
});

test("login no mesmo visual: marca, título, bullets e links", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("O mercado fala. A RAVORA traduz.");
  await expect(page.getByRole("link", { name: "Criar conta" })).toHaveAttribute("href", "/cadastro");
  await expect(page.getByRole("link", { name: "Esqueci minha senha" })).toHaveAttribute("href", "/esqueci-senha");
  await page.screenshot({ path: "capturas/login-desktop.jpg", type: "jpeg", quality: 70 });
});

test("capturas desktop da landing (primeira dobra)", async ({ page }) => {
  await simularSitePublico(page);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await expect(page.getByText("Anual (teste)")).toBeVisible();
  await page.screenshot({ path: "capturas/landing-desktop.jpg", type: "jpeg", quality: 70 });
});

test.describe("celular", () => {
  test.use({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });

  test("landing no celular: sem rolagem lateral e com captura", async ({ page }) => {
    await simularSitePublico(page);
    await page.goto("/");
    await expect(page.getByText("Anual (teste)")).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
    await page.screenshot({ path: "capturas/landing-celular.jpg", type: "jpeg", quality: 70, fullPage: true });
  });
});
