import { expect, test, type Locator } from "@playwright/test";
import { entrarComCookie, simularBackend } from "./mocks";

async function faixa(grafico: Locator) {
  const de = Number(await grafico.getAttribute("data-faixa-de"));
  const ate = Number(await grafico.getAttribute("data-faixa-ate"));
  const largura = Number(await grafico.getAttribute("data-largura"));
  return { de, ate, largura, espaco: largura / (ate - de) };
}

test("eixo de preço em pt-BR igual ao cabeçalho e estatísticas de 24 h", async ({ page, context }) => {
  await entrarComCookie(context);
  await simularBackend(page);
  await page.goto("/terminal");
  const grafico = page.getByTestId("grafico");
  // Texto que o eixo de preço desenha para o último preço (formatador da própria série).
  await expect(grafico).toHaveAttribute("data-rotulo-preco", "43.300,50");
  await expect(page.getByTestId("ultimo-fechamento")).toHaveText("43.300,50");
  await expect(page.getByTestId("ticker-maxima")).toHaveText("43.520,25");
  await expect(page.getByTestId("ticker-variacao")).toContainText("+2,85%");
});

test("trocar de tempo gráfico enquadra a série nova (8 px por barra, sem vazio à esquerda)", async ({ page, context }) => {
  await entrarComCookie(context);
  await simularBackend(page);
  await page.goto("/terminal");
  const grafico = page.getByTestId("grafico");
  await expect(grafico).toHaveAttribute("data-faixa-de", /.+/);

  // Afasta bastante em 1m (o zoom antigo vazava para o tempo seguinte e espremia as velas à direita).
  for (let i = 0; i < 4; i++) await page.getByRole("button", { name: "Afastar" }).click();
  const afastado = await faixa(grafico);
  expect(afastado.espaco).toBeLessThan(7.5); // gráfico mais largo na HUD (painel direito de 340 px)

  await page.getByRole("group", { name: "Tempo gráfico" }).getByRole("button", { name: "15m" }).click();
  await expect(grafico).toHaveAttribute("data-tempo", "15m");
  await expect
    .poll(async () => (await faixa(grafico)).espaco, { message: "espaçamento por barra no 15m" })
    .toBeGreaterThan(7);
  const f = await faixa(grafico);
  expect(f.de).toBeGreaterThanOrEqual(-0.5);
  expect(f.espaco).toBeLessThan(9);
});

test("histórico infinito: rolar para o passado carrega páginas antigas pelo `ate`", async ({ page, context }) => {
  await entrarComCookie(context);
  const pedidos: string[] = [];
  await simularBackend(page, { historicoExtra: 2000 });
  page.on("request", (r) => {
    if (r.url().includes("/api/candles") && r.url().includes("ate=")) pedidos.push(r.url());
  });
  await page.goto("/terminal");
  const grafico = page.getByTestId("grafico");
  await expect(grafico).toHaveAttribute("data-faixa-de", /.+/);

  // Arrasta o gráfico para a direita (volta no tempo) até a borda esquerda pedir mais barras.
  const caixa = (await page.getByRole("img", { name: /Gráfico de candles/ }).boundingBox())!;
  for (let i = 0; i < 3; i++) {
    await page.mouse.move(caixa.x + caixa.width * 0.2, caixa.y + caixa.height / 2);
    await page.mouse.down();
    await page.mouse.move(caixa.x + caixa.width * 0.8, caixa.y + caixa.height / 2, { steps: 8 });
    await page.mouse.up();
  }
  await expect.poll(async () => Number(await grafico.getAttribute("data-barras"))).toBeGreaterThan(1000);
  expect(pedidos.length).toBeGreaterThan(0);
  expect(new URL(pedidos[0]!).searchParams.get("limite")).toBe("1000");

  // Longe do tempo real: o botão aparece e volta para a última barra.
  const voltar = page.getByRole("button", { name: "Ir para o tempo real" });
  await expect(voltar).toBeVisible();
  await voltar.click();
  await expect(voltar).toBeHidden();
});
