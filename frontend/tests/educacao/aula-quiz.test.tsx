import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { Aula } from "@/components/educacao/Aula";
import { Trilhas } from "@/components/educacao/Trilhas";
import { Dica } from "@/components/ui/Dica";
import { caminho, simularFetch } from "../apoio/fetch";

// SIMULAÇÃO DE TESTE: respostas do backend só para estes testes.
const AULA = {
  id: "aula-teste",
  trilha: "iniciante",
  ordem: 1,
  titulo: "Aula de teste",
  descricao: "Descrição da aula de teste.",
  versao: 3,
  atualizado_em: "2026-12-01",
  minutos: 10,
  objetivos: ["Aprender A", "Aprender B"],
  termos: [],
  resumo: ["Resumo um", "Resumo dois", "Resumo três"],
  fontes: [{ titulo: "Fonte X", editora: "Editora Y", url: "https://exemplo.org/x" }],
  corpo: "## Seção\n\nTexto **forte**.\n\n[[figura:fig-a]]\n\n## Erros comuns\n\n- Um erro.\n",
  figuras: {
    "fig-a": {
      id: "fig-a",
      titulo: "Figura A",
      legenda: "Legenda da figura A.",
      origem: "ilustrativo",
      candles: [
        [100, 102, 99, 101, 10],
        [101, 103, 100, 100.5, 12],
      ],
      anotacoes: [{ tipo: "linha", preco: 101, rotulo: "Nível" }],
    },
  },
  quiz: [
    { pergunta: "Primeira pergunta?", alternativas: ["Sim", "Não", "Talvez"] },
    { pergunta: "Segunda pergunta?", alternativas: ["X", "Y", "Z"] },
  ],
  anterior: null,
  proxima: "aula-2",
  progresso: null,
};

describe("aula e quiz", () => {
  it("mostra texto, figura padronizada, resumo e fontes; o quiz é corrigido pelo servidor", async () => {
    const user = userEvent.setup();
    const chamadas = simularFetch((c) => {
      if (caminho(c.url) === "/api/aprender/aulas/aula-teste") return { corpo: AULA };
      if (caminho(c.url) === "/api/aprender/aulas/aula-teste/quiz")
        return {
          corpo: {
            acertos: 1,
            total: 2,
            nota: 0.5,
            aprovada: false,
            correcao: [
              { escolhida: 0, correta: 0, acertou: true, explicacao: "Porque sim, explicado." },
              { escolhida: 0, correta: 2, acertou: false, explicacao: "A certa era Z, explicado." },
            ],
            progresso: { aula_id: "aula-teste", versao: 3, tentativas: 1, melhor_nota: 0.5, concluida_em: null },
            certificado_novo: null,
          },
        };
    });
    render(<Aula id="aula-teste" />);
    expect(await screen.findByRole("heading", { name: "Aula de teste", level: 1 })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Figura A" })).toHaveTextContent("Ilustrativo");
    expect(screen.getByTestId("cartao-resumo")).toHaveTextContent("Resumo três");
    expect(screen.getByRole("link", { name: "Fonte X" })).toHaveAttribute("href", "https://exemplo.org/x");
    expect(screen.getByRole("link", { name: /Próxima aula/ })).toHaveAttribute("href", "/aprender/aula-2");

    const enviar = screen.getByRole("button", { name: "Enviar respostas" });
    expect(enviar).toBeDisabled();
    const [p1, p2] = screen.getAllByRole("group");
    await user.click(within(p1!).getByLabelText(/Sim/));
    await user.click(within(p2!).getByLabelText(/X/));
    await user.click(enviar);

    expect(await screen.findByTestId("explicacao-1")).toHaveTextContent("Resposta certa: C.");
    expect(screen.getByRole("status")).toHaveTextContent("Abaixo de 70%");
    const post = chamadas.find((c) => c.metodo === "POST");
    expect(post?.corpo).toEqual({ respostas: [0, 0] });
  });

  it("plano sem cursos mostra aviso de plano", async () => {
    simularFetch(() => ({ status: 403, corpo: { erro: { codigo: "recurso_nao_incluido", mensagem: "A área de cursos não está no seu plano." } } }));
    render(<Trilhas />);
    expect(await screen.findByText("Disponível em outro plano")).toBeInTheDocument();
  });

  it("lista as trilhas com progresso e certificado", async () => {
    simularFetch(() => ({
      corpo: {
        nota_minima: 0.7,
        trilhas: [
          {
            id: "iniciante",
            titulo: "Iniciante",
            descricao: "Primeira trilha.",
            concluidas: 1,
            certificado: { trilha: "iniciante", codigo: "AAAA-BBBB-CCCC", emitido_em: 1_795_575_600_000 },
            aulas: [{ id: "a1", titulo: "Aula 1", descricao: "d", minutos: 10, versao: 1, concluida: true, melhor_nota: 0.8 }],
          },
        ],
      },
    }));
    render(<Trilhas />);
    expect(await screen.findByRole("link", { name: /Aula 1/ })).toHaveAttribute("href", "/aprender/a1");
    expect(screen.getByTestId("certificado-iniciante")).toHaveTextContent("AAAA-BBBB-CCCC");
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "100");
  });
});

describe("glossário → aula", () => {
  it("o ícone aprenda leva à aula do termo", async () => {
    const user = userEvent.setup();
    render(<Dica termo="adx" />);
    await user.click(screen.getByRole("button", { name: /aprenda/i }));
    expect(screen.getByRole("link", { name: /Ver aula completa/ })).toHaveAttribute("href", "/aprender/tendencia-e-forca");
  });
});
