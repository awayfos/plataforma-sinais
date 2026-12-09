import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { BarraFerramentas } from "@/components/terminal/BarraFerramentas";

function montar() {
  return render(
    <BarraFerramentas
      tempo="1m"
      aoMudarTempo={() => {}}
      ferramenta="cursor"
      aoMudarFerramenta={() => {}}
      desenhos={[]}
      aoRemoverDesenho={() => {}}
      aoLimparDesenhos={() => {}}
      som={false}
      aoMudarSom={() => {}}
      aoAbrirIndicadores={() => {}}
    />,
  );
}

describe("BarraFerramentas", () => {
  it("não mostra mais os interruptores legados de indicadores (EMA, Bollinger, VWAP, RSI, MACD)", () => {
    montar();
    for (const nome of [/EMA 9/, /Bollinger/, /VWAP/, /RSI/, /MACD/]) {
      expect(screen.queryByRole("checkbox", { name: nome, hidden: true })).toBeNull();
    }
    expect(screen.queryByText(/Configurar períodos e cores/)).toBeNull();
    expect(screen.queryByText(/RSI e MACD ficam disponíveis no modo avançado/)).toBeNull();
  });

  it("os indicadores entram só pela janela de instâncias", () => {
    montar();
    expect(screen.getByRole("button", { name: "Abrir indicadores" })).toBeInTheDocument();
  });
});
