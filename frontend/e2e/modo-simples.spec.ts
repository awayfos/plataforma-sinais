// Modo Simples (dados de SIMULAÇÃO DE TESTE): cartões, alternador salvo e capturas em celular e desktop.
import { expect, test, type Page } from "@playwright/test";
import { entrarComCookie, simularBackend, sinaisAguardar, sinaisPublicosTeste, usuarioCliente } from "./mocks";

const agora = Date.now();
const sinais = sinaisAguardar.map((s) =>
  s.expiracao === "15m"
    ? { ...s, direcao: "VENDA", motivo: "Sinal da estratégia aprovada teste", janela_ate: agora + 10 * 60_000, tolerancia_preco: 15, preco_referencia: "60255", vencimento_t: agora + 15 * 60_000 }
    : s,
);
const historico = Array.from({ length: 10 }, (_, i) => ({
  id: `h${i}`, simbolo: "BTCUSDT", expiracao: "15m", direcao: "VENDA", gerado_em: agora - (i + 1) * 3_600_000, preco_referencia: "60000",
  resultado: i < 6 ? "WIN" : "LOSS", apertado: false,
}));
const usuario = { ...usuarioCliente, layout: { simples: true, simbolo: "BTCUSDT" } };

async function abrir(page: Page, context: Parameters<typeof entrarComCookie>[0]) {
  await entrarComCookie(context);
  await simularBackend(page, { usuario, sinais, historico, sinaisArea: sinaisPublicosTeste() });
  await page.goto("/terminal");
  await expect(page.getByRole("heading", { name: "O que fazer agora" })).toBeVisible();
}

for (const [nome, viewport] of [
  ["celular", { width: 390, height: 844 }],
  ["desktop", { width: 1440, height: 900 }],
] as const) {
  test(`Modo Simples no ${nome}: cartões, sem leitura da IA, captura`, async ({ page, context }) => {
    await page.setViewportSize(viewport);
    await abrir(page, context);
    await expect(page.getByRole("article", { name: /15 min: VENDER/ })).toBeVisible();
    await expect(page.getByText("ESPERAR")).toHaveCount(4);
    await expect(page.getByTestId("acerto-historico")).toContainText("60% · 10 casos");
    await expect(page.getByRole("button", { name: "Entrei" })).toBeVisible();
    await expect(page.getByText(/Leitura da IA/i)).toHaveCount(0);
    await expect(page.getByTestId("rodape-risco-simples")).toBeVisible();
    await page.waitForTimeout(300);
    await page.screenshot({ path: `capturas/simples-${nome}.jpg`, type: "jpeg", quality: 70, fullPage: true });
  });
}

test("Simples / Completo fica salvo ao recarregar", async ({ page, context }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await abrir(page, context);
  await page.getByRole("radio", { name: "Completo" }).check({ force: true });
  await expect(page.getByTestId("hud")).toBeVisible();
  await page.waitForTimeout(600); // gravação com atraso de 300 ms
  await page.reload();
  await expect(page.getByTestId("hud")).toBeVisible();
  await page.getByRole("radio", { name: "Simples" }).first().check({ force: true });
  await expect(page.getByRole("heading", { name: "O que fazer agora" })).toBeVisible();
});
