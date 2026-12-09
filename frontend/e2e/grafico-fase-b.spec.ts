import { expect, test } from "@playwright/test";
import { entrarComCookie, simularBackend } from "./mocks";

test("linha de tendência: dois cliques, mover, trocar a cor na mini-barra e desfazer", async ({ page, context }) => {
  await entrarComCookie(context);
  await simularBackend(page);
  await page.goto("/terminal");
  const grafico = page.getByTestId("grafico");
  await expect(grafico).toHaveAttribute("data-faixa-de", /.+/);
  const area = (await page.getByRole("img", { name: /Gráfico de candles/ }).boundingBox())!;
  const x = (f: number) => area.x + area.width * f;
  const y = (f: number) => area.y + area.height * f;

  // Sem ímã, a linha passa exatamente pelos pontos clicados (o arraste pelo meio acerta).
  await page.getByRole("button", { name: "Ímã" }).click();
  // Dois cliques desenham; o desenho nasce selecionado, com a mini-barra.
  await page.getByRole("button", { name: "Linha de tendência" }).click();
  await page.mouse.click(x(0.4), y(0.45));
  await page.mouse.move(x(0.6), y(0.35));
  await expect(page.getByText(/Ponto em .*clique no próximo/)).toBeVisible();
  await page.mouse.click(x(0.6), y(0.35));
  const mini = page.getByRole("toolbar", { name: "Edição do desenho" });
  await expect(mini).toBeVisible();

  await page.getByRole("button", { name: "Objetos" }).click();
  const item = page.getByTestId("painel-objetos").getByRole("listitem").first();
  const antes = await item.innerText();
  expect(antes).toMatch(/Tendência/);
  await page.screenshot({ path: "capturas/grafico-b-tendencia.jpg", type: "jpeg", quality: 70 });

  // Arrasta pelo corpo da linha (centro da caixa da seleção = ponto médio da reta) para baixo.
  await page.getByRole("button", { name: "Fechar objetos" }).click();
  const [bx1, by1, bx2, by2] = (await grafico.getAttribute("data-caixa-sel"))!.split(",").map(Number) as [number, number, number, number];
  const meio = { x: area.x + (bx1 + bx2) / 2, y: area.y + (by1 + by2) / 2 };
  await page.mouse.move(meio.x, meio.y);
  await page.mouse.down();
  await expect(grafico).toHaveAttribute("data-arraste", "corpo");
  await page.mouse.move(meio.x, meio.y + 60, { steps: 8 });
  await page.mouse.up();
  await page.getByRole("button", { name: "Objetos" }).click();
  await expect(item).not.toHaveText(antes);

  // Cor pela mini-barra.
  const cor = mini.getByRole("button", { name: "Cor", exact: true });
  await cor.click();
  await mini.getByRole("button", { name: "Cor #f0616d" }).click();
  await expect(cor.locator("span")).toHaveCSS("background-color", "rgb(240, 97, 109)");

  // Desfazer volta a cor.
  await page.getByRole("button", { name: "Desfazer", exact: true }).click();
  await expect(cor.locator("span")).toHaveCSS("background-color", "rgb(214, 173, 92)");
});

test("indicadores: perfil 15m já vem aplicado, sem interruptores legados, e o período do RSI muda nas configurações", async ({ page, context }) => {
  await entrarComCookie(context);
  await simularBackend(page);
  await page.goto("/terminal");
  await expect(page.getByTestId("grafico")).toHaveAttribute("data-faixa-de", /.+/);

  // Perfil padrão 15m: EMA 9 e 21, VWAP, RSI 14 (painel próprio) e Bollinger oculto.
  await expect(page.getByTestId("legenda-indicador").filter({ hasText: "EMA 9 close" })).toBeVisible();
  await expect(page.getByTestId("legenda-indicador").filter({ hasText: "EMA 21 close" })).toBeVisible();
  const legenda = page.getByTestId("legenda-indicador").filter({ hasText: "RSI 14 close" });
  await expect(legenda).toBeVisible();
  await expect(page.locator("summary", { hasText: /^Indicadores$/ })).toHaveCount(0);
  await page.screenshot({ path: "capturas/grafico-b-rsi.jpg", type: "jpeg", quality: 70 });

  await page.getByRole("button", { name: "Configurações de RSI 14 close" }).click();
  const config = page.getByRole("dialog");
  await config.getByRole("spinbutton", { name: "Período" }).fill("21");
  await config.getByRole("button", { name: "OK" }).click();
  await expect(page.getByTestId("legenda-indicador").filter({ hasText: "RSI 21 close" })).toBeVisible();

  // Restaurar padrão 15m devolve o RSI 14.
  page.once("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Abrir indicadores" }).click();
  await page.getByRole("button", { name: "Restaurar padrão 15m" }).click();
  await expect(page.getByTestId("legenda-indicador").filter({ hasText: "RSI 14 close" })).toBeVisible();
});

test("mini-barra: um clique seleciona, lixeira apaga e desfazer restaura", async ({ page, context }) => {
  await entrarComCookie(context);
  await simularBackend(page);
  await page.goto("/terminal");
  const grafico = page.getByTestId("grafico");
  await expect(grafico).toHaveAttribute("data-faixa-de", /.+/);
  const area = (await page.getByRole("img", { name: /Gráfico de candles/ }).boundingBox())!;
  const x = (f: number) => area.x + area.width * f;
  const y = (f: number) => area.y + area.height * f;

  await page.getByRole("button", { name: "Ímã" }).click();
  await page.getByRole("button", { name: "Linha de tendência" }).click();
  await page.mouse.click(x(0.4), y(0.45));
  await page.mouse.move(x(0.6), y(0.35));
  await page.mouse.click(x(0.6), y(0.35));
  const mini = page.getByRole("toolbar", { name: "Edição do desenho" });
  await expect(mini).toBeVisible();

  // Esc desmarca; um único clique na linha seleciona de novo e mostra a barra.
  await page.keyboard.press("Escape");
  await expect(mini).toBeHidden();
  await page.mouse.click(x(0.5), y(0.4));
  await expect(mini).toBeVisible();

  // A lixeira é o primeiro botão, visível e dentro do gráfico.
  const lixeira = mini.getByRole("button", { name: "Remover" });
  await expect(lixeira).toBeVisible();
  await expect(mini.getByRole("button").first()).toHaveAccessibleName("Remover");
  const caixa = (await mini.boundingBox())!;
  expect(caixa.x).toBeGreaterThanOrEqual(area.x - 1);
  expect(caixa.x + caixa.width).toBeLessThanOrEqual(area.x + area.width + 1);
  expect(caixa.y).toBeGreaterThanOrEqual(area.y - 1);

  await lixeira.click();
  await expect(mini).toBeHidden();
  await page.getByRole("button", { name: "Objetos" }).click();
  await expect(page.getByTestId("painel-objetos").getByRole("listitem")).toHaveCount(0);
  await page.getByRole("button", { name: "Fechar objetos" }).click();

  await page.getByRole("button", { name: "Desfazer", exact: true }).click();
  await page.getByRole("button", { name: "Objetos" }).click();
  await expect(page.getByTestId("painel-objetos").getByRole("listitem")).toHaveCount(1);
});

test.describe("toque", () => {
  test.use({ hasTouch: true });
  test("um toque na linha seleciona e mostra a mini-barra", async ({ page, context }) => {
    await entrarComCookie(context);
    await simularBackend(page);
    await page.goto("/terminal");
    await expect(page.getByTestId("grafico")).toHaveAttribute("data-faixa-de", /.+/);
    const area = (await page.getByRole("img", { name: /Gráfico de candles/ }).boundingBox())!;
    const x = (f: number) => area.x + area.width * f;
    const y = (f: number) => area.y + area.height * f;
    await page.getByRole("button", { name: "Ímã" }).click();
    await page.getByRole("button", { name: "Linha de tendência" }).click();
    await page.mouse.click(x(0.4), y(0.45));
    await page.mouse.click(x(0.6), y(0.35));
    const mini = page.getByRole("toolbar", { name: "Edição do desenho" });
    await expect(mini).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(mini).toBeHidden();
    await page.touchscreen.tap(x(0.5), y(0.4));
    await expect(mini).toBeVisible();
  });
});
