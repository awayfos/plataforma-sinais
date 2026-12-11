import { expect, test, type Page } from "@playwright/test";
import { alerta, lerEstado, nota, Observador, proximoCodigoTotp, sair } from "./ajuda";

// Cadastro, login (senha errada, 2FA do admin, bloqueio), esqueci a senha, token inválido e logout, como visitante.
async function preencherCadastro(page: Page, v: { nome?: string; email?: string; senha?: string; aceite?: boolean }) {
  await page.getByLabel("Nome", { exact: true }).fill(v.nome ?? "");
  await page.getByLabel("E-mail").fill(v.email ?? "");
  await page.getByLabel(/^Senha/).fill(v.senha ?? "");
  const caixa = page.getByRole("checkbox");
  if (v.aceite) await caixa.check();
  else await caixa.uncheck();
  await page.getByRole("button", { name: "Criar conta" }).click();
}

test("cadastro: validações, conta nova e e-mail duplicado", async ({ page }, info) => {
  const est = lerEstado();
  const obs = new Observador(page, info, "/cadastro");
  obs.tolerar4xx = true; // entradas inválidas de propósito: 422 esperado
  await obs.visitar("/cadastro");
  const erros = alerta(page);
  const sufixo = `${info.project.name}.${Date.now().toString(36)}`;

  await obs.passo("enviar formulário vazio", 'erro de senha curta ("pelo menos 10 caracteres")', async () => {
    await preencherCadastro(page, {});
    await expect(erros).toContainText(/10 caracteres/);
  });
  await obs.passo("senha fraca (123)", "recusa com mensagem clara", async () => {
    await preencherCadastro(page, { nome: "QA", email: `fraca.${sufixo}@example.com`, senha: "123", aceite: true });
    await expect(erros).toContainText(/10 caracteres/);
  });
  await obs.passo("sem aceitar os termos", "pede o aceite dos Termos", async () => {
    await preencherCadastro(page, { nome: "QA", email: `semaceite.${sufixo}@example.com`, senha: "SenhaForte-12345", aceite: false });
    await expect(erros).toContainText(/aceite|Termos/);
  });
  await obs.passo("e-mail inválido", 'mensagem "E-mail inválido"', async () => {
    await preencherCadastro(page, { nome: "QA", email: "isso-nao-e-email", senha: "SenhaForte-12345", aceite: true });
    await expect(erros).toContainText(/e-?mail/i);
  });
  await obs.checar("cadastro com erros visíveis");

  const novo = `qa.novo.${sufixo}@example.com`;
  await obs.passo("cadastro válido", 'mostra "Quase lá! Confira seu e-mail."', async () => {
    await preencherCadastro(page, { nome: "QA Novo", email: novo, senha: "SenhaForte-12345", aceite: true });
    await expect(page.getByRole("status")).toContainText(/Quase lá/);
  });
  await obs.checar("cadastro concluído");

  await obs.visitar("/cadastro");
  await obs.passo("e-mail já cadastrado", "mesma resposta neutra (sem revelar que a conta existe) e sem erro 5xx", async () => {
    await preencherCadastro(page, { nome: "Outro", email: est.clientes.a.email, senha: "SenhaForte-12345", aceite: true });
    await expect(page.getByRole("status")).toContainText(/Quase lá/);
  });

  // Conta recém-criada e não verificada tenta entrar: registramos o comportamento.
  await obs.visitar("/login");
  await page.getByLabel("E-mail").fill(novo);
  await page.getByLabel("Senha").fill("SenhaForte-12345");
  await page.getByRole("button", { name: "Entrar" }).click();
  await page.waitForTimeout(2_500);
  await obs.resumo("login da conta nova não verificada");
  nota(`login sem verificar e-mail [${info.project.name}] -> ${new URL(page.url()).pathname}`);
  await obs.checar("login de conta não verificada");
});

test("cadastro: links de termos/privacidade/aviso abrem páginas existentes", async ({ page, context }, info) => {
  const obs = new Observador(page, info, "/cadastro (links legais)");
  await obs.visitar("/cadastro");
  const form = page.locator("form");
  for (const nome of ["Termos de Uso", "Política de Privacidade", "Aviso de Risco"]) {
    await obs.passo(`link ${nome}`, "abre em nova aba com o texto legal", async () => {
      const [aba] = await Promise.all([context.waitForEvent("page"), form.getByRole("link", { name: nome }).click()]);
      await aba.waitForLoadState("domcontentloaded");
      await expect(aba.getByRole("heading").first()).toBeVisible();
      await aba.close();
    });
  }
});

test("login: senha errada, e-mail inexistente, redirecionamento seguro, entrar e sair", async ({ page }, info) => {
  const est = lerEstado();
  const c = est.clientes.login;
  const obs = new Observador(page, info, "/login");
  obs.tolerar4xx = true; // 401 esperado nas senhas erradas
  await obs.visitar("/login");
  let msgErrada = "";
  let msgInexistente = "";
  await obs.passo("senha errada", "alerta com mensagem genérica", async () => {
    await page.getByLabel("E-mail").fill(c.email);
    await page.getByLabel("Senha").fill("senha-errada-qa-1");
    await page.getByRole("button", { name: "Entrar" }).click();
    await expect(alerta(page)).toBeVisible();
    msgErrada = (await alerta(page).innerText()).trim();
    await expect(page).toHaveURL(/\/login/);
  });
  await obs.passo("e-mail inexistente", "mesma mensagem da senha errada (sem revelar contas)", async () => {
    await page.getByLabel("E-mail").fill(`naoexiste.${Date.now()}@example.com`);
    await page.getByLabel("Senha").fill("senha-errada-qa-1");
    await page.getByRole("button", { name: "Entrar" }).click();
    await expect(alerta(page)).toBeVisible();
    msgInexistente = (await alerta(page).innerText()).trim();
    expect(msgInexistente).toBe(msgErrada);
  });
  await obs.checar("login com erro");

  // Página protegida deslogado -> /login?proximo=..., e depois do login volta para ela.
  await obs.passo("página protegida deslogado", "redireciona a /login com ?proximo=/diario", async () => {
    await page.goto("/diario");
    await expect(page).toHaveURL(/\/login\?proximo=%2Fdiario/);
  });
  await obs.passo("login volta para a página pedida", "depois de entrar abre /diario", async () => {
    await page.getByLabel("E-mail").fill(c.email);
    await page.getByLabel("Senha").fill(c.senha);
    await page.getByRole("button", { name: "Entrar" }).click();
    await expect(page).toHaveURL(/\/diario$/, { timeout: 20_000 });
    await expect(page.getByRole("heading", { name: "Diário de operações" })).toBeVisible();
  });
  await obs.checar("diário após login");

  await obs.passo("logout", "sai e volta a exigir login", async () => {
    await sair(page);
    await expect(page).toHaveURL(/\/login/, { timeout: 15_000 });
    await page.goto("/terminal");
    await expect(page).toHaveURL(/\/login/);
  });

  await obs.passo("redirecionamento aberto", "?proximo=//evil.example não sai do site", async () => {
    await page.goto("/login?proximo=//evil.example/x");
    await page.getByLabel("E-mail").fill(c.email);
    await page.getByLabel("Senha").fill(c.senha);
    await page.getByRole("button", { name: "Entrar" }).click();
    await expect(page).toHaveURL(/\/terminal/, { timeout: 20_000 });
    expect(new URL(page.url()).hostname).toBe("localhost");
    await sair(page);
    await expect(page).toHaveURL(/\/login/, { timeout: 15_000 });
  });
});

test("login: bloqueio progressivo após 5 senhas erradas (só desktop)", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "o bloqueio vale por e-mail+IP: roda uma vez");
  const c = lerEstado().clientes.bloqueio;
  const obs = new Observador(page, info, "/login (bloqueio)");
  obs.tolerar4xx = true;
  await obs.visitar("/login");
  let ultima = "";
  for (let i = 1; i <= 6; i++) {
    await page.getByLabel("E-mail").fill(c.email);
    await page.getByLabel("Senha").fill(`errada-${i}-qa`);
    await page.getByRole("button", { name: /entrar/i }).click();
    await expect(alerta(page)).toBeVisible();
    await page.waitForTimeout(400);
    ultima = (await alerta(page).innerText()).trim();
  }
  nota(`mensagem após 6 tentativas erradas: "${ultima}"`);
  await obs.passo("bloqueio após várias falhas", "mensagem de bloqueio/espera (não a mesma de senha errada)", async () => {
    expect(ultima).toMatch(/aguarde|tente|bloquead|muitas|minuto|segundo/i);
  });
  await obs.passo("senha certa durante o bloqueio", "continua barrado", async () => {
    await page.getByLabel("Senha").fill(c.senha);
    await page.getByRole("button", { name: /entrar/i }).click();
    await page.waitForTimeout(1_500);
    await expect(page).toHaveURL(/\/login/);
  });
  await obs.checar("login bloqueado");
});

test("login do admin: 2FA com código errado e certo, depois sai", async ({ page }, info) => {
  const est = lerEstado();
  test.skip(!est.admin2, "defina SINAIS_E2E_EMAIL2/SENHA2/TOTP2 (segundo admin) para testar o 2FA sem derrubar a sessão do admin principal");
  const a2 = est.admin2!;
  const obs = new Observador(page, info, "/login (2FA)");
  obs.tolerar4xx = true;
  await obs.visitar("/login");
  await page.getByLabel("E-mail").fill(a2.email);
  await page.getByLabel("Senha").fill(a2.senha);
  await page.getByRole("button", { name: "Entrar" }).click();
  const campo = page.getByLabel("Código de verificação");
  await obs.passo("pedir o código 2FA", "campo de código aparece", async () => {
    await expect(campo).toBeVisible();
  });
  await obs.passo("código errado", "mostra erro e permanece em /login", async () => {
    await campo.fill("000000");
    await page.getByRole("button", { name: "Verificar" }).click();
    await expect(alerta(page)).toBeVisible();
    await expect(page).toHaveURL(/\/login/);
  });
  await obs.passo("botão Voltar", "volta para e-mail/senha", async () => {
    await page.getByRole("button", { name: "Voltar" }).click();
    await expect(page.getByLabel("Senha")).toBeVisible();
  });
  await obs.passo("código certo", "entra no terminal", async () => {
    await page.getByLabel("E-mail").fill(a2.email);
    await page.getByLabel("Senha").fill(a2.senha);
    await page.getByRole("button", { name: "Entrar" }).click();
    await expect(campo).toBeVisible();
    await campo.fill(await proximoCodigoTotp(a2.totp));
    await page.getByRole("button", { name: "Verificar" }).click();
    await expect(page).toHaveURL(/\/terminal/, { timeout: 30_000 });
  });
  await obs.checar("admin 2 no terminal");
  await obs.passo("sair", "logout volta ao login", async () => {
    await sair(page);
    await expect(page).toHaveURL(/\/login/, { timeout: 15_000 });
  });
});

test("esqueci a senha, redefinição e verificação com token inválido", async ({ page }, info) => {
  const est = lerEstado();
  const obs = new Observador(page, info, "/esqueci-senha");
  obs.tolerar4xx = true;
  await obs.visitar("/esqueci-senha");
  await obs.passo("enviar vazio", "pede o e-mail, sem chamar a API", async () => {
    await page.getByRole("button", { name: "Enviar link" }).click();
    await expect(alerta(page)).toContainText(/e-?mail/i);
  });
  await obs.passo("e-mail malformado", "recusa antes de enviar", async () => {
    await page.getByLabel("E-mail da conta").fill("sem-arroba");
    await page.getByRole("button", { name: "Enviar link" }).click();
    await expect(alerta(page)).toContainText(/e-?mail/i);
  });
  let msgExiste = "";
  await obs.passo("e-mail existente", "mensagem neutra de envio", async () => {
    await page.getByLabel("E-mail da conta").fill(est.clientes.c.email);
    await page.getByRole("button", { name: "Enviar link" }).click();
    await expect(page.getByRole("status")).toBeVisible();
    msgExiste = (await page.getByRole("status").innerText()).trim();
  });
  await obs.visitar("/esqueci-senha");
  await obs.passo("e-mail inexistente", "mesma mensagem neutra", async () => {
    await page.getByLabel("E-mail da conta").fill(`nao.existe.${Date.now()}@example.com`);
    await page.getByRole("button", { name: "Enviar link" }).click();
    await expect(page.getByRole("status")).toBeVisible();
    expect((await page.getByRole("status").innerText()).trim()).toBe(msgExiste);
  });

  await obs.visitar("/redefinir-senha#token=token-invalido-qa");
  await obs.passo("redefinir com token inválido", "erro claro, sem 5xx", async () => {
    await page.getByLabel(/^Nova senha/).fill("NovaSenhaForte-123");
    await page.getByLabel("Repita a nova senha").fill("NovaSenhaForte-123");
    await page.getByRole("button", { name: "Salvar nova senha" }).click();
    await expect(alerta(page)).toBeVisible();
  });
  await obs.passo("redefinir com senhas diferentes", "recusa antes de enviar", async () => {
    await page.getByLabel(/^Nova senha/).fill("NovaSenhaForte-123");
    await page.getByLabel("Repita a nova senha").fill("OutraSenhaForte-456");
    await page.getByRole("button", { name: "Salvar nova senha" }).click();
    await expect(alerta(page)).toContainText(/n[ãa]o (conferem|coincidem|s[ãa]o iguais)|diferen/i);
  });
  await obs.visitar("/verificar-email#token=token-invalido-qa");
  await obs.passo("verificar e-mail com token inválido", "mensagem de link inválido/expirado", async () => {
    await expect(page.getByText(/inv[aá]lid|expirad|n[ãa]o foi poss[ií]vel/i).first()).toBeVisible();
  });
});
