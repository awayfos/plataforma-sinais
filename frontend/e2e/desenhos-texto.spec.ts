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
  const abrirConfig = async () => {
    // Seleciona pela árvore de objetos e abre as configurações pela mini-barra (independe da posição do texto).
    await page.getByRole("button", { name: "Objetos", exact: true }).click();
    await page.getByTestId("painel-objetos").getByRole("button", { name: /^Texto:/ }).click();
    await page.getByRole("button", { name: "Fechar objetos" }).click();
    await page.getByRole("toolbar", { name: "Edição do desenho" }).getByRole("button", { name: "Configurações", exact: true }).first().click();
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
  await abrirConfig();
  await expect(dialogo).toBeVisible();
  await campo.fill("");
  await dialogo.getByRole("button", { name: "Salvar" }).click();
  await page.getByRole("button", { name: "Objetos" }).click();
  await expect(page.getByTestId("painel-objetos")).toContainText("Texto: Ação 😀");
  await page.getByRole("button", { name: "Fechar objetos" }).click();

  await abrirConfig();
  await campo.fill("😀".repeat(260));
  await expect(dialogo.getByTestId("contador-texto")).toContainText("200/200");
  await dialogo.getByRole("button", { name: "Cancelar" }).click();
  await page.getByRole("button", { name: "Objetos" }).click();
  await expect(page.getByTestId("painel-objetos")).not.toContainText("😀😀😀");
  expect(erros).toEqual([]);
});
