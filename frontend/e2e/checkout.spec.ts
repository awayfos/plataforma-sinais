// Cadastro → confirmação do e-mail → checkout Pix (Mercado Pago SIMULADO) → acesso liberado.
import { expect, test } from "@playwright/test";
import { BASE } from "./mocks";
import { PLANOS_TESTE, simularSitePublico } from "./site-mocks";

test("autocadastro com consentimento, confirmação e pagamento Pix aprovado", async ({ page, context }) => {
  await simularSitePublico(page);
  const corpos: Record<string, unknown> = {};
  let verificado = false;
  let statusPix = "pendente";
  let assinatura = { plano: null as string | null, status: "vencida", vence_em: null as number | null };
  const usuario = () => ({ id: 21, email: "nova@teste.local", nome: "Nova", papel: "cliente", modo: "essencial", assinatura });

  await page.route("**/api/cadastro**", async (route) => {
    const p = new URL(route.request().url()).pathname;
    corpos[p] = route.request().postDataJSON?.() ?? null;
    if (p === "/api/cadastro") {
      return route.fulfill({ status: 202, contentType: "application/json", body: JSON.stringify({ mensagem: "Confira seu e-mail (teste)." }) });
    }
    if (p === "/api/cadastro/verificar") {
      verificado = true;
      return route.fulfill({ status: 204 });
    }
    if (p === "/api/cadastro/situacao") {
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ email_verificado: verificado }) });
    }
    return route.fulfill({ status: 404 });
  });
  await page.route("**/api/eu", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(usuario()) }),
  );
  await page.route("**/api/pagamentos**", async (route) => {
    const p = new URL(route.request().url()).pathname;
    const pix = {
      id: 77,
      plano_id: 3,
      plano: "Mensal (teste)",
      valor_centavos: 4990,
      status: statusPix,
      criado_em: Date.now(),
      expira_em: Date.now() + 30 * 60_000,
      aprovado_em: statusPix === "aprovado" ? Date.now() : null,
      qr_code: statusPix === "pendente" ? "00020126580014br.gov.bcb.pix-TESTE" : null,
      qr_code_base64: statusPix === "pendente" ? "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==" : null,
      ticket_url: null,
    };
    if (p === "/api/pagamentos/pix") {
      corpos[p] = route.request().postDataJSON();
      return route.fulfill({ status: 201, contentType: "application/json", body: JSON.stringify(pix) });
    }
    if (p === "/api/pagamentos/77") return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(pix) });
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(statusPix === "aprovado" ? [pix] : []) });
  });

  // 1. Cadastro
  await page.goto("/cadastro");
  await page.getByLabel("Nome").fill("Nova");
  await page.getByLabel("E-mail").fill("nova@teste.local");
  await page.getByLabel(/Senha/).fill("senha-forte-123");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Criar conta" }).click();
  await expect(page.getByText("Quase lá! Confira seu e-mail.")).toBeVisible();
  expect(corpos["/api/cadastro"]).toEqual({ nome: "Nova", email: "nova@teste.local", senha: "senha-forte-123", aceite_termos: true });

  // 2. Link do e-mail (token no fragmento)
  await page.goto("/verificar-email#token=token-de-teste-1234567890");
  await expect(page.getByText("E-mail confirmado.")).toBeVisible();
  expect(corpos["/api/cadastro/verificar"]).toEqual({ token: "token-de-teste-1234567890" });

  // 3. Entra (o backend real define os cookies) e paga
  await context.addCookies([
    { name: "sinais_sessao", value: "sessao-de-teste", url: BASE },
    { name: "sinais_csrf", value: "csrf-de-teste", url: BASE },
  ]);
  await page.goto("/checkout/3");
  await expect(page.getByText("Mensal (teste)").first()).toBeVisible();
  await page.getByRole("button", { name: /Pagar R\$\s?49,90 com Pix/ }).click();
  await expect(page.getByAltText("QR code do Pix")).toBeVisible();
  await expect(page.getByLabel("Pix copia e cola")).toHaveValue("00020126580014br.gov.bcb.pix-TESTE");
  expect(corpos["/api/pagamentos/pix"]).toEqual({ plano_id: 3 });
  await page.screenshot({ path: "capturas/checkout-pix.jpg", type: "jpeg", quality: 70, fullPage: true });

  // 4. O webhook aprova no servidor; a tela percebe sozinha.
  statusPix = "aprovado";
  assinatura = { plano: "Mensal (teste)", status: "ativa", vence_em: Date.now() + 30 * 86_400_000 };
  await expect(page.getByText("Pagamento aprovado!")).toBeVisible({ timeout: 15_000 });

  await page.getByRole("link", { name: "Minha assinatura" }).last().click();
  await expect(page.getByTestId("assinatura-plano")).toHaveText("Mensal (teste)");
  await expect(page.getByRole("cell", { name: "Aprovado" })).toBeVisible();
  expect(PLANOS_TESTE.length).toBe(2);
});

test("checkout sem sessão manda para o login e volta depois", async ({ page }) => {
  await simularSitePublico(page);
  await page.route("**/api/eu", (r) =>
    r.fulfill({ status: 401, contentType: "application/json", body: JSON.stringify({ erro: { codigo: "sessao_invalida", mensagem: "Sessão expirada." } }) }),
  );
  await page.route("**/api/cadastro/situacao", (r) =>
    r.fulfill({ status: 401, contentType: "application/json", body: JSON.stringify({ erro: { codigo: "sessao_invalida", mensagem: "Sessão expirada." } }) }),
  );
  await page.goto("/checkout/3");
  await expect(page).toHaveURL(/\/login\?proximo=%2Fcheckout%2F3/);
});
