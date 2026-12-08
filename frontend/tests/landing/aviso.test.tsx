import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AvisoSemSinais } from "@/components/landing/AvisoSemSinais";

describe("AvisoSemSinais", () => {
  it("declara que nenhum modelo foi aprovado e que não há histórico de sinais", () => {
    render(<AvisoSemSinais />);
    const t = screen.getByTestId("aviso-sem-sinais");
    expect(t).toHaveTextContent("Hoje nenhum modelo foi aprovado");
    expect(t).toHaveTextContent("ainda não existe histórico de sinais");
  });
});
