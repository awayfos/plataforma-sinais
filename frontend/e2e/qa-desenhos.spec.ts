// TEMPORÁRIO (QA exploratório dos desenhos): imprime achados no log do CI. Removido antes de concluir o PR.
import { test } from "@playwright/test";
import { entrarComCookie, simularBackend } from "./mocks";

const FERR = ["Linha horizontal", "Zona de preço", "Linha de tendência", "Raio", "Raio horizontal", "Linha estendida", "Linha vertical", "Canal paralelo", "Retângulo", "Retração de Fibonacci", "Texto", "Régua (preço e tempo)", "Posição long", "Posição short"];

test("QA desenhos: cada ferramenta por clique e arraste, Esc, desfazer, recarga", async ({ page, context }) => {
  const log: string[] = [];
  page.on("console", (m) => ["error", "warning"].includes(m.type()) && log.push(`console.${m.type()}: ${m.text()}`));
  page.on("pageerror", (e) => log.push(`pageerror: ${e.message}`));
  await entrarComCookie(context);
  await simularBackend(page);
  await page.goto("/terminal");
  const grafico = page.getByTestId("grafico");
  await grafico.waitFor();
  const area = (await page.getByRole("img", { name: /Gráfico de candles/ }).boundingBox())!;
  const nav = page.getByRole("navigation", { name: "Ferramentas de desenho" });
  const objetos = async () => {
    const b = page.getByRole("button", { name: "Objetos", exact: true });
    if ((await b.getAttribute("aria-pressed")) !== "true") await b.click();
    return (await page.getByTestId("painel-objetos").locator("li").allInnerTexts()).map((t) => t.replace(/\s+/g, " "));
  };
  for (const [i, nome] of FERR.entries()) {
    const b = nav.getByRole("button", { name: nome, exact: true });
    if (!(await b.count())) {
      log.push(`SEM BOTÃO: ${nome}`);
      continue;
    }
    await b.click();
    const y0 = area.y + area.height * (0.3 + (i % 5) * 0.08);
    for (const f of [0.3, 0.5, 0.7]) await page.mouse.click(area.x + area.width * f, y0 + f * 20).catch(() => {});
    await page.keyboard.press("Escape");
    if (await page.getByRole("dialog").count()) await page.getByRole("button", { name: "Salvar" }).click();
    await b.click().catch(() => {});
    await page.keyboard.press("Escape");
    await page.mouse.move(area.x + area.width * 0.2, y0);
    await page.mouse.down();
    await page.mouse.move(area.x + area.width * 0.4, y0 + 30, { steps: 6 });
    await page.mouse.up();
    await page.keyboard.press("Escape");
    if (await page.getByRole("dialog").count()) await page.getByRole("button", { name: "Salvar" }).click();
    log.push(`após ${nome}: ${(await objetos()).length} objetos`);
  }
  log.push(...(await objetos()).map((t) => `  - ${t}`));
  for (let i = 0; i < 40; i++) await page.getByRole("button", { name: "Desfazer" }).click({ timeout: 500 }).catch(() => {});
  log.push(`após desfazer tudo: ${(await objetos()).length}`);
  for (let i = 0; i < 40; i++) await page.getByRole("button", { name: "Refazer" }).click({ timeout: 500 }).catch(() => {});
  log.push(`após refazer tudo: ${(await objetos()).length}`);
  await page.reload();
  await grafico.waitFor();
  log.push(`após recarga: ${(await objetos()).length}`);
  console.log(`QA-DESENHOS-LOG\n${log.join("\n")}\nQA-DESENHOS-FIM`);
});
