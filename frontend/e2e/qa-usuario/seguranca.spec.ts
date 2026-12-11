import { expect, test, type Browser, type Page } from "@playwright/test";
import { api, arquivoSessao, entrarPelaTela, lerEstado, nota, ORIGEM, Observador } from "./ajuda";

// Segurança vista pelo usuário: deslogado, cliente tentando áreas de admin, isolamento entre clientes,
// sessão adulterada, sessão encerrada e limites de plano. Falhas aqui são críticas.
const PROTEGIDAS = ["/terminal", "/historico", "/diario", "/risco", "/aprender", "/treino", "/perfil", "/aprender/qualquer-aula", "/admin", "/admin/usuarios", "/admin/planos", "/admin/telegram", "/admin/lgpd"];

const ADMIN_GET = ["/api/admin/usuarios", "/api/admin/planos", "/api/admin/acessos", "/api/admin/auditoria", "/api/admin/qualidade", "/api/admin/negocio", "/api/admin/saude", "/api/admin/telegram", "/api/admin/telegram/posts", "/api/admin/sombra/resumo", "/api/admin/sombra/sinais", "/api/admin/alertas", "/api/admin/diario/agregado", "/api/admin/ia/feed", "/api/admin/ia/estatisticas", "/api/admin/ia/pesos", "/api/admin/ia/operacoes", "/api/admin/corretoras/exnova/payout"];

async function como(browser: Browser, quem: "a" | "b" | "c" | "d" | "admin"): Promise<{ page: Page; fechar: () => Promise<void> }> {
  const ctx = await browser.newContext({ storageState: arquivoSessao(quem), baseURL: ORIGEM, locale: "pt-BR" });
  const page = await ctx.newPage();
  return { page, fechar: () => ctx.close() };
}

const operacao = (extra: Record<string, unknown> = {}) => ({
  simbolo: "BTCUSDT",
  direcao: "COMPRA",
  expiracao: "5m",
  corretora: "exnova",
  entrada_t: Date.now() - 2 * 3_600_000,
  valor_centavos: 1000,
  payout: 0.85,
  resultado: "WIN",
  nota: "dado privado do cliente B",
  setup: "qa",
  ...extra,
});

test("deslogado: páginas protegidas redirecionam ao login e as APIs respondem 401", async ({ page }, info) => {
  const obs = new Observador(page, info, "segurança: deslogado");
  for (const caminho of PROTEGIDAS) {
    await obs.passo(`deslogado abre ${caminho}`, "redireciona a /login?proximo=…", async () => {
      await page.goto(caminho);
      await expect(page).toHaveURL(/\/login\?proximo=/);
      await expect(page.getByLabel("E-mail")).toBeVisible();
    }, "critica");
  }
  for (const caminho of ["/api/eu", "/api/diario/operacoes", "/api/ativos", "/api/admin/usuarios", "/api/alertas", "/api/aprender/trilhas", "/api/telegram", "/api/eu/contato", "/api/pagamentos"]) {
    await obs.passo(`deslogado GET ${caminho}`, "401", async () => {
      const r = await page.request.get(caminho, { failOnStatusCode: false });
      expect(r.status(), await r.text()).toBe(401);
    }, "critica");
  }
  await obs.passo("deslogado POST sem sessão", "401/403", async () => {
    const r = await page.request.post("/api/diario/operacoes", { data: operacao(), failOnStatusCode: false });
    expect([401, 403]).toContain(r.status());
  }, "critica");
  await obs.passo("cabeçalhos de segurança", "X-Frame-Options, nosniff, Referrer-Policy", async () => {
    const r = await page.request.get("/");
    const h = r.headers();
    expect(h["x-frame-options"]).toBe("DENY");
    expect(h["x-content-type-options"]).toBe("nosniff");
    expect(h["referrer-policy"]).toBeTruthy();
    expect(h["x-powered-by"]).toBeUndefined();
  }, "media");
});

test("sessão adulterada: cookie inválido volta ao login em vez de tela quebrada", async ({ browser }, info) => {
  const ctx = await browser.newContext({ baseURL: ORIGEM });
  await ctx.addCookies([{ name: "sinais_sessao", value: "token-falso-qa", url: ORIGEM }]);
  const page = await ctx.newPage();
  const obs = new Observador(page, info, "segurança: cookie falso");
  await obs.passo("/terminal com cookie falso", "vai para /login (ou mostra aviso claro), sem tela em branco", async () => {
    await page.goto("/terminal");
    await expect(page).toHaveURL(/\/login/, { timeout: 15_000 });
  }, "alta");
  await obs.passo("/diario com cookie falso", "vai para /login", async () => {
    await page.goto("/diario");
    await expect(page).toHaveURL(/\/login/, { timeout: 15_000 });
  }, "alta");
  await obs.passo("/admin/usuarios com cookie falso", "vai para /login", async () => {
    await page.goto("/admin/usuarios");
    await expect(page).toHaveURL(/\/login/, { timeout: 15_000 });
  }, "alta");
  await ctx.close();
});

test("sessão encerrada no logout não pode ser reaproveitada", async ({ browser }, info) => {
  const est = lerEstado();
  const c = est.clientes.login;
  const ctx = await browser.newContext({ baseURL: ORIGEM });
  const page = await ctx.newPage();
  const obs = new Observador(page, info, "segurança: sessão após logout");
  await entrarPelaTela(page, c.email, c.senha);
  const cookies = await ctx.cookies();
  const sessao = cookies.find((k) => k.name === "sinais_sessao");
  expect(sessao, "cookie de sessão").toBeTruthy();
  expect((await api(page, "POST", "/api/auth/logout")).status).toBe(204);
  const ctx2 = await browser.newContext({ baseURL: ORIGEM });
  await ctx2.addCookies([{ name: "sinais_sessao", value: sessao!.value, url: ORIGEM }]);
  await obs.passo("reusar o cookie antigo", "GET /api/eu devolve 401", async () => {
    const r = await ctx2.request.get("/api/eu", { failOnStatusCode: false });
    expect(r.status()).toBe(401);
  }, "critica");
  await ctx2.close();
  await ctx.close();
});

test("cliente comum não abre telas nem APIs de admin", async ({ browser }, info) => {
  const { page, fechar } = await como(browser, "a");
  const obs = new Observador(page, info, "segurança: cliente → admin");
  for (const caminho of ["/admin", "/admin/usuarios", "/admin/planos", "/admin/lgpd", "/admin/telegram", "/admin/mente-da-ia", "/admin/saude"]) {
    await obs.passo(`cliente abre ${caminho}`, "vê 'Acesso restrito' (ou é redirecionado), sem dados administrativos", async () => {
      await page.goto(caminho);
      await page.waitForTimeout(1_200);
      const naoAdmin = await page.getByText("Acesso restrito").isVisible().catch(() => false);
      const login = /\/login|\/terminal/.test(page.url());
      expect(naoAdmin || login, `url=${page.url()}`).toBeTruthy();
      expect(await page.locator("body").innerText()).not.toContain(lerEstado().clientes.b.email);
    }, "critica");
  }
  for (const caminho of ADMIN_GET) {
    await obs.passo(`cliente GET ${caminho}`, "403", async () => {
      const r = await api(page, "GET", caminho);
      expect(r.status, r.texto.slice(0, 200)).toBe(403);
    }, "critica");
  }
  const b = lerEstado().clientes.b;
  const mutacoes: [string, string, unknown][] = [
    ["POST", "/api/admin/usuarios", { email: "x@example.com", nome: "x", senha_temporaria: "SenhaTemp-12345", plano: 1 }],
    ["PATCH", `/api/admin/usuarios/${b.id}`, { status: "bloqueado" }],
    ["POST", "/api/admin/planos", { nome: "hack", duracao_dias: 1, preco_centavos: 0, recursos: { ativos: [], expiracoes: [], modo_avancado: true, cursos: true } }],
    ["POST", "/api/admin/assinaturas", { usuario_id: 1, plano_id: 1, inicio: 0, fim: 9_999_999_999_999 }],
    ["POST", `/api/admin/lgpd/usuarios/${b.id}/anonimizar`, {}],
    ["GET", `/api/admin/lgpd/usuarios/${b.id}/exportar`, undefined],
    ["PUT", "/api/admin/corretoras/exnova/payout", []],
    ["POST", "/api/admin/sombra/rearmar", {}],
    ["POST", "/api/admin/telegram/posts", { texto: "x" }],
  ];
  for (const [m, caminho, corpo] of mutacoes) {
    await obs.passo(`cliente ${m} ${caminho}`, "403 e nada muda", async () => {
      const r = await api(page, m as "GET", caminho, corpo);
      expect(r.status, r.texto.slice(0, 200)).toBe(403);
    }, "critica");
  }
  await obs.passo("conta de B segue ativa", "cliente A não bloqueou B", async () => {
    const adm = await como(browser, "admin");
    const r = await api(adm.page, "GET", `/api/admin/usuarios?busca=${encodeURIComponent(b.email)}`);
    expect((r.json as { status: string }[])[0]?.status).toBe("ativo");
    await adm.fechar();
  }, "critica");
  await obs.passo("escalonamento de papel por mass assignment", "papel não muda e é recusado", async () => {
    for (const corpo of [{ papel: "admin" }, { modo: "avancado", papel: "admin", usuario_id: b.id }]) {
      const r = await api(page, "PATCH", "/api/eu/preferencias", corpo);
      expect([400, 422]).toContain(r.status);
    }
    const eu = await api(page, "GET", "/api/eu");
    expect((eu.json as { papel: string }).papel).toBe("cliente");
  }, "critica");
  await obs.passo("mutação sem CSRF", "403", async () => {
    const r = await page.request.post("/api/diario/operacoes", { data: operacao(), headers: { Origin: ORIGEM }, failOnStatusCode: false });
    expect(r.status()).toBe(403);
  }, "alta");
  await obs.passo("mutação com CSRF errado", "403", async () => {
    const r = await page.request.post("/api/diario/operacoes", { data: operacao(), headers: { "X-CSRF-Token": "errado", Origin: ORIGEM }, failOnStatusCode: false });
    expect(r.status()).toBe(403);
  }, "alta");
  await fechar();
});

test("um cliente não lê nem altera os dados de outro (diário, alertas, perfil)", async ({ browser }, info) => {
  const est = lerEstado();
  const A = await como(browser, "a");
  const B = await como(browser, "b");
  const obs = new Observador(A.page, info, "segurança: isolamento A × B");

  const criada = await api(B.page, "POST", "/api/diario/operacoes", operacao({ nota: `privado-${Date.now()}` }));
  expect(criada.status, criada.texto).toBe(201);
  const idB = (criada.json as { id: number; nota: string }).id;
  const notaB = (criada.json as { nota: string }).nota;
  const alertaB = await api(B.page, "POST", "/api/alertas", { simbolo: "BTCUSDT", tipo: "preco", parametros: { nivel: 1, sentido: "acima" } });
  nota(`alerta de B: ${alertaB.status} ${alertaB.texto.slice(0, 120)}`);

  await obs.passo("A lista o diário", "não contém a operação de B", async () => {
    const r = await api(A.page, "GET", "/api/diario/operacoes");
    expect(r.status).toBe(200);
    expect(r.texto).not.toContain(notaB);
    expect((r.json as { id: number }[]).map((o) => o.id)).not.toContain(idB);
  }, "critica");
  await obs.passo("A edita a operação de B", "404/403", async () => {
    const r = await api(A.page, "PATCH", `/api/diario/operacoes/${idB}`, { nota: "adulterada por A" });
    expect([403, 404]).toContain(r.status);
  }, "critica");
  await obs.passo("A apaga a operação de B", "404/403", async () => {
    const r = await api(A.page, "DELETE", `/api/diario/operacoes/${idB}`);
    expect([403, 404]).toContain(r.status);
  }, "critica");
  await obs.passo("A tenta anexar print de B / ler prints de B", "404/403 ou lista vazia", async () => {
    const r = await api(A.page, "GET", `/api/diario/prints/${idB}`);
    expect([403, 404]).toContain(r.status);
    const l = await api(A.page, "GET", "/api/diario/prints");
    expect(l.status).toBe(200);
  }, "alta");
  await obs.passo("A cria operação apontando para print de B", "recusa ou ignora (sem vazar)", async () => {
    const r = await api(A.page, "POST", "/api/diario/operacoes", operacao({ print_id: idB }));
    expect([201, 403, 404, 422]).toContain(r.status);
    if (r.status === 201) expect((r.json as { print_id: number | null }).print_id).not.toBe(idB);
  }, "alta");
  await obs.passo("A exporta CSV / estatísticas", "só os próprios dados", async () => {
    const csv = await api(A.page, "GET", "/api/diario/exportar.csv");
    expect(csv.texto).not.toContain(notaB);
    const est2 = await api(A.page, "GET", "/api/diario/relatorio-semanal");
    expect(est2.texto).not.toContain(notaB);
  }, "critica");
  await obs.passo("operação de B intacta", "B ainda a vê, sem alteração", async () => {
    const r = await api(B.page, "GET", "/api/diario/operacoes");
    const op = (r.json as { id: number; nota: string }[]).find((o) => o.id === idB);
    expect(op?.nota).toBe(notaB);
  }, "critica");
  if (alertaB.status === 201) {
    const idAlerta = (alertaB.json as { id: number }).id;
    await obs.passo("A remove/dispara o alerta de B", "404/403", async () => {
      const d = await api(A.page, "DELETE", `/api/alertas/${idAlerta}`);
      expect([403, 404]).toContain(d.status);
      const p = await api(A.page, "POST", `/api/alertas/${idAlerta}/disparado`);
      expect([403, 404]).toContain(p.status);
      const l = await api(A.page, "GET", "/api/alertas");
      expect((l.json as { id: number }[]).map((x) => x.id)).not.toContain(idAlerta);
    }, "critica");
  }
  await obs.passo("perfil: /api/eu devolve só o próprio usuário", "e-mail de A, nunca de B", async () => {
    const eu = await api(A.page, "GET", "/api/eu");
    expect((eu.json as { email: string }).email).toBe(est.clientes.a.email);
    for (const caminho of [`/api/eu?usuario_id=${est.clientes.b.id}`, `/api/eu?id=${est.clientes.b.id}`, `/api/eu/contato?usuario_id=${est.clientes.b.id}`, `/api/telegram?usuario_id=${est.clientes.b.id}`]) {
      const r = await api(A.page, "GET", caminho);
      expect(r.texto, caminho).not.toContain(est.clientes.b.email);
    }
  }, "critica");
  await obs.passo("A tenta mexer nos dados de B pelo perfil", "recusado (422) e B não muda", async () => {
    for (const rota of ["/api/eu/preferencias", "/api/eu/contato"]) {
      const r = await api(A.page, rota.endsWith("contato") ? "PUT" : "PATCH", rota, { usuario_id: est.clientes.b.id, modo: "avancado", consentimento: false, telefone: null });
      expect([400, 422]).toContain(r.status);
    }
    const r = await api(A.page, "POST", "/api/eu/senha", { senha_atual: "x", senha_nova: "SenhaQualquer-12345", usuario_id: est.clientes.b.id });
    expect([400, 401, 403, 422]).toContain(r.status);
  }, "critica");
  await api(B.page, "DELETE", `/api/diario/operacoes/${idB}`);
  await A.fechar();
  await B.fechar();
});

test("limites do plano básico: sem ETH, cursos e treino", async ({ browser }, info) => {
  const D = await como(browser, "d");
  const obs = new Observador(D.page, info, "segurança: plano básico");
  await obs.passo("API de aulas", "403 (recurso não incluído)", async () => {
    expect((await api(D.page, "GET", "/api/aprender/trilhas")).status).toBe(403);
  }, "alta");
  await obs.passo("candles de ETH", "403", async () => {
    expect((await api(D.page, "GET", "/api/candles?simbolo=ETHUSDT&tg=1m&limite=5")).status).toBe(403);
  }, "alta");
  await obs.passo("expiração fora do plano", "sinais de 1m/5m recusados ou filtrados", async () => {
    const r = await api(D.page, "POST", "/api/diario/entrei", { simbolo: "BTCUSDT", direcao: "COMPRA", expiracao: "1m" });
    expect([201, 403, 422]).toContain(r.status);
  }, "media");
  await obs.passo("tela Aprender no plano básico", "mensagem clara de recurso não incluído (sem erro técnico)", async () => {
    await D.page.goto("/aprender");
    await expect(D.page.getByText(/n[ãa]o (est[áa] )?inclu[ií]d|plano|upgrade|assin/i).first()).toBeVisible({ timeout: 15_000 });
    await obs.checar("aprender no plano básico");
  });
  await obs.passo("tela Treino no plano básico", "mensagem clara", async () => {
    await D.page.goto("/treino");
    await expect(D.page.getByText(/n[ãa]o (est[áa] )?inclu[ií]d|plano|upgrade|assin/i).first()).toBeVisible({ timeout: 15_000 });
    await obs.checar("treino no plano básico");
  });
  await obs.passo("terminal no plano básico", "carrega só com BTC", async () => {
    await obs.visitar("/terminal");
  });
  await D.fechar();
});
