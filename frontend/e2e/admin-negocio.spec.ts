// Painel de negócio, saúde e LGPD do admin (dados de SIMULAÇÃO DE TESTE).
import { expect, test } from "@playwright/test";
import { entrarComCookie, simularBackend, usuarioAdmin } from "./mocks";

test("admin vê métricas, avisos, saúde e exporta dados LGPD", async ({ page, context }) => {
  await entrarComCookie(context);
  await simularBackend(page, { usuario: usuarioAdmin });
  await page.route("**/api/admin/negocio**", (r) =>
    r.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        dias: 30, assinantes_ativos: 12, mrr_centavos: 59880, novos_clientes: 5, novos_cadastros: 4, ativos_inicio: 10,
        cancelados: 1, churn: 0.1, receita_centavos: 24950, conversao: 0.5,
        pagamentos_por_status: { aprovado: { n: 5, valor_centavos: 24950 }, pendente: { n: 2, valor_centavos: 9980 } },
        avisos: ["Mercado Pago com credenciais de TESTE: nenhum Pix é cobrado de verdade."],
        ultimos_pagamentos: [],
      }),
    }),
  );
  await page.route("**/api/admin/saude", (r) =>
    r.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        status: "alerta", versao: "abc1234", t: Date.now(),
        componentes: { banco: { ok: true, latencia_ms: 1.2 }, backup: { ok: true, alerta: "nenhum backup registrado ainda" } },
      }),
    }),
  );
  let exportado = false;
  await page.route("**/api/admin/lgpd/usuarios/7/exportar", (r) => {
    exportado = true;
    return r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ usuario: { id: 7 } }) });
  });

  await page.goto("/admin/negocio");
  await expect(page.getByText("Assinantes ativos")).toBeVisible();
  await expect(page.getByText("12", { exact: true })).toBeVisible();
  await expect(page.getByRole("alert").filter({ hasText: "credenciais de TESTE" })).toBeVisible();
  await page.screenshot({ path: "capturas/admin-negocio.jpg", type: "jpeg", quality: 70, fullPage: true });

  await page.goto("/admin/saude");
  await expect(page.getByText("Atenção")).toBeVisible();
  await expect(page.getByText("nenhum backup registrado ainda")).toBeVisible();

  await page.goto("/admin/lgpd");
  await page.getByLabel("E-mail ou nome").fill("ana");
  await page.getByRole("button", { name: "Buscar" }).click();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Exportar dados" }).click();
  expect((await download).suggestedFilename()).toBe("lgpd-usuario-7.json");
  expect(exportado).toBe(true);
  await expect(page.getByRole("button", { name: "Anonimizar…" })).toBeVisible();
});
