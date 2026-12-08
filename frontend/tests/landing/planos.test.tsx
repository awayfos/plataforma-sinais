import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { CartoesPlanos, PlanosLanding, itensDoPlano } from "@/components/landing/Planos";
import type { PlanoPublico } from "@/lib/api/negocio";
import { caminho, simularFetch } from "../apoio/fetch";

const RECURSOS = { ativos: ["BTCUSDT", "ETHUSDT"], expiracoes: ["1m", "5m"], modo_avancado: false, cursos: false };
const MENSAL: PlanoPublico = { id: 3, nome: "Mensal (teste)", duracao_dias: 30, preco_centavos: 4990, recursos: RECURSOS };
const ANUAL: PlanoPublico = {
  id: 4,
  nome: "Anual (teste)",
  duracao_dias: 360,
  preco_centavos: 39900,
  recursos: { ...RECURSOS, modo_avancado: true, cursos: true },
};
const CONFIG = { pagamentos: true, pagamentos_teste: false };

describe("CartoesPlanos", () => {
  it("mostra preço, nome e link de checkout vindos da API", () => {
    render(<CartoesPlanos planos={[MENSAL, ANUAL]} config={CONFIG} />);
    const cartoes = screen.getAllByRole("listitem").filter((li) => li.classList.contains("plano"));
    expect(cartoes).toHaveLength(2);
    expect(within(cartoes[0]).getByText(/Mensal \(teste\)/)).toBeInTheDocument();
    expect(cartoes[0].textContent).toMatch(/R\$\s*49,90/);
    expect(cartoes[1].textContent).toMatch(/R\$\s*399,00/);
    const links = screen.getAllByRole("link", { name: "Assinar com Pix" });
    expect(links.map((l) => l.getAttribute("href"))).toEqual(["/checkout/3", "/checkout/4"]);
    expect(screen.queryByText("Em breve")).toBeNull();
  });

  it("destaca o plano de melhor custo mensal", () => {
    render(<CartoesPlanos planos={[MENSAL, ANUAL]} config={CONFIG} />);
    expect(screen.getByText(/Anual \(teste\) · melhor custo/)).toBeInTheDocument();
  });

  it("sem planos mostra 'Em breve' e nenhum preço", () => {
    render(<CartoesPlanos planos={[]} config={CONFIG} />);
    expect(screen.getByTestId("planos-vazio")).toHaveTextContent("Em breve");
    expect(screen.queryByText(/R\$/)).toBeNull();
    expect(screen.queryByRole("link", { name: "Assinar com Pix" })).toBeNull();
    expect(screen.getByRole("link", { name: "Criar conta" })).toHaveAttribute("href", "/cadastro");
  });

  it("sem pagamentos online não oferece o botão de compra", () => {
    render(<CartoesPlanos planos={[MENSAL]} config={{ pagamentos: false, pagamentos_teste: false }} />);
    expect(screen.queryByRole("link", { name: "Assinar com Pix" })).toBeNull();
    expect(screen.getByText(/Pagamento online indisponível/)).toBeInTheDocument();
  });

  it("itens do plano refletem os recursos", () => {
    expect(itensDoPlano(MENSAL).join("|")).not.toMatch(/Modo avançado|Cursos/);
    expect(itensDoPlano(ANUAL).join("|")).toMatch(/Modo avançado.*Cursos/);
  });
});

describe("PlanosLanding (busca na API)", () => {
  it("renderiza os planos devolvidos por /api/publico/planos", async () => {
    simularFetch((c) => {
      const p = caminho(c.url);
      if (p === "/api/publico/planos") return { corpo: [MENSAL] };
      if (p === "/api/publico/config") return { corpo: CONFIG };
      return undefined;
    });
    render(<PlanosLanding />);
    expect(await screen.findByText(/Mensal \(teste\)/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Assinar com Pix" })).toHaveAttribute("href", "/checkout/3");
  });

  it("API sem planos: estado vazio honesto, sem preço inventado", async () => {
    simularFetch((c) => {
      const p = caminho(c.url);
      if (p === "/api/publico/planos") return { corpo: [] };
      if (p === "/api/publico/config") return { corpo: CONFIG };
      return undefined;
    });
    render(<PlanosLanding />);
    expect(await screen.findByTestId("planos-vazio")).toHaveTextContent("Em breve");
    expect(screen.queryByText(/R\$/)).toBeNull();
  });

  it("erro da API: avisa e oferece tentar de novo", async () => {
    simularFetch(() => ({ status: 500, corpo: { erro: { codigo: "erro", mensagem: "falhou" } } }));
    render(<PlanosLanding />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Não foi possível carregar os planos");
    expect(screen.getByRole("button", { name: "Tentar de novo" })).toBeInTheDocument();
  });
});
