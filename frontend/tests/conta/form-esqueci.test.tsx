import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { FormEsqueci } from "@/components/conta/FormSenhaEsquecida";
import { caminho, simularFetch } from "../apoio/fetch";

describe("FormEsqueci", () => {
  it("não envia e-mail vazio nem malformado; envia o válido", async () => {
    const chamadas = simularFetch((c) =>
      caminho(c.url) === "/api/cadastro/senha/esqueci" ? { status: 202, corpo: { mensagem: "Se existir uma conta, enviaremos um link." } } : undefined,
    );
    const u = userEvent.setup();
    render(<FormEsqueci />);

    await u.click(screen.getByRole("button", { name: "Enviar link" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Informe o e-mail da conta.");
    expect(chamadas).toHaveLength(0);

    await u.type(screen.getByLabelText("E-mail da conta"), "isso-nao-e-email");
    await u.click(screen.getByRole("button", { name: "Enviar link" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("não parece válido");
    expect(chamadas).toHaveLength(0);

    await u.clear(screen.getByLabelText("E-mail da conta"));
    await u.type(screen.getByLabelText("E-mail da conta"), "  ana@exemplo.com ");
    await u.click(screen.getByRole("button", { name: "Enviar link" }));
    expect(await screen.findByRole("status")).toHaveTextContent("enviaremos um link");
    expect(chamadas.map((c) => c.corpo)).toEqual([{ email: "ana@exemplo.com" }]);
  });
});
