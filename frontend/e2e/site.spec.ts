// Site público, SEO e PWA (API de SIMULAÇÃO DE TESTE).
import { expect, test } from "@playwright/test";
import { simularSitePublico } from "./site-mocks";

test("landing para visitante: proposta, recursos, preços e perguntas", async ({ page }) => {
  await simularSitePublico(page);
  await page.goto("/");
  await expect(page).toHaveTitle(/Plataforma Sinais/);
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Leia o mercado com clareza");
  await expect(page.getByRole("heading", { name: "Gráfico tick a tick idêntico à Binance" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Sinais só quando comprovados" })).toBeVisible();
  await expect(page.getByText("Anual (teste)")).toBeVisible();
  await expect(page.getByText("Melhor custo")).toBeVisible();
  await expect(page.getByRole("link", { name: "Assinar com Pix" }).first()).toHaveAttribute("href", "/checkout/3");
  await page.getByText("Vocês dão sinais de compra e venda?").click();
  await expect(page.getByText(/nenhum modelo foi aprovado/i).first()).toBeVisible();
  await expect(page.getByRole("banner").getByRole("link", { name: "Entrar" })).toBeVisible();
  const og = await page.locator('meta[property="og:image"]').getAttribute("content");
  expect(og).toContain("/opengraph-image");
  await page.screenshot({ path: "capturas/landing.jpg", type: "jpeg", quality: 70, fullPage: true });
});

test("sem Mercado Pago, preços aparecem sem botão de compra", async ({ page }) => {
  await simularSitePublico(page, { pagamentos: false });
  await page.goto("/precos");
  await expect(page.getByText("Mensal (teste)")).toBeVisible();
  await expect(page.getByRole("link", { name: "Assinar com Pix" })).toHaveCount(0);
  await expect(page.getByText(/Pagamento online indisponível/).first()).toBeVisible();
});

test("transparência sem sinais diz isso com honestidade", async ({ page }) => {
  await simularSitePublico(page);
  await page.goto("/transparencia");
  await expect(page.getByText("Ainda sem sinais públicos")).toBeVisible();
});

test("textos jurídicos marcados como rascunho", async ({ page }) => {
  for (const rota of ["/termos", "/privacidade", "/aviso-de-risco"]) {
    await page.goto(rota);
    await expect(page.getByRole("note")).toContainText("Rascunho — revisar com advogado");
  }
  await page.goto("/privacidade");
  await expect(page.getByText(/Encarregado \(DPO\)/)).toBeVisible();
});

test("SEO e PWA: robots, sitemap, manifesto, ícones e service worker", async ({ request }) => {
  const robots = await (await request.get("/robots.txt")).text();
  expect(robots).toContain("Disallow: /api/");
  expect(robots).toContain("Sitemap:");
  expect(await (await request.get("/sitemap.xml")).text()).toContain("/transparencia");
  const manifesto = await (await request.get("/manifest.webmanifest")).json();
  expect(manifesto.display).toBe("standalone");
  for (const icone of manifesto.icons as { src: string }[]) {
    const r = await request.get(icone.src);
    expect(r.ok()).toBe(true);
    expect(r.headers()["content-type"]).toContain("image/png");
  }
  const sw = await (await request.get("/sw.js")).text();
  expect(sw).toContain('url.pathname.startsWith("/api/")');
  expect((await request.get("/opengraph-image")).headers()["content-type"]).toContain("image/png");
});

test.describe("celular", () => {
  test.use({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });

  test("landing e login cabem na tela sem rolagem lateral", async ({ page }) => {
    await simularSitePublico(page);
    for (const rota of ["/", "/login", "/cadastro"]) {
      await page.goto(rota);
      const largura = await page.evaluate(() => document.documentElement.scrollWidth);
      expect(largura, rota).toBeLessThanOrEqual(390);
    }
    await page.goto("/login");
    await page.screenshot({ path: "capturas/login-celular.jpg", type: "jpeg", quality: 70 });
  });
});
