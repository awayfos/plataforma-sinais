import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { PainelTelegram } from "@/components/admin/PainelTelegram";
import { ConectarTelegram } from "@/components/perfil/ConectarTelegram";
import { ContatoMensagens } from "@/components/perfil/ContatoMensagens";
import { caminho, simularFetch } from "./apoio/fetch";

const estado = {
  disponivel: true,
  aviso: null,
  vinculado: false,
  vinculado_em: null,
  pausado: false,
  tipos: { alertas: true, sinais: true, resultados: true, relatorio: true, conta: true },
  silencio_inicio: null,
  silencio_fim: null,
};

describe("Telegram", () => {
  it("gera o link profundo ao conectar e avisa que o bot nunca pede senha", async () => {
    const chamadas = simularFetch((c) => {
      if (caminho(c.url) === "/api/telegram/ligacao") return { corpo: { url: "https://t.me/ravora_bot?start=abc", expira_em: 1 } };
      if (caminho(c.url) === "/api/telegram") return { corpo: estado };
      return undefined;
    });
    const user = userEvent.setup();
    render(<ConectarTelegram />);
    expect(await screen.findByText(/nunca pede senha/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Conectar Telegram" }));
    const link = await screen.findByRole("link", { name: "Abrir o bot no Telegram" });
    expect(link).toHaveAttribute("href", "https://t.me/ravora_bot?start=abc");
    expect(chamadas.some((c) => c.metodo === "POST" && caminho(c.url) === "/api/telegram/ligacao")).toBe(true);
  });

  it("mostra indisponível quando o serviço está desligado", async () => {
    simularFetch((c) => (caminho(c.url) === "/api/telegram" ? { corpo: { ...estado, disponivel: false, aviso: "desligado" } } : undefined));
    render(<ConectarTelegram />);
    expect(await screen.findByText(/indisponível/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Conectar Telegram" })).not.toBeInTheDocument();
  });

  it("vinculado: desconecta e muda preferência", async () => {
    const chamadas = simularFetch((c) => {
      if (caminho(c.url) === "/api/telegram") return { corpo: c.metodo === "DELETE" ? undefined : { ...estado, vinculado: true, vinculado_em: 1_700_000_000_000 } };
      if (caminho(c.url) === "/api/telegram/preferencias") return { corpo: estado };
      return undefined;
    });
    const user = userEvent.setup();
    render(<ConectarTelegram />);
    await user.click(await screen.findByRole("checkbox", { name: "Relatório semanal" }));
    await vi.waitFor(() => expect(chamadas.find((c) => c.metodo === "PATCH")?.corpo).toEqual({ tipos: { relatorio: false } }));
    await user.click(screen.getByRole("button", { name: "Desconectar" }));
    await vi.waitFor(() => expect(chamadas.some((c) => c.metodo === "DELETE")).toBe(true));
  });

  it("contato: só envia telefone com consentimento e permite retirar", async () => {
    const chamadas = simularFetch((c) =>
      caminho(c.url) === "/api/eu/contato"
        ? { corpo: c.metodo === "PUT" ? { telefone: null, consentimento: false, consentimento_em: null, revogado_em: 1 } : { telefone: null, consentimento: false, consentimento_em: null, revogado_em: null } }
        : undefined,
    );
    const user = userEvent.setup();
    render(<ContatoMensagens />);
    await user.type(await screen.findByLabelText(/Telefone com DDD/), "11912345678");
    await user.click(screen.getByRole("button", { name: "Salvar contato" }));
    await vi.waitFor(() => expect(chamadas.find((c) => c.metodo === "PUT")?.corpo).toEqual({ telefone: null, consentimento: false }));
    await user.type(screen.getByLabelText(/Telefone com DDD/), "11912345678");
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Salvar contato" }));
    await vi.waitFor(() => expect(chamadas.filter((c) => c.metodo === "PUT")[1]?.corpo).toEqual({ telefone: "11912345678", consentimento: true }));
  });

  it("admin: aviso quando desligado e prévia sem HTML", async () => {
    simularFetch((c) => {
      const p = caminho(c.url);
      if (p === "/api/admin/telegram") return { corpo: { ativo: false, aviso: "O Telegram está desligado: defina SINAIS_TELEGRAM_TOKEN.", modo: null, bot: null, canal_configurado: false, admin_configurado: false } };
      if (p === "/api/admin/telegram/posts") return { corpo: [] };
      if (p === "/api/admin/telegram/previa") return { corpo: { html: "a &amp; b\n\n<i>Conteúdo informativo.</i>", caracteres: 40 } };
      return undefined;
    });
    const user = userEvent.setup();
    render(<PainelTelegram />);
    expect(await screen.findByRole("status")).toHaveTextContent("SINAIS_TELEGRAM_TOKEN");
    await user.type(screen.getByLabelText(/Texto/), "a & b");
    await user.click(screen.getByRole("button", { name: "Pré-visualizar" }));
    const previa = await screen.findByLabelText("Prévia do post");
    expect(previa.textContent).toContain("a & b");
    expect(previa.innerHTML).not.toContain("<i>");
  });
});
