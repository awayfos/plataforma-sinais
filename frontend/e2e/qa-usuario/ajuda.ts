// QA exploratório "como usuário": utilitários compartilhados (achados, observador de página, auditoria de
// links e botões). Nada aqui simula o backend: a suíte roda contra a pilha real (ver .github/workflows/qa-usuario.yml).
import { expect, type Locator, type Page, type TestInfo } from "@playwright/test";
import { appendFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { codigoTotp } from "../../e2e-real/totp";

export const DIR = join(process.cwd(), "qa-estado");
export const ORIGEM = `http://localhost:${process.env.SINAIS_E2E_PORTA ?? 3100}`;

export type Severidade = "critica" | "alta" | "media" | "baixa";

export interface Achado {
  pagina: string;
  acao: string;
  esperado: string;
  obtido: string;
  severidade: Severidade;
  viewport: string;
}

/** Achados que outros agentes estão corrigindo (gráfico, zonas, candles 1D, Leitura da IA): listados, sem reprovar. */
export const CONHECIDOS: { re: RegExp; dono: string }[] = [];

export function registrar(a: Achado): void {
  mkdirSync(DIR, { recursive: true });
  appendFileSync(join(DIR, "achados.jsonl"), `${JSON.stringify(a)}\n`);
  process.stdout.write(`QA-ACHADO ${JSON.stringify(a)}\n`);
}

export function nota(texto: string): void {
  process.stdout.write(`QA-NOTA ${texto}\n`);
}

// ------------------------------------------------------------------ estado entre projetos
export interface Conta {
  email: string;
  senha: string;
  id: number;
}
export interface Estado {
  admin: { email: string; senha: string; totp: string };
  admin2: { email: string; senha: string; totp: string } | null;
  planoId: number;
  planoBasicoId: number;
  clientes: Record<"a" | "b" | "c" | "d" | "login" | "bloqueio" | "senha", Conta>;
}

export const arquivoSessao = (nome: string) => join(DIR, `${nome}.json`);

export function lerEstado(): Estado {
  return JSON.parse(readFileSync(join(DIR, "estado.json"), "utf8")) as Estado;
}

export function gravarEstado(e: Estado): void {
  mkdirSync(DIR, { recursive: true });
  writeFileSync(join(DIR, "estado.json"), JSON.stringify(e));
}

// ------------------------------------------------------------------ TOTP (o backend recusa o mesmo passo duas vezes)
export async function proximoCodigoTotp(segredo: string): Promise<string> {
  const arq = join(DIR, `totp-${segredo.slice(0, 6)}.txt`);
  const passo = (ms: number) => Math.floor(ms / 30_000);
  const ultimo = existsSync(arq) ? Number(readFileSync(arq, "utf8")) : -1;
  if (passo(Date.now()) <= ultimo) {
    const falta = (ultimo + 1) * 30_000 - Date.now() + 1_500;
    await new Promise((r) => setTimeout(r, Math.max(falta, 0)));
  }
  writeFileSync(arq, String(passo(Date.now())));
  return codigoTotp(segredo);
}

// ------------------------------------------------------------------ API como o navegador (cookies + CSRF)
export async function api(
  page: Page,
  metodo: "GET" | "POST" | "PUT" | "PATCH" | "DELETE",
  caminho: string,
  corpo?: unknown,
): Promise<{ status: number; json: unknown; texto: string }> {
  const csrf = (await page.context().cookies()).find((c) => c.name === "sinais_csrf")?.value ?? "";
  const r = await page.request.fetch(caminho, {
    method: metodo,
    headers: { "X-CSRF-Token": csrf, Origin: ORIGEM },
    data: corpo,
    maxRedirects: 0,
    failOnStatusCode: false,
  });
  const texto = await r.text();
  let json: unknown = null;
  try {
    json = JSON.parse(texto);
  } catch {
    /* corpo não JSON */
  }
  return { status: r.status(), json, texto };
}

/** Alertas com texto (o Next injeta um role="alert" vazio, o anunciador de rotas, que atrapalha getByRole("alert")). */
export function alerta(onde: Page | Locator): Locator {
  return onde.getByRole("alert").filter({ hasText: /\S/ });
}

/** Sai da conta como o usuário: botão "Sair" do cabeçalho, ou o menu do usuário no terminal. */
export async function sair(page: Page): Promise<void> {
  const direto = page.getByRole("button", { name: "Sair", exact: true });
  if (await direto.isVisible().catch(() => false)) return direto.click();
  await page.getByRole("button", { name: "Menu do usuário" }).click();
  await page.getByRole("menuitem", { name: /sair/i }).click();
}

// ------------------------------------------------------------------ login pela interface
export async function entrarPelaTela(page: Page, email: string, senha: string, segredoTotp?: string): Promise<void> {
  await page.goto("/login");
  await page.getByLabel("E-mail").fill(email);
  await page.getByLabel("Senha").fill(senha);
  await page.getByRole("button", { name: "Entrar" }).click();
  if (segredoTotp) {
    const campo = page.getByLabel("Código de verificação");
    await expect(campo).toBeVisible({ timeout: 15_000 });
    await campo.fill(await proximoCodigoTotp(segredoTotp));
    await page.getByRole("button", { name: "Verificar" }).click();
  }
  await expect(page).toHaveURL(/\/terminal/, { timeout: 30_000 });
}

// ------------------------------------------------------------------ observador
interface Evento {
  tipo: string;
  texto: string;
  url: string;
}

function severidadeConsole(texto: string): Severidade {
  if (/Failed to load resource/.test(texto)) {
    if (/status of (401|403)/.test(texto)) return "baixa";
    if (/status of 404/.test(texto)) return "media";
    return "media";
  }
  return "media";
}

const ANSI = new RegExp(`${String.fromCharCode(27)}\\[[0-9;]*m`, "g");
const TEXTO_RUIM = /(?<![\w.-])(undefined|NaN|null)(?![\w-])|\[object Object\]/;

const NAO_CLICAR =
  /sair|logout|apagar|excluir|remover|tirar|desvincular|anonimizar|gerar|pagar|assinar|salvar|enviar|criar|importar|cadastrar|entrei|encerrar|bloquear|desativar|redefinir|rearmar|limpar|resetar|baixar|exportar|capturar|tela cheia|publicar|agendar|cancelar|confirmar|verificar|entrar|começar|iniciar|nova rodada|responder|compra|venda|n[aã]o operar|desfazer|refazer/i;

export class Observador {
  viewport: string;
  pagina: string;
  dialogo: "dispensar" | "aceitar" = "dispensar";
  /** Ligue durante testes que de propósito mandam dados inválidos: "Failed to load resource ... 4xx" é esperado. */
  tolerar4xx = false;
  private eventos: Evento[] = [];
  private requisicoes = 0;
  private dialogos = 0;
  private downloads = 0;
  achados = 0;

  constructor(
    readonly page: Page,
    info: TestInfo,
    pagina: string,
  ) {
    this.viewport = info.project.name;
    this.pagina = pagina;
    // A dica "Adicionar à tela inicial" (PWA) é um diálogo fixo que cobre cliques no mobile; o usuário a dispensa uma vez.
    page.addInitScript(() => {
      try {
        localStorage.setItem("sinais_dica_instalar", "1");
      } catch {
        /* sem localStorage */
      }
    }).catch(() => undefined);
    page.on("console", (m) => {
      if (m.type() === "error") this.eventos.push({ tipo: "console", texto: m.text().slice(0, 300), url: m.location().url });
    });
    page.on("pageerror", (e) => this.eventos.push({ tipo: "excecao", texto: e.message.slice(0, 300), url: page.url() }));
    page.on("response", (r) => {
      if (r.status() >= 500) this.eventos.push({ tipo: "http5xx", texto: `${r.request().method()} ${r.url()} -> ${r.status()}`, url: r.url() });
    });
    page.on("requestfailed", (r) => {
      const falha = r.failure()?.errorText ?? "";
      if (/ERR_ABORTED|NS_BINDING_ABORTED/.test(falha)) return;
      this.eventos.push({ tipo: "falha-de-rede", texto: `${r.method()} ${r.url()} ${falha}`, url: r.url() });
    });
    page.on("request", () => this.requisicoes++);
    page.on("download", () => this.downloads++);
    page.on("dialog", (d) => {
      this.dialogos++;
      const acao = this.dialogo === "aceitar" ? d.accept() : d.dismiss();
      acao.catch(() => undefined);
    });
  }

  achar(acao: string, esperado: string, obtido: string, severidade: Severidade): void {
    this.achados++;
    registrar({ pagina: this.pagina, acao, esperado, obtido, severidade, viewport: this.viewport });
  }

  /** Descarrega erros de console e de rede acumulados desde a última checagem. */
  descarregar(acao: string): void {
    const vistos = new Set<string>();
    for (const e of this.eventos.splice(0)) {
      const chave = `${e.tipo}|${e.texto}`;
      if (vistos.has(chave)) continue;
      vistos.add(chave);
      if (e.tipo === "http5xx") this.achar(acao, "nenhuma resposta 5xx", e.texto, "alta");
      else if (e.tipo === "excecao") this.achar(acao, "sem exceção JS não tratada", e.texto, "alta");
      else if (e.tipo === "falha-de-rede") this.achar(acao, "nenhuma requisição falhando", e.texto, "media");
      else if (this.tolerar4xx && /Failed to load resource.*status of 4\d\d/.test(e.texto)) continue;
      else this.achar(acao, "sem erros no console", `${e.texto} @ ${e.url}`, severidadeConsole(e.texto));
    }
  }

  /** Console, rede e as checagens de DOM (texto ruim, imagens, estouro horizontal no mobile, página vazia). */
  async checar(acao: string, opcoes: { semOverflow?: boolean } = {}): Promise<void> {
    await this.page.waitForLoadState("networkidle", { timeout: 3_000 }).catch(() => undefined);
    await this.page.waitForTimeout(400);
    this.descarregar(acao);
    const dom = await this.page
      .evaluate(() => {
        const corpo = document.body?.innerText ?? "";
        const imgs = [...document.images]
          .filter((i) => i.getClientRects().length > 0 && i.complete && i.naturalWidth === 0 && i.currentSrc)
          .map((i) => i.currentSrc)
          .slice(0, 10);
        const largura = window.innerWidth;
        const total = document.documentElement.scrollWidth;
        const culpados: string[] = [];
        if (total > largura + 1) {
          for (const el of document.querySelectorAll("body *")) {
            const r = el.getBoundingClientRect();
            if (r.width > 0 && r.right > largura + 1) {
              culpados.push(`${el.tagName.toLowerCase()}.${String((el as HTMLElement).className).slice(0, 50)} (${Math.round(r.right)}px)`);
              if (culpados.length >= 4) break;
            }
          }
        }
        return { corpo, imgs, largura, total, culpados };
      })
      .catch(() => null);
    if (!dom) return;
    const m = TEXTO_RUIM.exec(dom.corpo);
    if (m) {
      const i = m.index;
      this.achar(acao, 'sem "undefined", "NaN" ou "null" visíveis', `…${dom.corpo.slice(Math.max(0, i - 40), i + 40).replace(/\s+/g, " ")}…`, "alta");
    }
    if (dom.corpo.trim().length < 15) this.achar(acao, "página com conteúdo", "página praticamente vazia", "alta");
    for (const src of dom.imgs) {
      const r = await this.page.request.get(src, { failOnStatusCode: false }).catch(() => null);
      const tipo = r?.headers()["content-type"] ?? "";
      if (!r || !r.ok() || !/image\//.test(tipo)) this.achar(acao, "imagens carregando", `imagem quebrada: ${src.slice(0, 120)}`, "media");
    }
    if (this.viewport === "mobile" && !opcoes.semOverflow && dom.total > dom.largura + 1) {
      this.achar(acao, "sem rolagem horizontal no mobile", `scrollWidth ${dom.total} > ${dom.largura}; ${dom.culpados.join(" | ")}`, "media");
    }
  }

  /** Navega e registra status HTTP, resumo do texto e as checagens. Devolve o status. */
  async visitar(caminho: string, opcoes: { esperado?: number; auditar?: boolean; aguardar?: () => Promise<void> } = {}): Promise<number> {
    const esperado = opcoes.esperado ?? 200;
    const resp = await this.page.goto(caminho, { waitUntil: "domcontentloaded" });
    const status = resp?.status() ?? 0;
    if (opcoes.aguardar) await opcoes.aguardar().catch(() => undefined);
    await this.checar(`abrir ${caminho}`);
    if (status !== esperado && !(esperado === 200 && status >= 300 && status < 400)) {
      this.achar(`abrir ${caminho}`, `HTTP ${esperado}`, `HTTP ${status}`, status >= 500 ? "alta" : "media");
    }
    await this.resumo(caminho, status);
    if (opcoes.auditar) await this.auditar(caminho);
    return status;
  }

  async resumo(rotulo: string, status?: number): Promise<void> {
    const r = await this.page
      .evaluate(() => ({
        titulo: document.title,
        h1: [...document.querySelectorAll("h1")].map((h) => h.textContent?.trim()).join(" / "),
        texto: (document.querySelector("main")?.textContent ?? document.body.innerText).replace(/\s+/g, " ").trim().slice(0, 220),
      }))
      .catch(() => null);
    if (r) process.stdout.write(`QA-PAGINA [${this.viewport}] ${rotulo} url=${new URL(this.page.url()).pathname} status=${status ?? "-"} titulo="${r.titulo}" h1="${r.h1}" texto="${r.texto}"\n`);
  }

  /** Executa um passo de um fluxo; falha vira achado (não derruba o resto da exploração). */
  async passo(acao: string, esperado: string, fn: () => Promise<void>, severidade: Severidade = "media"): Promise<boolean> {
    try {
      await fn();
      return true;
    } catch (e) {
      const limpo = (e instanceof Error ? e.message : String(e)).replace(ANSI, "");
      const msg = limpo.split("\n").map((l) => l.trim()).filter((l) => l && l !== "Call log:").slice(0, 7).join(" | ").slice(0, 700);
      this.achar(acao, esperado, msg, severidade);
      return false;
    }
  }

  // -------------------------------------------------------------- links e botões
  async auditarLinks(rotulo: string): Promise<void> {
    const links = await this.page
      .evaluate(() =>
        [...document.querySelectorAll<HTMLAnchorElement>("a")]
          .filter((a) => a.getClientRects().length > 0)
          .map((a) => ({ href: a.getAttribute("href") ?? "", nome: (a.getAttribute("aria-label") ?? a.textContent ?? "").trim().slice(0, 50), alvo: a.target })),
      )
      .catch(() => []);
    const vistos = new Set<string>();
    for (const l of links) {
      if (vistos.has(l.href)) continue;
      vistos.add(l.href);
      const acao = `${rotulo}: link "${l.nome}" (${l.href})`;
      if (l.href === "" || l.href === "#" || /^javascript:/i.test(l.href)) {
        this.achar(acao, "link com destino", "href vazio, '#' ou javascript:", "media");
        continue;
      }
      if (/^(mailto:|tel:)/.test(l.href)) continue;
      if (l.href.startsWith("#")) {
        const existe = await this.page.evaluate((id) => !!document.getElementById(decodeURIComponent(id)) || !!document.getElementsByName(decodeURIComponent(id)).length, l.href.slice(1));
        if (!existe) this.achar(acao, "âncora existente na página", `não há elemento com id "${l.href.slice(1)}"`, "media");
        continue;
      }
      if (/^https?:\/\//.test(l.href) && !l.href.startsWith(ORIGEM)) continue; // externos: não batemos em terceiros
      const r = await this.page.request.get(new URL(l.href, this.page.url()).toString(), { failOnStatusCode: false, maxRedirects: 5 }).catch(() => null);
      if (!r) this.achar(acao, "link abre", "requisição falhou", "media");
      else if (r.status() >= 400) this.achar(acao, "link abre (HTTP < 400)", `HTTP ${r.status()}`, r.status() >= 500 ? "alta" : "media");
    }
  }

  async auditarBotoes(rotulo: string, maximo = 40, orcamentoMs = 60_000): Promise<void> {
    const fim = Date.now() + orcamentoMs;
    const seletor = 'button:visible, [role="button"]:visible, [role="tab"]:visible, summary:visible';
    const total = Math.min(await this.page.locator(seletor).count(), maximo * 2);
    const origem = this.page.url();
    let clicados = 0;
    for (let i = 0; i < total && clicados < maximo; i++) {
      if (Date.now() > fim) {
        this.achar(`${rotulo}: auditoria de botões`, "auditar todos os botões no tempo previsto", `orçamento de ${orcamentoMs / 1000}s esgotado após ${clicados} cliques`, "baixa");
        break;
      }
      const alvo = this.page.locator(seletor).nth(i);
      const info = await alvo
        .evaluate((el) => ({
          nome: (el.getAttribute("aria-label") ?? el.textContent ?? el.getAttribute("title") ?? "").replace(/\s+/g, " ").trim().slice(0, 60),
          desabilitado: (el as HTMLButtonElement).disabled === true || el.getAttribute("aria-disabled") === "true",
          envia: el.getAttribute("type") === "submit",
          jaSelecionada: el.getAttribute("role") === "tab" && el.getAttribute("aria-selected") === "true",
        }))
        .catch(() => null);
      if (!info || info.desabilitado || info.envia || info.jaSelecionada || NAO_CLICAR.test(info.nome)) continue;
      clicados++;
      const antes = { req: this.requisicoes, dlg: this.dialogos, dl: this.downloads, url: this.page.url() };
      await this.page
        .evaluate(() => {
          const w = window as unknown as { __qaMut?: number; __qaObs?: MutationObserver };
          w.__qaMut = 0;
          w.__qaObs?.disconnect();
          w.__qaObs = new MutationObserver((m) => {
            w.__qaMut = (w.__qaMut ?? 0) + m.length;
          });
          w.__qaObs.observe(document.documentElement, { subtree: true, childList: true, attributes: true, characterData: true });
        })
        .catch(() => undefined);
      const acao = `${rotulo}: botão "${info.nome || "(sem nome)"}"`;
      try {
        await alvo.click({ timeout: 2_000 });
      } catch (e) {
        const msg = (e instanceof Error ? e.message : String(e)).split("\n")[0]!.slice(0, 140);
        this.achar(acao, "botão visível é clicável", msg, "baixa");
        continue;
      }
      await this.page.waitForTimeout(300);
      const mut = await this.page.evaluate(() => (window as unknown as { __qaMut?: number }).__qaMut ?? 0).catch(() => -1);
      const mudouUrl = this.page.url() !== antes.url;
      const fez = mut !== 0 || mudouUrl || this.requisicoes > antes.req || this.dialogos > antes.dlg || this.downloads > antes.dl;
      if (!fez) this.achar(acao, "o clique faz alguma coisa", "nenhuma mudança na tela, na URL nem na rede", "media");
      this.descarregar(acao);
      if (mudouUrl || new URL(this.page.url()).pathname !== new URL(origem).pathname) {
        await this.page.goto(origem, { waitUntil: "domcontentloaded" }).catch(() => undefined);
        await this.page.waitForTimeout(600);
      } else {
        await this.page.keyboard.press("Escape").catch(() => undefined);
      }
    }
  }

  async auditar(rotulo: string, maximoBotoes = 40): Promise<void> {
    await this.auditarLinks(rotulo);
    await this.auditarBotoes(rotulo, maximoBotoes);
    await this.checar(`${rotulo} (após cliques)`);
  }
}

export function ehConhecido(a: Achado): string | null {
  const texto = `${a.pagina} ${a.acao} ${a.obtido}`;
  for (const k of CONHECIDOS) if (k.re.test(texto)) return k.dono;
  return null;
}
