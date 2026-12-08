// Marca RAVORA: o cabeçalho mostra o logotipo (carregado de verdade) e o nome (dados de SIMULAÇÃO DE TESTE).
import { expect, test } from "@playwright/test";
import { entrarComCookie, simularBackend, usuarioCliente } from "./mocks";

const logoCarregado = (el: Element) => (el as HTMLImageElement).naturalWidth > 0;

test("cabeçalho do terminal completo mostra o logotipo e o nome RAVORA", async ({ page, context }) => {
  await page.setViewportSize({ width: 1600, height: 900 });
  await entrarComCookie(context);
  await simularBackend(page, { usuario: { ...usuarioCliente, layout: { simples: false } } });
  await page.goto("/terminal");
  const topo = page.locator("header").first();
  const logo = topo.getByTestId("logo-ravora").and(page.locator(":visible"));
  await expect(logo).toBeVisible();
  expect(await logo.evaluate(logoCarregado)).toBe(true);
  await expect(topo.getByText("RAVORA", { exact: true })).toBeVisible();
  await expect(page).toHaveTitle(/RAVORA/);
});

test("Modo Simples e login mostram o logotipo", async ({ page, context }) => {
  await entrarComCookie(context);
  await simularBackend(page, { usuario: { ...usuarioCliente, layout: { simples: true } } });
  await page.goto("/terminal");
  const logo = page.getByTestId("logo-ravora").first();
  await expect(logo).toBeVisible();
  expect(await logo.evaluate(logoCarregado)).toBe(true);
  await page.goto("/login");
  await expect(page.getByTestId("logo-ravora").first()).toBeVisible();
});

test("ícones e manifesto são servidos sem login", async ({ request }) => {
  for (const [caminho, tipo] of [
    ["/favicon.svg", "image/svg+xml"],
    ["/apple-touch-icon.png", "image/png"],
    ["/icon-512.png", "image/png"],
    ["/manifest.webmanifest", "json"],
  ] as const) {
    const r = await request.get(caminho, { maxRedirects: 0 });
    expect(r.status(), caminho).toBe(200);
    expect(r.headers()["content-type"], caminho).toContain(tipo);
  }
});
