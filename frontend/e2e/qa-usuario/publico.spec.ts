import { expect, test } from "@playwright/test";
import { lerEstado, Observador } from "./ajuda";

// Visitante sem login: cada página pública abre limpa, e cada link e botão visível faz alguma coisa.
const PAGINAS = [
  "/",
  "/termos",
  "/privacidade",
  "/aviso-de-risco",
  "/transparencia",
  "/precos",
  "/cadastro",
  "/login",
  "/esqueci-senha",
  "/redefinir-senha",
  "/verificar-email",
  "/assinatura",
];

for (const caminho of PAGINAS) {
  test(`público ${caminho}: carrega limpo; links e botões respondem`, async ({ page }, info) => {
    const obs = new Observador(page, info, caminho);
    await obs.visitar(caminho, { auditar: true });
  });
}

test("público: 404 amigável e sem vazar detalhes técnicos", async ({ page }, info) => {
  const obs = new Observador(page, info, "/rota-que-nao-existe-qa");
  await obs.visitar("/rota-que-nao-existe-qa", { esperado: 404, auditar: true });
  await obs.passo("ler a página 404", "mensagem em português e caminho de volta", async () => {
    await expect(page.getByText(/n[ãa]o (foi )?encontrad|404/i).first()).toBeVisible();
    await expect(page.getByRole("link", { name: /in[ií]cio|voltar|terminal|ravora/i }).first()).toBeVisible();
  });
  await obs.passo("404 sem stack trace", "sem 'Error:' ou caminhos de arquivo", async () => {
    const t = await page.locator("body").innerText();
    expect(t).not.toMatch(/at \w+ \(|\.tsx?:\d+|Error:/);
  });
  await obs.visitar("/aprender/aula-que-nao-existe-qa/x/y", { esperado: 200 });
});

test("landing: âncoras do cabeçalho levam à seção certa", async ({ page }, info) => {
  const obs = new Observador(page, info, "/ (âncoras)");
  await obs.visitar("/");
  for (const [rotulo, id] of [["Recursos", "recursos"], ["Transparência", "transparencia"], ["Planos", "planos"], ["Dúvidas", "faq"]] as const) {
    await obs.passo(`âncora ${rotulo}`, `rola até #${id}`, async () => {
      const link = page.locator(`header a[href="#${id}"]`).first();
      if (!(await link.isVisible())) throw new Error(`link "${rotulo}" do cabeçalho não está visível neste viewport`);
      await link.click();
      await expect(page).toHaveURL(new RegExp(`#${id}$`));
      await expect(page.locator(`#${id}`)).toBeInViewport({ timeout: 5_000 });
    });
  }
  await obs.checar("após âncoras");
});

test("landing: FAQ abre e fecha cada pergunta", async ({ page }, info) => {
  const obs = new Observador(page, info, "/ (FAQ)");
  await obs.visitar("/");
  const itens = page.locator("#faq details");
  const n = await itens.count();
  if (n === 0) obs.achar("FAQ", "perguntas na seção #faq", "nenhuma pergunta encontrada", "media");
  for (let i = 0; i < n; i++) {
    const d = itens.nth(i);
    const pergunta = (await d.locator("summary").innerText()).slice(0, 50);
    await obs.passo(`FAQ: "${pergunta}"`, "abre mostrando a resposta e fecha de novo", async () => {
      await d.locator("summary").scrollIntoViewIfNeeded();
      await d.locator("summary").click();
      await expect(d).toHaveAttribute("open", "");
      await expect(d.locator("p")).toBeVisible();
      expect((await d.locator("p").innerText()).trim().length).toBeGreaterThan(10);
      await d.locator("summary").click();
      await expect(d).not.toHaveAttribute("open", "");
    });
  }
  await obs.checar("FAQ");
  await obs.visitar("/#faq");
  await obs.passo("abrir /#faq direto", "seção Dúvidas visível", async () => {
    await expect(page.locator("#faq")).toBeInViewport({ timeout: 5_000 });
  });
});

test("landing e preços: com planos publicados mostram valores reais e levam ao checkout/cadastro", async ({ page }, info) => {
  const est = lerEstado();
  for (const caminho of ["/", "/precos"]) {
    const obs = new Observador(page, info, `${caminho} (com planos)`);
    await obs.visitar(caminho);
    await obs.passo("planos publicados", `cartões com preço e sem "Em breve"; plano ${est.planoId} listado`, async () => {
      if (caminho === "/") await page.locator("#planos").scrollIntoViewIfNeeded();
      const lista = page.getByRole("list", { name: "Planos" });
      await expect(lista).toBeVisible();
      await expect(lista).toContainText(/R\$\s?49,90/);
      await expect(page.getByTestId("planos-vazio")).toHaveCount(0);
    });
    await obs.passo("CTA do plano", "Assinar com Pix → /checkout/<id> (ou aviso de pagamento indisponível)", async () => {
      const cta = page.getByRole("link", { name: /assinar com pix/i }).first();
      if ((await cta.count()) === 0) {
        await expect(page.getByText(/pagamento online indispon[ií]vel/i).first()).toBeVisible();
        return;
      }
      await cta.click();
      await expect(page).toHaveURL(/\/(checkout|login)/);
      await obs.checar("depois do CTA de plano");
      await obs.resumo("destino do CTA de plano");
    });
  }
});

test("landing: botões do herói, rodapé e chamadas para ação", async ({ page }, info) => {
  const obs = new Observador(page, info, "/ (CTAs)");
  await obs.visitar("/");
  await obs.passo("CTA 'Criar minha conta'", "leva a /cadastro", async () => {
    await page.getByRole("link", { name: /criar minha conta/i }).last().click();
    await expect(page).toHaveURL(/\/cadastro/);
  });
  await obs.visitar("/");
  for (const [nome, rota] of [["Termos de uso", "/termos"], ["Privacidade", "/privacidade"], ["Aviso de risco", "/aviso-de-risco"], ["Transparência", "/transparencia"]] as const) {
    await obs.passo(`rodapé: ${nome}`, `abre ${rota}`, async () => {
      await page.goto("/");
      await page.locator("footer").getByRole("link", { name: nome }).click();
      await expect(page).toHaveURL(new RegExp(rota));
      await expect(page.getByRole("heading").first()).toBeVisible();
    });
  }
  await obs.passo("logo volta ao início", "clicar na marca leva a /", async () => {
    await page.goto("/termos");
    await page.getByRole("link", { name: /ravora.*in[ií]cio|in[ií]cio/i }).first().click();
    await expect(page).toHaveURL(/\/$/);
  });
});

test("site: navegação entre páginas públicas (cabeçalho e rodapé do site)", async ({ page }, info) => {
  const obs = new Observador(page, info, "navegação do site");
  await obs.visitar("/precos");
  const visivelNav = await page.getByRole("navigation", { name: "Site" }).isVisible();
  if (!visivelNav) {
    // Sem menu de cabeçalho (mobile): o visitante precisa de outro caminho para as demais páginas.
    const alcanca = await page.locator("footer a, header a").count();
    const rodape = await page.locator("footer").getByRole("link").count();
    obs.achar("cabeçalho do site no mobile", "menu (hambúrguer) ou links alcançáveis para Recursos/Preços/Transparência/Perguntas", `nav 'Site' oculta; rodapé com ${rodape} links; total de links de cabeçalho/rodapé ${alcanca}`, rodape > 0 ? "baixa" : "media");
  }
  await obs.visitar("/transparencia", { auditar: true });
});
