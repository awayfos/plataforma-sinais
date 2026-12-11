import { expect, test } from "@playwright/test";
import { alerta, api, arquivoSessao, lerEstado, nota, Observador } from "./ajuda";

// Admin (com 2FA já feito no preparo): todas as páginas abrem limpas e os formulários validam.
test.use({ storageState: arquivoSessao("admin") });

const PAGINAS_ADMIN = [
  "/admin",
  "/admin/negocio",
  "/admin/usuarios",
  "/admin/sombra",
  "/admin/mente-da-ia",
  "/admin/diario",
  "/admin/planos",
  "/admin/assinaturas",
  "/admin/acessos",
  "/admin/auditoria",
  "/admin/payout",
  "/admin/qualidade",
  "/admin/saude",
  "/admin/telegram",
  "/admin/lgpd",
];

for (const caminho of PAGINAS_ADMIN) {
  test(`admin ${caminho}: abre limpo; links e botões respondem`, async ({ page }, info) => {
    const obs = new Observador(page, info, caminho);
    await obs.visitar(caminho);
    await obs.passo("conteúdo administrativo", "sem 'Acesso restrito' para o admin", async () => {
      await expect(page.getByText("Acesso restrito")).toHaveCount(0);
    });
    await obs.auditar(caminho, 20);
  });
}

test("admin: navegação lateral percorre todas as seções", async ({ page }, info) => {
  const obs = new Observador(page, info, "/admin (navegação)");
  await obs.visitar("/admin/negocio");
  const links = page.getByRole("navigation", { name: "Administração" }).getByRole("link");
  const n = await links.count();
  nota(`admin: ${n} seções no menu lateral`);
  expect(n).toBeGreaterThanOrEqual(14);
  for (let i = 0; i < n; i++) {
    const nome = (await links.nth(i).innerText()).trim();
    await obs.passo(`menu admin: ${nome}`, "abre a seção e marca aria-current", async () => {
      await links.nth(i).scrollIntoViewIfNeeded();
      await links.nth(i).click();
      await expect(links.nth(i)).toHaveAttribute("aria-current", "page", { timeout: 10_000 });
    });
  }
});

test("admin usuários: validações do formulário, busca e filtros", async ({ page }, info) => {
  const est = lerEstado();
  const obs = new Observador(page, info, "/admin/usuarios (formulário)");
  obs.tolerar4xx = true; // validações e duplicidade de propósito
  await obs.visitar("/admin/usuarios");
  await obs.passo("lista mostra as contas semeadas", "cliente A aparece na busca", async () => {
    await page.getByLabel("Buscar usuários").fill(est.clientes.a.email);
    await page.getByRole("button", { name: "Buscar" }).click();
    await expect(page.getByText(est.clientes.a.email)).toBeVisible();
  });
  await obs.passo("busca sem resultado", "estado vazio legível", async () => {
    await page.getByLabel("Buscar usuários").fill("zzz-nao-existe-qa");
    await page.getByRole("button", { name: "Buscar" }).click();
    await page.waitForTimeout(800);
    expect(await page.locator("main").innerText()).not.toMatch(/undefined|NaN|null/);
  });
  await obs.passo("abrir o formulário de novo usuário", "formulário aparece", async () => {
    await page.getByLabel("Buscar usuários").fill("");
    await page.getByRole("button", { name: "Buscar" }).click();
    await page.getByRole("button", { name: "Novo usuário" }).click();
    await expect(page.getByRole("form", { name: "Novo usuário" })).toBeVisible();
  });
  const form = page.getByRole("form", { name: "Novo usuário" });
  await obs.passo("criar usuário vazio", "erro de validação", async () => {
    await form.getByRole("button", { name: "Criar usuário" }).click();
    await expect(alerta(form)).toBeVisible();
  });
  await obs.passo("e-mail inválido", "erro", async () => {
    await form.getByLabel("E-mail").fill("sem-arroba");
    await form.getByLabel("Nome").fill("QA Admin Form");
    await form.getByLabel("Senha temporária").fill("SenhaTemp-12345");
    await form.getByRole("button", { name: "Criar usuário" }).click();
    await expect(alerta(form)).toBeVisible();
  });
  await obs.passo("senha temporária curta", "erro", async () => {
    await form.getByLabel("E-mail").fill(`qa.form.${Date.now()}@example.com`);
    await form.getByLabel("Senha temporária").fill("curta");
    await form.getByRole("button", { name: "Criar usuário" }).click();
    await expect(alerta(form)).toBeVisible();
  });
  await obs.passo("e-mail já existente", "erro de duplicidade (409)", async () => {
    await form.getByLabel("E-mail").fill(est.clientes.a.email);
    await form.getByLabel("Senha temporária").fill("SenhaTemp-12345");
    await form.getByRole("button", { name: "Criar usuário" }).click();
    await expect(alerta(form)).toContainText(/j[aá] existe|em uso|duplic/i);
  });
  await obs.passo("criar usuário válido", "usuário aparece na lista", async () => {
    const email = `qa.form.ok.${Date.now()}@example.com`;
    await form.getByLabel("E-mail").fill(email);
    await form.getByLabel("Senha temporária").fill("SenhaTemp-12345");
    await form.getByRole("button", { name: "Criar usuário" }).click();
    await page.getByLabel("Buscar usuários").fill(email);
    await page.getByRole("button", { name: "Buscar" }).click();
    await expect(page.getByText(email)).toBeVisible({ timeout: 10_000 });
  });
  await obs.checar("admin usuários após criar");
});

test("admin planos, assinaturas, payout, LGPD e Telegram: formulários validam", async ({ page }, info) => {
  const obs = new Observador(page, info, "/admin/planos (formulário)");
  obs.tolerar4xx = true;
  await obs.visitar("/admin/planos");
  await obs.passo("abrir o formulário de novo plano", "formulário aparece", async () => {
    await page.getByRole("button", { name: "Novo plano" }).click();
    await expect(page.getByRole("form", { name: "Novo plano" })).toBeVisible();
  });
  const form = page.getByRole("form", { name: "Novo plano" });
  await obs.passo("plano vazio", "erro", async () => {
    await form.getByRole("button", { name: "Salvar plano" }).click();
    await expect(alerta(form)).toBeVisible();
  });
  await obs.passo("plano com duração 0 e preço negativo", "erro", async () => {
    await form.getByLabel("Nome").fill("QA inválido");
    await form.getByLabel("Duração (dias)").fill("0");
    await form.getByLabel("Preço (R$)").fill("-5");
    await form.getByRole("button", { name: "Salvar plano" }).click();
    await expect(alerta(form)).toBeVisible();
  });
  obs.pagina = "/admin/assinaturas (formulário)";
  await obs.visitar("/admin/assinaturas");
  await obs.passo("assinatura vazia", "erro ou botão bloqueado", async () => {
    const form2 = page.getByRole("form", { name: "Criar ou renovar assinatura" });
    await form2.getByRole("button", { name: "Salvar assinatura" }).click();
    await expect(alerta(form2)).toBeVisible();
  });
  obs.pagina = "/admin/payout (formulário)";
  await obs.visitar("/admin/payout");
  await obs.passo("payout: abas de corretora", "cada aba carrega", async () => {
    const abas = page.getByRole("tablist", { name: "Corretora" }).getByRole("tab");
    for (let i = 0; i < (await abas.count()); i++) {
      await abas.nth(i).click();
      await page.waitForTimeout(400);
    }
  });
  await obs.passo("payout: valor inválido", "recusa antes de salvar (ou erro do servidor)", async () => {
    const campo = page.getByLabel(/^Payout /).first();
    if ((await campo.count()) === 0) return;
    const original = await campo.inputValue();
    await campo.fill("250");
    await page.getByRole("button", { name: /Salvar/ }).last().click();
    await expect(alerta(page)).toBeVisible();
    await campo.fill(original);
  });
  obs.pagina = "/admin/lgpd (formulário)";
  await obs.visitar("/admin/lgpd");
  await obs.passo("LGPD: buscar e exportar", "lista a conta e baixa JSON", async () => {
    await page.getByLabel("E-mail ou nome").fill(lerEstado().clientes.b.email);
    await page.getByRole("button", { name: "Buscar" }).click();
    const [dl] = await Promise.all([page.waitForEvent("download", { timeout: 15_000 }), page.getByRole("button", { name: "Exportar dados" }).first().click()]);
    expect(dl.suggestedFilename()).toMatch(/\.json$/);
  });
  obs.pagina = "/admin/telegram (formulário)";
  await obs.visitar("/admin/telegram");
  await obs.passo("Telegram: compor post", "botões desabilitados sem texto; prévia com texto", async () => {
    await expect(page.getByRole("button", { name: "Pré-visualizar" })).toBeDisabled();
    await page.getByLabel(/^Texto/).fill("Post de teste do QA");
    await expect(page.getByRole("button", { name: "Pré-visualizar" })).toBeEnabled();
  });
  await obs.checar("admin telegram");
});

test("admin: APIs de leitura respondem sem erro 5xx", async ({ page }) => {
  await page.goto("/admin/negocio");
  for (const caminho of ["/api/admin/usuarios", "/api/admin/planos", "/api/admin/acessos", "/api/admin/auditoria", "/api/admin/qualidade", "/api/admin/negocio", "/api/admin/saude", "/api/admin/telegram", "/api/admin/telegram/posts", "/api/admin/sombra/resumo", "/api/admin/sombra/sinais", "/api/admin/alertas", "/api/admin/diario/agregado", "/api/admin/ia/feed", "/api/admin/ia/estatisticas", "/api/admin/ia/pesos", "/api/admin/ia/operacoes", "/api/admin/corretoras/exnova/payout"]) {
    const r = await api(page, "GET", caminho);
    expect(r.status, `${caminho} -> ${r.texto.slice(0, 160)}`).toBeLessThan(500);
    expect([200, 404]).toContain(r.status);
  }
});
