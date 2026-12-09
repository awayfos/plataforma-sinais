import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ParaQuemOpera } from "@/components/landing/ParaQuemOpera";

describe("ParaQuemOpera", () => {
  it("lista os três usos: opções binárias, spot e futuros", () => {
    render(<ParaQuemOpera />);
    const secao = screen.getByTestId("para-quem-opera");
    expect(secao).toHaveTextContent("Para quem opera");
    expect(screen.getByTestId("uso-opcoes-binarias")).toHaveTextContent("Opções binárias");
    expect(screen.getByTestId("uso-opcoes-binarias")).toHaveTextContent("1 a 15 minutos");
    expect(screen.getByTestId("uso-spot")).toHaveTextContent("Spot");
    expect(screen.getByTestId("uso-futuros")).toHaveTextContent("Futuros");
  });

  it("afirma que só BTC e ETH são cobertos e não cita outros ativos nem promessas", () => {
    render(<ParaQuemOpera />);
    expect(screen.getByTestId("so-btc-eth")).toHaveTextContent("somente Bitcoin (BTC) e Ethereum (ETH)");
    const txt = screen.getByTestId("para-quem-opera").textContent ?? "";
    expect(txt).not.toMatch(/forex|\bações\b|\bOTC\b|todos os ativos|lucro|garant/i);
  });
});
