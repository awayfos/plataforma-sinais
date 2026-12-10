import { expect, test } from "@playwright/test";
import { entrarComCookie, simularBackend } from "./mocks";

test("texto: acentos, emoji, limite de 200, vazio vira o padrão, XSS inerte", async ({ page, context }) => {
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
  const dialogo = page.getByRole("dialog");
  const campo = dialogo.getByLabel("Texto", { exact: true });

  const novoTexto = async (f: number) => {
    await page.getByRole("navigation", { name: "Ferramentas de desenho" }).getByRole("button", { name: "Texto", exact: true }).click();
    await page.mouse.click(area.x + area.width * 0.3, area.y + area.height * f);
    await expect(dialogo).toBeVisible();
    await expect(campo).toBeFocused();
  };

  await novoTexto(0.3);
  await campo.fill("Ação 😀 <img src=x onerror=alert(1)>");
  await dialogo.getByRole("button", { name: "Salvar" }).click();

  await novoTexto(0.5);
  await campo.fill("   ");
  await dialogo.getByRole("button", { name: "Salvar" }).click();

  await novoTexto(0.7);
  await campo.fill("😀".repeat(260));
  await expect(dialogo.getByTestId("contador-texto")).toContainText("200/200");
  await dialogo.getByRole("button", { name: "Cancelar" }).click();

  await page.getByRole("button", { name: "Objetos", exact: true }).click();
  const painel = page.getByTestId("painel-objetos");
  await expect(painel).toContainText("Texto: Ação 😀 <img src=x onerror=alert(1)>");
  // Em branco e Cancelar mantêm o texto padrão (nunca uma anotação vazia nem o texto colado de 260 emojis).
  await expect(painel.getByRole("button", { name: "Texto: Texto", exact: true })).toHaveCount(2);
  await expect(painel.locator("img")).toHaveCount(0);
  expect(erros).toEqual([]);
});
