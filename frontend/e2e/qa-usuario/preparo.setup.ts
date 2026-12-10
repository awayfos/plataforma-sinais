import { expect, test } from "@playwright/test";
import { api, arquivoSessao, entrarPelaTela, gravarEstado, nota, Observador, type Conta, type Estado } from "./ajuda";

// Semeia o ambiente real: confere o estado "Em breve" (ainda sem planos), cria planos e contas pelo admin
// e guarda as sessões (um login por conta: o backend permite uma sessão por usuário).
const SENHA = "QaSenha-Forte-123!";

test("preparo: admin com 2FA, planos, contas de cliente e sessões", async ({ page, browser }, info) => {
  const email = process.env.SINAIS_E2E_EMAIL ?? "";
  const senha = process.env.SINAIS_E2E_SENHA ?? "";
  const totp = process.env.SINAIS_E2E_TOTP ?? "";
  expect(email && senha && totp, "defina SINAIS_E2E_EMAIL, SINAIS_E2E_SENHA e SINAIS_E2E_TOTP").toBeTruthy();
  const obs = new Observador(page, info, "preparo");

  // 1) Sem planos: landing e preços mostram "Em breve" (nos dois viewports).
  for (const [nome, largura, altura] of [["desktop", 1366, 768], ["mobile", 390, 844]] as const) {
    await page.setViewportSize({ width: largura, height: altura });
    obs.viewport = nome;
    obs.pagina = "/ (planos vazios)";
    await obs.visitar("/");
    await obs.passo("rolar até Planos sem planos publicados", 'aviso "Em breve" (data-testid planos-vazio)', async () => {
      await page.locator("#planos").scrollIntoViewIfNeeded();
      await expect(page.getByTestId("planos-vazio")).toBeVisible();
      await expect(page.getByTestId("planos-vazio")).toContainText(/em breve/i);
    });
    obs.pagina = "/precos (planos vazios)";
    await obs.visitar("/precos");
    await obs.passo("abrir preços sem planos", 'texto "em breve"', async () => {
      await expect(page.getByText(/em breve/i).first()).toBeVisible();
    });
  }

  // 2) Admin entra com 2FA.
  obs.viewport = "preparo";
  await entrarPelaTela(page, email, senha, totp);
  await page.context().storageState({ path: arquivoSessao("admin") });

  // 3) Planos.
  const todos = ["1m", "5m", "15m", "30m", "60m"];
  const plano = await api(page, "POST", "/api/admin/planos", {
    nome: `QA Completo ${Date.now()}`,
    duracao_dias: 30,
    preco_centavos: 4990,
    recursos: { ativos: ["BTCUSDT", "ETHUSDT"], expiracoes: todos, modo_avancado: true, cursos: true },
    ativo: true,
  });
  expect(plano.status, plano.texto).toBe(201);
  const basico = await api(page, "POST", "/api/admin/planos", {
    nome: `QA Basico ${Date.now()}`,
    duracao_dias: 30,
    preco_centavos: 1990,
    recursos: { ativos: ["BTCUSDT"], expiracoes: ["15m"], modo_avancado: false, cursos: false },
    ativo: true,
  });
  expect(basico.status, basico.texto).toBe(201);
  const planoId = (plano.json as { id: number }).id;
  const planoBasicoId = (basico.json as { id: number }).id;

  // 4) Contas de cliente.
  const sufixo = Date.now().toString(36);
  const criar = async (rotulo: string, plan: number): Promise<Conta> => {
    const e = `qa.${rotulo}.${sufixo}@example.com`;
    const r = await api(page, "POST", "/api/admin/usuarios", { email: e, nome: `QA ${rotulo}`, senha_temporaria: SENHA, plano: plan });
    expect(r.status, r.texto).toBe(201);
    return { email: e, senha: SENHA, id: (r.json as { id: number }).id };
  };
  const clientes: Estado["clientes"] = {
    a: await criar("a", planoId),
    b: await criar("b", planoId),
    c: await criar("c", planoId),
    d: await criar("d", planoBasicoId),
    login: await criar("login", planoId),
    bloqueio: await criar("bloqueio", planoId),
    senha: await criar("senha", planoId),
  };
  const admin2 =
    process.env.SINAIS_E2E_EMAIL2 && process.env.SINAIS_E2E_SENHA2 && process.env.SINAIS_E2E_TOTP2
      ? { email: process.env.SINAIS_E2E_EMAIL2, senha: process.env.SINAIS_E2E_SENHA2, totp: process.env.SINAIS_E2E_TOTP2 }
      : null;
  gravarEstado({ admin: { email, senha, totp }, admin2, planoId, planoBasicoId, clientes });
  nota(`preparo: plano ${planoId}, plano básico ${planoBasicoId}, clientes ${Object.entries(clientes).map(([k, c]) => `${k}=${c.id}`).join(" ")}`);

  // 5) Uma sessão por cliente (a, b, c, d).
  for (const k of ["a", "b", "c", "d"] as const) {
    const ctx = await browser.newContext({ baseURL: `http://localhost:${process.env.SINAIS_E2E_PORTA ?? 3100}`, locale: "pt-BR" });
    const p = await ctx.newPage();
    await entrarPelaTela(p, clientes[k].email, clientes[k].senha);
    await ctx.storageState({ path: arquivoSessao(k) });
    await ctx.close();
  }
});
