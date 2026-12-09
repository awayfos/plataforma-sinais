import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { analisarMarkdown, ancora, Markdown } from "@/lib/markdown";

const TEXTO = `## Título com **negrito**

Parágrafo com *itálico* e \`código\`
que continua na linha seguinte.

- item um
- item **dois**

1. primeiro
2. segundo

> **Atenção:** citação.

| Payout | Acerto |
|---|---|
| 86% | 53,76% |

[[figura:fig-teste]]

<script>alert(1)</script>
`;

describe("Markdown das aulas", () => {
  it("analisa os blocos do subconjunto", () => {
    const tipos = analisarMarkdown(TEXTO).map((b) => b.tipo);
    expect(tipos).toEqual(["h2", "p", "ul", "ol", "citacao", "tabela", "figura", "p"]);
  });

  it("renderiza sem HTML cru e chama a figura pelo id", () => {
    const { container } = render(<Markdown texto={TEXTO} figura={(id) => <div data-testid="fig">{id}</div>} />);
    expect(screen.getByRole("heading", { level: 2 })).toHaveTextContent("Título com negrito");
    expect(screen.getByText("negrito").tagName).toBe("STRONG");
    expect(screen.getByText("itálico").tagName).toBe("EM");
    expect(screen.getByText("código").tagName).toBe("CODE");
    expect(screen.getByText(/que continua na linha seguinte/)).toBeInTheDocument();
    expect(screen.getAllByRole("listitem")).toHaveLength(4);
    expect(screen.getByRole("table")).toHaveTextContent("53,76%");
    expect(screen.getByTestId("fig")).toHaveTextContent("fig-teste");
    expect(container.querySelector("script")).toBeNull();
    expect(screen.getByText("<script>alert(1)</script>")).toBeInTheDocument();
  });

  it("gera âncoras sem acentos", () => {
    expect(ancora("Erros comuns")).toBe("erros-comuns");
    expect(ancora("O que é a VWAP?")).toBe("o-que-e-a-vwap");
  });
});
