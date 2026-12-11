import { expect, test } from "@playwright/test";
import { alerta, api, arquivoSessao, entrarPelaTela, lerEstado, nota, Observador } from "./ajuda";

// Cliente C (plano completo): Aprender, Treino, Diário, Risco, Histórico, Perfil, assinatura e checkout.
test.use({ storageState: arquivoSessao("c") });

const brasilia = (deslocamentoMs: number) => new Date(Date.now() - 3 * 3_600_000 + deslocamentoMs).toISOString().slice(0, 19);

test("Aprender: abre todas as aulas, lê, faz o quiz (certo e errado)", async ({ page }, info) => {
  const obs = new Observador(page, info, "/aprender");
  await obs.visitar("/aprender", { auditar: true });
  const cat = await api(page, "GET", "/api/aprender/trilhas");
  const trilhas = (cat.json as { trilhas?: { id: string; aulas: { id: string; titulo: string }[] }[] } | null)?.trilhas ?? [];
  const aulas = trilhas.flatMap((t) => t.aulas.map((a) => ({ ...a, trilha: t.id })));
  nota(`aprender [${info.project.name}]: ${trilhas.length} trilhas, ${aulas.length} aulas`);
  if (aulas.length === 0) obs.achar("catálogo de aulas", "ao menos uma aula", "API devolveu 0 aulas", "media");

  await obs.passo("lista de aulas", "cada aula do catálogo tem um link na página", async () => {
    for (const a of aulas) await expect(page.locator(`a[href="/aprender/${a.id}"]`).first()).toBeAttached();
  });

  for (const a of aulas) {
    obs.pagina = `/aprender/${a.id}`;
    await obs.visitar(`/aprender/${a.id}`);
    await obs.passo(`aula "${a.titulo}"`, "título, corpo e teste visíveis", async () => {
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await expect(page.getByRole("region", { name: "Teste da aula" })).toBeAttached();
    });
    await obs.passo(`quiz "${a.titulo}": enviar sem responder tudo`, "botão desabilitado até responder tudo", async () => {
      const quiz = page.getByRole("region", { name: "Teste da aula" });
      await quiz.scrollIntoViewIfNeeded();
      await expect(quiz.getByRole("button", { name: "Enviar respostas" })).toBeDisabled();
    });
    await obs.passo(`quiz "${a.titulo}": responder`, "mostra nota e estado (aprovada ou revisar)", async () => {
      const quiz = page.getByRole("region", { name: "Teste da aula" });
      const n = await quiz.locator("fieldset").count();
      for (let i = 0; i < n; i++) await quiz.locator("fieldset").nth(i).locator('input[type="radio"]').nth(i % 2).check({ force: true });
      await quiz.getByRole("button", { name: "Enviar respostas" }).click();
      await expect(quiz.getByRole("status")).toContainText(/\d+\/\d+/);
      nota(`quiz "${a.titulo}" [${info.project.name}]: ${(await quiz.getByRole("status").innerText()).replace(/\s+/g, " ")}`);
      await quiz.getByRole("button", { name: "Refazer o teste" }).click();
      await expect(quiz.getByRole("button", { name: "Enviar respostas" })).toBeVisible();
    });
    await obs.checar(`aula ${a.id}`);
    if (a === aulas[0]) await obs.auditar(`aula ${a.id}`, 15);
  }
});

test("Treino: uma rodada completa, não operar e estatísticas", async ({ page }, info) => {
  const obs = new Observador(page, info, "/treino");
  await obs.visitar("/treino");
  await obs.passo("começar rodada", "gráfico oculto e botões COMPRA/VENDA/NÃO OPERAR", async () => {
    await page.getByRole("button", { name: "Começar" }).click();
    await expect(page.getByRole("img", { name: "Gráfico até o instante da decisão" })).toBeVisible({ timeout: 30_000 });
    await expect(page.getByRole("button", { name: "COMPRA" })).toBeVisible();
    await expect(page.getByRole("button", { name: "VENDA" })).toBeVisible();
  });
  await obs.checar("treino: rodada aberta");
  await obs.passo("responder COMPRA", "resultado (WIN/LOSS/EMPATE), gráfico do depois e análise da época", async () => {
    await page.getByRole("button", { name: "COMPRA" }).click();
    await expect(page.getByTestId("resultado-treino")).toBeVisible({ timeout: 30_000 });
    await expect(page.getByRole("img", { name: "Gráfico com o que aconteceu depois da decisão" })).toBeVisible();
    nota(`treino [${info.project.name}]: ${(await page.getByTestId("resultado-treino").innerText()).replace(/\s+/g, " ").slice(0, 200)}`);
  });
  await obs.checar("treino: resultado");
  await obs.passo("nova rodada + NÃO OPERAR", "aceita e mostra o resultado", async () => {
    await page.getByRole("button", { name: "Nova rodada" }).click();
    await expect(page.getByRole("button", { name: /não operar/i })).toBeVisible({ timeout: 30_000 });
    await page.getByRole("button", { name: /não operar/i }).click();
    await expect(page.getByTestId("resultado-treino")).toBeVisible({ timeout: 30_000 });
  });
  await obs.passo("trocar ativo e tempo", "controles mudam e nova rodada abre", async () => {
    await page.getByLabel("Ativo").selectOption({ index: 1 }).catch(() => undefined);
    await page.getByLabel("Tempo gráfico").selectOption({ index: 1 });
    await page.getByRole("button", { name: "Nova rodada" }).click();
    await expect(page.getByRole("button", { name: "COMPRA" })).toBeVisible({ timeout: 30_000 });
  });
  await obs.passo("estatísticas do treino", "painel com rodadas e taxa de acerto", async () => {
    await expect(page.getByTestId("estatisticas-treino")).toContainText(/Rodadas/);
  });
  await obs.auditar("treino", 12);
});

test("Diário: lançar, corrigir, apagar, importar, estatísticas, preferências e CSV", async ({ page }, info) => {
  const obs = new Observador(page, info, "/diario");
  obs.tolerar4xx = true; // lançamentos inválidos de propósito
  await obs.visitar("/diario");
  const linhas = page.locator("[data-testid^='operacao-']");
  const antes = await linhas.count();

  await obs.passo("lançamento manual vazio", "campo obrigatório bloqueia o envio", async () => {
    await page.getByRole("button", { name: "+ Lançar operação manualmente" }).click();
    const form = page.getByRole("form", { name: "Nova operação manual" });
    await form.getByRole("button", { name: "Salvar operação" }).click();
    expect(await form.locator("input:invalid").count()).toBeGreaterThan(0);
    await expect(linhas).toHaveCount(antes);
  });
  await obs.passo("valor inválido (abc)", "mensagem de erro do formulário", async () => {
    const form = page.getByRole("form", { name: "Nova operação manual" });
    await form.getByLabel(/Entrada \(horário/).fill(brasilia(-2 * 3_600_000));
    await form.getByLabel("Valor (R$)").fill("abc");
    await form.getByRole("button", { name: "Salvar operação" }).click();
    await expect(alerta(form)).toBeVisible();
  });
  await obs.passo("valor negativo", "recusa (não grava operação negativa)", async () => {
    const form = page.getByRole("form", { name: "Nova operação manual" });
    await form.getByLabel("Valor (R$)").fill("-10");
    await form.getByRole("button", { name: "Salvar operação" }).click();
    await page.waitForTimeout(800);
    await expect(linhas).toHaveCount(antes);
  });
  await obs.passo("lançar operação válida", "linha nova na lista", async () => {
    const form = page.getByRole("form", { name: "Nova operação manual" });
    await form.getByLabel("Valor (R$)").fill("25,50");
    await form.getByLabel("Resultado (opcional)").selectOption("WIN");
    await form.getByLabel(/Setup/).fill("qa-setup");
    await form.getByRole("button", { name: "Salvar operação" }).click();
    await expect(linhas).toHaveCount(antes + 1, { timeout: 15_000 });
  });
  await obs.checar("diário com operação");
  await obs.passo("corrigir resultado para LOSS", "linha mostra LOSS", async () => {
    const id = (await linhas.first().getAttribute("data-testid"))!.replace("operacao-", "");
    await page.getByRole("button", { name: `Marcar LOSS na operação ${id}` }).click();
    await expect(linhas.first()).toContainText("LOSS", { timeout: 10_000 });
    await page.getByRole("button", { name: `Marcar empate na operação ${id}` }).click();
    await expect(linhas.first()).toContainText(/empate/i, { timeout: 10_000 });
  });
  await obs.passo("apagar a operação", "linha some (com confirmação)", async () => {
    obs.dialogo = "aceitar";
    const id = (await linhas.first().getAttribute("data-testid"))!.replace("operacao-", "");
    await page.getByRole("button", { name: `Apagar operação ${id}` }).click();
    await expect(linhas).toHaveCount(antes, { timeout: 10_000 });
    obs.dialogo = "dispensar";
  });
  await obs.passo("importar: lixo", "mensagem de erro/aviso, sem 5xx", async () => {
    await page.getByRole("tab", { name: "Importar histórico" }).click();
    await page.getByLabel("Tabela copiada da corretora").fill("isto não é uma tabela");
    await page.getByRole("button", { name: "Pré-visualizar" }).click();
    await expect(alerta(page).or(page.getByTestId("resumo-previa"))).toBeVisible();
  });
  await obs.passo("importar: tabela válida", "prévia com 1 válida e importação confirmada", async () => {
    await page.getByLabel("Tabela copiada da corretora").fill(`Data\tAtivo\tDireção\tValor\n${new Date(Date.now() - 4 * 3_600_000).toLocaleDateString("pt-BR")} 10:00\tBTC\tCompra\t10`);
    await page.getByRole("button", { name: "Pré-visualizar" }).click();
    await expect(page.getByTestId("resumo-previa")).toContainText(/válida/);
    await page.getByRole("button", { name: /Confirmar importação de/ }).click();
    await expect(page.getByText(/operação\(ões\) importada\(s\)/)).toBeVisible();
  });
  await obs.passo("estatísticas", "abre sem 'NaN' e com números", async () => {
    await page.getByRole("tab", { name: "Estatísticas" }).click();
    await page.waitForTimeout(800);
  });
  await obs.checar("diário: estatísticas");
  await obs.passo("preferências: salvar", "confirma 'Salvo' ou similar", async () => {
    await page.getByRole("tab", { name: "Preferências" }).click();
    const form = page.getByRole("form", { name: "Preferências do diário" });
    await form.getByRole("button").first().click();
    await expect(form.getByRole("status").or(form.getByRole("alert"))).toBeVisible();
  });
  await obs.checar("diário: preferências");
  await obs.passo("exportar CSV", "baixa um arquivo .csv", async () => {
    await page.getByRole("tab", { name: "Operações" }).click();
    const [dl] = await Promise.all([page.waitForEvent("download", { timeout: 15_000 }), page.getByRole("link", { name: "Exportar CSV" }).click()]);
    expect(dl.suggestedFilename()).toMatch(/\.csv$/);
  });
  await obs.auditar("diário", 20);
});

test("Risco e Histórico carregam e calculam", async ({ page }, info) => {
  const obs = new Observador(page, info, "/risco");
  await obs.visitar("/risco");
  await obs.passo("calculadora de risco", "equilíbrio e posição calculados", async () => {
    await page.getByLabel("Payout (%)").fill("86");
    await page.getByLabel("Banca (R$)").fill("1.000,00");
    await page.getByLabel("Risco por operação (%)").fill("1");
    await expect(page.getByTestId("equilibrio")).toContainText("53,76%");
    await expect(page.getByTestId("posicao")).toContainText("R$ 10,00");
    await expect(page.getByTestId("aviso-martingale")).toBeVisible();
  });
  await obs.passo("calculadora com valor absurdo", "não mostra NaN/Infinity", async () => {
    await page.getByLabel("Payout (%)").fill("0");
    await page.getByLabel("Banca (R$)").fill("-5");
    await page.waitForTimeout(400);
    expect(await page.locator("main").innerText()).not.toMatch(/NaN|Infinity/);
  });
  await obs.auditar("risco", 12);
  obs.pagina = "/historico";
  await obs.visitar("/historico", { auditar: true });
});

test("Perfil: dados, modo, senha (validações), contato com LGPD e Telegram", async ({ page }, info) => {
  const est = lerEstado();
  const obs = new Observador(page, info, "/perfil");
  obs.tolerar4xx = true; // senhas e telefones inválidos de propósito
  await obs.visitar("/perfil");
  await obs.passo("dados da conta", "mostra nome e e-mail do usuário", async () => {
    await expect(page.getByText(est.clientes.c.email)).toBeVisible();
  });
  await obs.passo("alternar Essencial/Avançado", "preferência salva e persiste ao recarregar", async () => {
    await page.getByRole("radio", { name: "Avançado" }).first().check({ force: true });
    await page.waitForTimeout(800);
    await page.reload();
    await expect(page.getByRole("radio", { name: "Avançado" }).first()).toBeChecked();
    await page.getByRole("radio", { name: "Essencial" }).first().check({ force: true });
  });
  await obs.passo("trocar senha: atual errada", "alerta", async () => {
    await page.getByLabel("Senha atual").fill("errada-qa-123");
    await page.getByLabel("Nova senha", { exact: true }).fill("NovaSenhaQa-12345");
    await page.getByLabel("Confirme a nova senha").fill("NovaSenhaQa-12345");
    await page.getByRole("button", { name: "Alterar senha" }).click();
    await expect(alerta(page)).toBeVisible();
  });
  await obs.passo("trocar senha: confirmação diferente", "alerta", async () => {
    await page.getByLabel("Senha atual").fill(est.clientes.c.senha);
    await page.getByLabel("Confirme a nova senha").fill("Diferente-12345");
    await page.getByRole("button", { name: "Alterar senha" }).click();
    await expect(alerta(page)).toContainText(/conferem|iguais|coincid|diferen/i);
  });
  await obs.passo("trocar senha: nova curta", "alerta de mínimo de caracteres", async () => {
    await page.getByLabel("Nova senha", { exact: true }).fill("curta");
    await page.getByLabel("Confirme a nova senha").fill("curta");
    await page.getByRole("button", { name: "Alterar senha" }).click();
    await expect(alerta(page)).toContainText(/10|m[ií]nimo|curta/i);
  });
  await obs.checar("perfil: erros de senha");

  const contato = page.getByRole("form").filter({ has: page.getByLabel("Telefone com DDD (opcional)") });
  await obs.passo("telefone sem consentimento", "recusa ou ignora sem gravar o número", async () => {
    await page.getByLabel("Telefone com DDD (opcional)").fill("11987654321");
    await page.getByRole("checkbox", { name: /Autorizo/ }).uncheck();
    await page.getByRole("button", { name: "Salvar contato" }).click();
    await expect(page.getByText(/Contato salvo|Consentimento retirado/).or(alerta(page))).toBeVisible();
    const r = await api(page, "GET", "/api/eu/contato");
    expect((r.json as { telefone: string | null }).telefone ?? null, "telefone gravado sem consentimento").toBeNull();
  });
  await obs.passo("telefone inválido com consentimento", "mensagem de telefone inválido", async () => {
    await page.getByLabel("Telefone com DDD (opcional)").fill("123");
    await page.getByRole("checkbox", { name: /Autorizo/ }).check();
    await page.getByRole("button", { name: "Salvar contato" }).click();
    await expect(alerta(page)).toBeVisible();
  });
  await obs.passo("telefone válido com consentimento (LGPD)", "salva e mostra data do consentimento", async () => {
    await page.getByLabel("Telefone com DDD (opcional)").fill("(11) 98765-4321");
    await page.getByRole("button", { name: "Salvar contato" }).click();
    await expect(page.getByText("Contato salvo.")).toBeVisible();
    await expect(page.getByText(/Consentimento dado em/)).toBeVisible();
  });
  await obs.passo("retirar consentimento", "telefone é apagado", async () => {
    await page.getByRole("checkbox", { name: /Autorizo/ }).uncheck();
    await page.getByRole("button", { name: "Salvar contato" }).click();
    await page.waitForTimeout(800);
    const r = await api(page, "GET", "/api/eu/contato");
    expect((r.json as { telefone: string | null }).telefone ?? null).toBeNull();
  });
  await obs.passo("Telegram: tela de ligação", "botão Conectar gera link, ou aviso de indisponível", async () => {
    const botao = page.getByRole("button", { name: "Conectar Telegram" });
    if (await botao.count()) {
      await botao.click();
      await page.waitForTimeout(1_000);
      await expect(page.getByRole("link", { name: "Abrir o bot no Telegram" }).or(alerta(page))).toBeVisible();
    } else {
      await expect(page.getByText(/indispon[ií]vel/)).toBeVisible();
    }
  });
  await obs.checar("perfil");
  await obs.auditar("perfil", 20);
});

test("Perfil: troca de senha completa (desktop) e volta à senha original", async ({ browser }, info) => {
  test.skip(info.project.name !== "desktop", "mexe na senha da conta: uma vez só");
  const est = lerEstado();
  const c = est.clientes.senha;
  const ctx = await browser.newContext({ baseURL: `http://localhost:${process.env.SINAIS_E2E_PORTA ?? 3100}`, locale: "pt-BR" });
  const page = await ctx.newPage();
  const obs = new Observador(page, info, "/perfil (trocar senha)");
  try {
    await entrarPelaTela(page, c.email, c.senha);
    await page.goto("/perfil");
    const nova = "OutraSenhaQa-98765";
    const trocar = async (atual: string, proxima: string) => {
      await page.getByLabel("Senha atual").fill(atual);
      await page.getByLabel("Nova senha", { exact: true }).fill(proxima);
      await page.getByLabel("Confirme a nova senha").fill(proxima);
      await page.getByRole("button", { name: "Alterar senha" }).click();
      await expect(page.getByText(/Senha alterada/)).toBeVisible({ timeout: 15_000 });
    };
    await obs.passo("trocar a senha", "mensagem de sucesso e sessão segue válida", async () => {
      await trocar(c.senha, nova);
      await page.reload();
      await expect(page.getByRole("heading", { name: "Perfil" })).toBeVisible();
    });
    await obs.passo("senha antiga deixa de valer", "login com a antiga falha; com a nova funciona", async () => {
      const ctx2 = await browser.newContext({ baseURL: `http://localhost:${process.env.SINAIS_E2E_PORTA ?? 3100}` });
      const p2 = await ctx2.newPage();
      await p2.goto("/login");
      await p2.getByLabel("E-mail").fill(c.email);
      await p2.getByLabel("Senha").fill(c.senha);
      await p2.getByRole("button", { name: "Entrar" }).click();
      await expect(alerta(p2)).toBeVisible();
      await ctx2.close();
    });
    await obs.passo("voltar à senha original", "troca de volta", async () => {
      await trocar(nova, c.senha);
    });
    await obs.checar("perfil após trocar senha");
  } finally {
    await ctx.close();
  }
});

test("Minha assinatura, checkout e Assinatura", async ({ page }, info) => {
  const est = lerEstado();
  const obs = new Observador(page, info, "/minha-assinatura");
  await obs.visitar("/minha-assinatura");
  await obs.passo("situação da assinatura", "mostra plano, 'ativa' e vencimento", async () => {
    await expect(page.getByText(/ativa/i).first()).toBeVisible();
    await expect(page.getByText(/QA Completo/)).toBeVisible();
  });
  await obs.passo("baixar meus dados (LGPD)", "baixa um JSON", async () => {
    const [dl] = await Promise.all([page.waitForEvent("download", { timeout: 15_000 }), page.getByRole("button", { name: /dados/i }).first().click()]);
    expect(dl.suggestedFilename()).toMatch(/\.json$/);
  });
  await obs.auditar("minha assinatura", 12);
  obs.pagina = `/checkout/${est.planoId}`;
  await obs.visitar(`/checkout/${est.planoId}`);
  await obs.resumo("checkout (cliente)");
  await obs.passo("iniciar o checkout (sem pagar)", "gera Pix, ou pede verificação de e-mail, ou diz que pagamento está indisponível", async () => {
    const gerar = page.getByRole("button", { name: /gerar|pix|pagar/i }).first();
    if (await gerar.count()) {
      await gerar.click();
      await page.waitForTimeout(2_000);
      await obs.resumo("checkout após gerar Pix");
    } else {
      await expect(page.getByText(/verific|confirm|indispon[ií]ve(l|is)|n[ãa]o est[áa] [àa] venda/i).first()).toBeVisible();
    }
  });
  await obs.checar("checkout");
  obs.pagina = "/checkout/999999";
  await obs.visitar("/checkout/999999");
  await obs.passo("plano inexistente", 'diz "não está à venda"', async () => {
    await expect(page.getByText(/n[ãa]o est[áa] [àa] venda|verific/i).first()).toBeVisible();
  });
  obs.pagina = "/checkout/abc";
  obs.tolerar4xx = true;
  await obs.visitar("/checkout/abc", { esperado: 404 });
  obs.tolerar4xx = false;
  obs.pagina = "/assinatura";
  await obs.visitar("/assinatura");
});

test("404: rota inexistente, logado, mostra a página própria em português", async ({ page }, info) => {
  const obs = new Observador(page, info, "/rota-que-nao-existe-qa (logado)");
  obs.tolerar4xx = true;
  await obs.visitar("/rota-que-nao-existe-qa", { esperado: 404, auditar: true });
  await obs.passo("texto da página 404", "mensagem em português e caminho de volta", async () => {
    await expect(page.getByRole("heading", { level: 1, name: /não encontrada/i })).toBeVisible();
    await expect(page.getByRole("link", { name: /in[ií]cio/i })).toBeVisible();
  });
  await obs.passo("404 sem detalhes técnicos", "sem stack trace nem texto em inglês", async () => {
    const t = await page.locator("body").innerText();
    expect(t).not.toMatch(/at \w+ \(|\.tsx?:\d+|could not be found/i);
  });
});
