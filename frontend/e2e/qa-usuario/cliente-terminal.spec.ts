import { expect, test, type Page } from "@playwright/test";
import { alerta, arquivoSessao, nota, Observador } from "./ajuda";

// Cliente A (plano completo) no terminal: modos Simples e Completo, ativos, tempos gráficos, períodos, dock,
// indicadores, favoritos, alertas e Leitura da IA. Cada passo que falha vira um achado e a exploração continua.
test.use({ storageState: arquivoSessao("a") });

const TEMPOS = ["1m", "3m", "5m", "15m", "30m", "1h", "4h", "1d", "1w"];
const ABAS = ["Livro de ofertas", "Negócios", "Funding", "Liquidações", "Open interest", "Long/Short", "Diário", "Alertas"];

async function escolherVersao(page: Page, versao: "Simples" | "Completo") {
  await page.getByRole("radio", { name: versao }).first().check({ force: true });
}

async function ultimoFechamento(page: Page): Promise<number> {
  return Number((await page.getByTestId("grafico").getAttribute("data-ultimo-fechamento").catch(() => "0")) ?? 0);
}

async function barras(page: Page): Promise<number> {
  return Number((await page.getByTestId("grafico").getAttribute("data-barras").catch(() => "0")) ?? 0);
}

test("terminal Simples: cartões, rodapé de risco e links", async ({ page }, info) => {
  const obs = new Observador(page, info, "/terminal (Simples)");
  await obs.visitar("/terminal");
  await obs.passo("ativar a versão Simples", 'aparece "O que fazer agora"', async () => {
    const simples = page.getByRole("heading", { name: "O que fazer agora" });
    if (!(await simples.isVisible().catch(() => false))) await escolherVersao(page, "Simples");
    await expect(simples).toBeVisible({ timeout: 15_000 });
  });
  await obs.passo("rodapé de risco no modo Simples", "aviso de risco visível", async () => {
    await expect(page.getByTestId("rodape-risco-simples")).toBeVisible();
  });
  await obs.passo("cartões por expiração", "um cartão por expiração, com direção legível", async () => {
    await expect(page.getByRole("article").first()).toBeVisible();
    const t = await page.getByRole("article").allInnerTexts();
    nota(`Simples [${info.project.name}]: ${t.length} cartões -> ${t.map((x) => x.replace(/\s+/g, " ").slice(0, 60)).join(" || ")}`);
  });
  await obs.checar("terminal Simples");
  await obs.auditar("terminal Simples", 30);
});

test("terminal Completo: carrega, ativo BTC/ETH, tempos gráficos e períodos", async ({ page }, info) => {
  const obs = new Observador(page, info, "/terminal (Completo)");
  await obs.visitar("/terminal");
  await obs.passo("ativar a versão Completo", "HUD visível", async () => {
    if (!(await page.getByTestId("hud").isVisible().catch(() => false))) await escolherVersao(page, "Completo");
    await expect(page.getByTestId("hud")).toBeVisible({ timeout: 15_000 });
  });
  await obs.passo("candles do banco", "gráfico com mais de 10 barras", async () => {
    await expect.poll(() => barras(page), { timeout: 45_000 }).toBeGreaterThan(10);
  });
  await obs.passo("estado do tempo real", 'status "Ao vivo" (no mobile o indicador fica oculto)', async () => {
    if (info.project.name === "mobile") return;
    const estado = page.locator("header").getByRole("status").first();
    await expect(estado).toBeVisible();
    const texto = (await estado.innerText()).trim();
    nota(`tempo real [${info.project.name}]: "${texto}"`);
    await expect(estado).toHaveText(/Ao vivo|Conectando/, { timeout: 30_000 });
  });
  await obs.checar("terminal Completo");

  for (const t of TEMPOS) {
    await obs.passo(`tempo gráfico ${t}`, "botão fica pressionado e o gráfico tem barras", async () => {
      const grupo = page.getByRole("group", { name: "Tempo gráfico" });
      const botao = grupo.getByRole("button", { name: t, exact: true });
      await botao.scrollIntoViewIfNeeded();
      await botao.click();
      await expect(botao).toHaveAttribute("aria-pressed", "true");
      await expect(page.getByTestId("grafico")).toHaveAttribute("data-tempo", t);
      await expect.poll(() => barras(page), { timeout: 20_000, message: `sem barras em ${t}` }).toBeGreaterThan(0);
      nota(`tempo ${t} [${info.project.name}]: ${await barras(page)} barras`);
    });
    await obs.checar(`tempo ${t}`);
  }
  await page.getByRole("group", { name: "Tempo gráfico" }).getByRole("button", { name: "5m", exact: true }).click().catch(() => undefined);

  const periodos = page.getByRole("group", { name: "Período" });
  for (const p of ["1D", "5D", "1M", "3M", "6M", "YTD", "1A", "Tudo"]) {
    await obs.passo(`período ${p}`, "botão responde sem quebrar o gráfico", async () => {
      await periodos.getByRole("button", { name: p, exact: true }).click();
      await page.waitForTimeout(400);
      await expect(page.getByTestId("grafico")).toBeVisible();
    });
  }
  await obs.checar("períodos");

  await obs.passo("trocar para ETH", "pede candles de ETHUSDT", async () => {
    await page.getByRole("button", { name: "Buscar ativo" }).first().click();
    const dialogo = page.getByRole("dialog", { name: "Buscar ativo" });
    await expect(dialogo).toBeVisible();
    await dialogo.getByRole("button", { name: /^ETHUSDT/ }).click();
    await expect(dialogo).toBeHidden();
    // ETH negocia na casa dos milhares; BTC, na dos dezenas de milhares.
    await expect.poll(() => ultimoFechamento(page), { timeout: 30_000, message: "preço de ETH no gráfico" }).toBeLessThan(20_000);
    await expect.poll(() => barras(page), { timeout: 30_000 }).toBeGreaterThan(0);
  });
  await obs.checar("ETH");
  await obs.passo("voltar para BTC", "pede candles de BTCUSDT", async () => {
    await page.keyboard.press("/");
    const dialogo = page.getByRole("dialog", { name: "Buscar ativo" });
    await expect(dialogo).toBeVisible();
    await dialogo.getByRole("button", { name: /^BTCUSDT/ }).click();
    await expect.poll(() => ultimoFechamento(page), { timeout: 30_000, message: "preço de BTC no gráfico" }).toBeGreaterThan(20_000);
  });
  await obs.passo("busca de ativo sem resultado", 'mostra "Nenhum ativo encontrado"', async () => {
    await page.getByRole("button", { name: "Buscar ativo" }).first().click();
    await page.getByRole("dialog", { name: "Buscar ativo" }).getByRole("searchbox").fill("zzzzqa");
    await expect(page.getByText("Nenhum ativo encontrado.")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog", { name: "Buscar ativo" })).toBeHidden();
  });
});

test("terminal Completo: dock inferior, indicadores, favoritos, alertas e Leitura da IA", async ({ page }, info) => {
  const obs = new Observador(page, info, "/terminal (painéis)");
  await obs.visitar("/terminal");
  await obs.passo("versão Completo", "HUD visível", async () => {
    if (!(await page.getByTestId("hud").isVisible().catch(() => false))) await escolherVersao(page, "Completo");
    await expect(page.getByTestId("hud")).toBeVisible({ timeout: 15_000 });
  });
  if (info.project.name === "mobile") {
    for (const secao of ["Gráfico", "Análise"]) {
      await obs.passo(`mobile: seção ${secao}`, "troca de seção responde", async () => {
        await page.getByRole("navigation", { name: "Seções" }).getByRole("button", { name: secao, exact: true }).click();
        await page.waitForTimeout(400);
      });
      await obs.checar(`mobile seção ${secao}`);
    }
    await page.getByRole("navigation", { name: "Seções" }).getByRole("button", { name: "Gráfico", exact: true }).click().catch(() => undefined);
  }

  for (const aba of ABAS) {
    await obs.passo(`dock: ${aba}`, "aba abre e o painel mostra conteúdo (ou estado vazio legível)", async () => {
      const tab = page.getByRole("tab", { name: aba, exact: true });
      await tab.scrollIntoViewIfNeeded();
      await tab.click();
      await expect(tab).toHaveAttribute("aria-selected", "true");
      const painel = page.locator("#doca-painel");
      await expect(painel).toBeVisible();
      await page.waitForTimeout(800);
      const t = (await painel.innerText()).replace(/\s+/g, " ").trim();
      nota(`dock ${aba} [${info.project.name}]: "${t.slice(0, 160)}"`);
      expect(t.length).toBeGreaterThan(3);
    });
    await obs.checar(`dock ${aba}`);
  }
  await obs.passo("dock: recolher e abrir", "botão Recolher/Abrir alterna o painel", async () => {
    await page.getByRole("button", { name: "Recolher painéis inferiores" }).click();
    await expect(page.locator("#doca-painel")).toBeHidden();
    await page.getByRole("button", { name: "Abrir painéis inferiores" }).click();
    await expect(page.locator("#doca-painel")).toBeVisible();
  });
  await obs.passo("dock: navegar por setas", "ArrowRight muda de aba", async () => {
    await page.getByRole("tab", { name: "Livro de ofertas", exact: true }).click();
    await page.keyboard.press("ArrowRight");
    await expect(page.getByRole("tab", { name: "Negócios", exact: true })).toHaveAttribute("aria-selected", "true");
  });

  await obs.passo("indicadores: abrir, buscar, adicionar e fechar", "diálogo funciona e o gráfico segue vivo", async () => {
    await page.getByRole("button", { name: "Abrir indicadores" }).click();
    const dialogo = page.getByRole("dialog", { name: /Indicadores/ });
    await expect(dialogo).toBeVisible();
    await dialogo.getByRole("searchbox", { name: "Buscar indicador" }).fill("RSI");
    const item = dialogo.getByRole("button", { name: /RSI/ }).first();
    await expect(item).toBeVisible();
    await item.click();
    await obs.checar("indicador adicionado");
    await dialogo.getByRole("button", { name: "Fechar" }).click();
    await expect(dialogo).toBeHidden();
  });
  await obs.passo("indicadores: categorias", "cada categoria filtra a lista", async () => {
    await page.getByRole("button", { name: "Abrir indicadores" }).click();
    const dialogo = page.getByRole("dialog", { name: /Indicadores/ });
    const cats = dialogo.getByRole("group", { name: "Categorias" }).getByRole("button");
    const n = await cats.count();
    for (let i = 0; i < n; i++) {
      await cats.nth(i).click();
      await expect(cats.nth(i)).toHaveAttribute("aria-pressed", "true");
    }
    await page.keyboard.press("Escape");
  });

  await obs.passo("favoritos: favoritar e desfavoritar ETH", "estrela alterna e a lista de favoritos reflete", async () => {
    await page.getByRole("button", { name: "Buscar ativo" }).first().click();
    const dialogo = page.getByRole("dialog", { name: "Buscar ativo" });
    const estrela = dialogo.getByRole("button", { name: /(Favoritar|Tirar) ETHUSDT/ });
    const antes = await estrela.getAttribute("aria-pressed");
    await estrela.click();
    await expect(estrela).not.toHaveAttribute("aria-pressed", antes ?? "");
    await estrela.click();
    await expect(estrela).toHaveAttribute("aria-pressed", antes ?? "");
    await page.keyboard.press("Escape");
  });

  await obs.passo("alerta de preço: criar e remover", "alerta aparece na lista e some ao remover", async () => {
    await page.getByRole("tab", { name: "Alertas", exact: true }).click();
    const painel = page.getByTestId("painel-alertas");
    await painel.getByLabel("Nível de preço").fill("1");
    await painel.getByRole("button", { name: /Criar alerta em/ }).click();
    const item = painel.getByTestId("lista-alertas").getByRole("listitem").first();
    await expect(item).toContainText(/Preço|preço/);
    await painel.getByRole("button", { name: /Remover alerta/ }).first().click();
    await expect(painel.getByText(/Nenhum alerta/)).toBeVisible();
  });
  obs.tolerar4xx = true;
  await obs.passo("alerta de preço inválido", "recusa nível vazio/ruim com mensagem", async () => {
    const painel = page.getByTestId("painel-alertas");
    await painel.getByLabel("Nível de preço").fill("abc");
    await painel.getByRole("button", { name: /Criar alerta em/ }).click();
    await expect(alerta(painel)).toBeVisible();
  });
  await obs.checar("alerta inválido");
  obs.tolerar4xx = false;

  await obs.passo("Leitura da IA", "seção visível, sem 'undefined/NaN'", async () => {
    if (info.project.name === "mobile") await page.getByRole("navigation", { name: "Seções" }).getByRole("button", { name: "Análise", exact: true }).click();
    await expect(page.getByTestId("leitura-ia")).toBeVisible({ timeout: 20_000 });
    const t = (await page.getByTestId("leitura-ia").innerText()).replace(/\s+/g, " ");
    nota(`Leitura da IA [${info.project.name}]: "${t.slice(0, 240)}"`);
  });
  await obs.checar("Leitura da IA e painel de análise");

  await obs.passo("menu do usuário: tema e atalhos", "alterna o tema claro/escuro", async () => {
    if (info.project.name === "mobile") await page.getByRole("navigation", { name: "Seções" }).getByRole("button", { name: "Gráfico", exact: true }).click();
    await page.getByRole("button", { name: "Menu do usuário" }).click();
    await page.getByRole("menuitem", { name: /Tema claro/ }).click();
    await expect(page.locator("html")).toHaveAttribute("data-tema", "claro");
    await obs.checar("tema claro");
    await page.getByRole("button", { name: "Menu do usuário" }).click();
    await page.getByRole("menuitem", { name: /Tema escuro/ }).click();
    await expect(page.locator("html")).toHaveAttribute("data-tema", "escuro");
  });
});

test("terminal Completo: auditoria de links e botões", async ({ page }, info) => {
  const obs = new Observador(page, info, "/terminal (auditoria)");
  await obs.visitar("/terminal");
  await obs.passo("versão Completo", "HUD visível", async () => {
    if (!(await page.getByTestId("hud").isVisible().catch(() => false))) await escolherVersao(page, "Completo");
    await expect(page.getByTestId("hud")).toBeVisible({ timeout: 15_000 });
  });
  await obs.auditar("terminal Completo", 60);
});
