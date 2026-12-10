import { expect, test } from "@playwright/test";
import { entrarComCookie, simularBackend } from "./mocks";

test("texto: acentos, emoji, limite de 200, cancelar e salvar vazio mantém o texto, XSS inerte", async ({ page, context }) => {
  const erros: string[] = [];
  page.on("pageerror", (e) => erros.push(e.message));
  page.on("dialog", (d) => {
    erros.push(`dialog: ${d.message()}`);
    void d.dismiss();
  });
  await entrarComCookie(context);
  await simularBackend(page);
  await page.goto("/terminal");
  const grafico = page.getByTestId("grafico");
  await expect(grafico).toHaveAttribute("data-faixa-de", /.+/);
  const area = (await page.getByRole("img", { name: /Gráfico de candles/ }).boundingBox())!;

  await page.getByRole("navigation", { name: "Ferramentas de desenho" }).getByRole("button", { name: "Texto", exact: true }).click();
  await page.mouse.click(area.x + area.width * 0.5, area.y + area.height * 0.4);
  const dialogo = page.getByRole("dialog");
  const sobreTexto = async () => {
    const [x1, y1, x2, y2] = (await grafico.getAttribute("data-caixa-sel"))!.split(",").map(Number) as [number, number, number, number];
    return { x: area.x + x1 + 10, y: area.y + (y1 + y2) / 2 - 8 };
  };
  const campo = dialogo.getByLabel("Texto", { exact: true });
  await expect(campo).toBeFocused();

  await campo.fill("Ação 😀 <img src=x onerror=alert(1)>");
  await dialogo.getByRole("button", { name: "Salvar" }).click();
  await page.getByRole("button", { name: "Objetos" }).click();
  await expect(page.getByTestId("painel-objetos")).toContainText("Texto: Ação 😀 <img src=x onerror=alert(1)>");
  await expect(page.getByTestId("painel-objetos").locator("img")).toHaveCount(0);
  await page.getByRole("button", { name: "Fechar objetos" }).click();

  // Texto vazio ao salvar não apaga o conteúdo anterior; o limite é 200 caracteres.
  const p1 = await sobreTexto();
  await page.mouse.dblclick(p1.x, p1.y);
  await expect(dialogo).toBeVisible();
  await campo.fill("");
  await dialogo.getByRole("button", { name: "Salvar" }).click();
  await page.getByRole("button", { name: "Objetos" }).click();
  await expect(page.getByTestId("painel-objetos")).toContainText("Texto: Ação 😀");
  await page.getByRole("button", { name: "Fechar objetos" }).click();

  await page.mouse.dblclick(p1.x, p1.y);
  await campo.fill("😀".repeat(260));
  await expect(dialogo.getByTestId("contador-texto")).toContainText("200/200");
  await dialogo.getByRole("button", { name: "Cancelar" }).click();
  await page.getByRole("button", { name: "Objetos" }).click();
  await expect(page.getByTestId("painel-objetos")).not.toContainText("😀😀😀");
  expect(erros).toEqual([]);
});
