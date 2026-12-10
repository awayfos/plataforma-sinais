import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { Checkout, INTERVALO_CONSULTA_MS } from "@/components/conta/Checkout";
import { caminho, simularFetch } from "../apoio/fetch";

const USUARIO = {
  id: 5,
  email: "ana@exemplo.com",
  nome: "Ana",
  papel: "cliente",
  modo: "essencial",
  assinatura: { plano: null, status: "vencida", vence_em: null },
};
const PLANO = {
  id: 3,
  nome: "Mensal",
  duracao_dias: 30,
  preco_centavos: 4990,
  recursos: { ativos: ["BTCUSDT"], expiracoes: ["1m"], modo_avancado: false, cursos: false },
};
const PIX = {
  id: 9,
  plano_id: 3,
  plano: "Mensal",
  valor_centavos: 4990,
  status: "pendente",
  criado_em: Date.now(),
  expira_em: Date.now() + 30 * 60_000,
  aprovado_em: null,
  qr_code: "00020126-copia-e-cola",
  qr_code_base64: "iVBORw0KGgo=",
  ticket_url: null,
};

describe("Checkout", () => {
  it("gera o Pix, mostra QR e copia e cola, e libera quando aprovado", async () => {
    let status = "pendente";
    const chamadas = simularFetch((c) => {
      const p = caminho(c.url);
      if (p === "/api/eu") return { corpo: USUARIO };
      if (p === "/api/cadastro/situacao") return { corpo: { email_verificado: true } };
      if (p === "/api/publico/planos") return { corpo: [PLANO] };
      if (p === "/api/pagamentos/pix") return { status: 201, corpo: PIX };
      if (p === "/api/pagamentos/9") return { corpo: { ...PIX, status, qr_code: null } };
      return undefined;
    });
    render(<Checkout planoId={3} />);
    const botao = await screen.findByRole("button", { name: /Pagar R\$\s?49,90 com Pix/ });
    await userEvent.click(botao);
    expect(await screen.findByAltText("QR code do Pix")).toHaveAttribute("src", "data:image/png;base64,iVBORw0KGgo=");
    expect(screen.getByLabelText("Pix copia e cola")).toHaveValue("00020126-copia-e-cola");
    expect(chamadas.find((c) => caminho(c.url) === "/api/pagamentos/pix")!.corpo).toEqual({ plano_id: 3 });

    // O webhook aprova no servidor; a próxima consulta automática percebe.
    status = "aprovado";
    expect(
      await screen.findByText("Pagamento aprovado!", {}, { timeout: INTERVALO_CONSULTA_MS + 3000 }),
    ).toBeInTheDocument();
  }, 20_000);

  it("sem e-mail verificado pede a confirmação antes de pagar", async () => {
    simularFetch((c) => {
      const p = caminho(c.url);
      if (p === "/api/eu") return { corpo: USUARIO };
      if (p === "/api/cadastro/situacao") return { corpo: { email_verificado: false } };
      if (p === "/api/publico/planos") return { corpo: [PLANO] };
      return undefined;
    });
    render(<Checkout planoId={3} />);
    expect(await screen.findByText("Confirme seu e-mail para assinar")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Pagar/ })).toBeNull();
  });

  it("com pagamentos desligados no servidor não oferece o botão de pagar", async () => {
    simularFetch((c) => {
      const p = caminho(c.url);
      if (p === "/api/eu") return { corpo: USUARIO };
      if (p === "/api/cadastro/situacao") return { corpo: { email_verificado: true } };
      if (p === "/api/publico/planos") return { corpo: [PLANO] };
      if (p === "/api/publico/config") return { corpo: { cadastro: true, pagamentos: false, pagamentos_teste: false } };
      return undefined;
    });
    render(<Checkout planoId={3} />);
    expect(await screen.findByText(/Pagamentos indisponíveis no momento/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Pagar/ })).toBeNull();
  });
});
