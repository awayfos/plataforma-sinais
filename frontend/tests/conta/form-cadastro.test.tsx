import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { FormCadastro } from "@/components/conta/FormCadastro";
import { caminho, simularFetch } from "../apoio/fetch";

const CONFIG = { cadastro: true, pagamentos: true, pagamentos_teste: false };

describe("FormCadastro", () => {
  it("exige o aceite e envia o cadastro com consentimento", async () => {
    const chamadas = simularFetch((c) => {
      if (caminho(c.url) === "/api/publico/config") return { corpo: CONFIG };
      if (caminho(c.url) === "/api/cadastro") return { status: 202, corpo: { mensagem: "Confira seu e-mail." } };
      return undefined;
    });
    render(<FormCadastro />);
    const u = userEvent.setup();
    await u.type(screen.getByLabelText("Nome"), "Ana");
    await u.type(screen.getByLabelText("E-mail"), "ana@exemplo.com");
    await u.type(screen.getByLabelText(/Senha/), "senha-forte-123");
    await u.click(screen.getByRole("button", { name: "Criar conta" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("aceite os Termos");
    expect(chamadas.some((c) => caminho(c.url) === "/api/cadastro")).toBe(false);

    await u.click(screen.getByRole("checkbox"));
    await u.click(screen.getByRole("button", { name: "Criar conta" }));
    expect(await screen.findByText("Quase lá! Confira seu e-mail.")).toBeInTheDocument();
    const envio = chamadas.find((c) => caminho(c.url) === "/api/cadastro")!;
    expect(envio.corpo).toEqual({ nome: "Ana", email: "ana@exemplo.com", senha: "senha-forte-123", aceite_termos: true });
  });

  it("cadastro desligado mostra aviso", async () => {
    simularFetch((c) => (caminho(c.url) === "/api/publico/config" ? { corpo: { ...CONFIG, cadastro: false } } : undefined));
    render(<FormCadastro />);
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("temporariamente indisponível"));
  });
});
