import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { BarraFerramentas } from "@/components/terminal/BarraFerramentas";
import { DockInferior } from "@/components/hud/DockInferior";
import { Secao } from "@/components/hud/Secao";
import { VISIBILIDADE_PADRAO } from "@/lib/hud/camadas";

describe("BarraFerramentas (HUD)", () => {
  const base = {
    tempo: "15m" as const,
    aoMudarTempo: () => {},
    ferramenta: "cursor" as const,
    aoMudarFerramenta: () => {},
    desenhos: [],
    aoRemoverDesenho: () => {},
    aoLimparDesenhos: () => {},
    som: false,
    aoMudarSom: () => {},
  };

  it("liga e desliga cada camada da análise pelo menu de camadas", () => {
    const alternar = vi.fn();
    render(<BarraFerramentas {...base} semDesenho camadas={{ ...VISIBILIDADE_PADRAO, regimes: false }} aoAlternarCamada={alternar} />);
    expect(screen.getByRole("checkbox", { name: /Zonas de oferta e demanda/, hidden: true })).toBeChecked();
    const regime = screen.getByRole("checkbox", { name: /Regime de tendência/, hidden: true });
    expect(regime).not.toBeChecked();
    fireEvent.click(regime);
    expect(alternar).toHaveBeenCalledWith("regimes");
  });

  it("no HUD as ferramentas de desenho saem da barra (ficam na vertical)", () => {
    render(<BarraFerramentas {...base} semDesenho />);
    expect(screen.queryByRole("group", { name: "Ferramentas de desenho" })).toBeNull();
    expect(screen.getByRole("group", { name: "Tempo gráfico" })).toBeInTheDocument();
  });

  it("escala log e % são excludentes e avisam a mudança", () => {
    const escala = vi.fn();
    render(<BarraFerramentas {...base} semDesenho log aoMudarEscala={escala} />);
    fireEvent.click(screen.getByRole("button", { name: "%" }));
    expect(escala).toHaveBeenCalledWith({ log: false, porcentagem: true });
  });
});

describe("Secao e DockInferior", () => {
  it("a seção recolhe e expande pelo botão (aria-expanded)", () => {
    const alternar = vi.fn();
    const { rerender } = render(<Secao titulo="Favoritos" aberta aoAlternar={alternar}>conteúdo</Secao>);
    const botao = screen.getByRole("button", { name: /Favoritos/ });
    expect(botao).toHaveAttribute("aria-expanded", "true");
    fireEvent.click(botao);
    expect(alternar).toHaveBeenCalled();
    rerender(<Secao titulo="Favoritos" aberta={false} aoAlternar={alternar}>conteúdo</Secao>);
    expect(screen.getByRole("button", { name: /Favoritos/ })).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByText("conteúdo")).not.toBeVisible();
  });

  it("a doca navega entre abas com as setas", () => {
    const mudar = vi.fn();
    const conteudo = { mente: "a", livro: "b", negocios: "c", funding: "f", liquidacoes: "g", oi: "h", longshort: "i", diario: "d", alertas: "e" };
    render(<DockInferior aba="mente" aoMudarAba={mudar} aberta aoAlternar={() => {}} conteudo={conteudo} />);
    expect(screen.getAllByRole("tab")).toHaveLength(9);
    for (const nome of ["Funding", "Liquidações", "Open interest", "Long/Short"]) expect(screen.getByRole("tab", { name: nome })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Mente da IA" })).toHaveAttribute("aria-selected", "true");
    fireEvent.keyDown(screen.getByRole("tablist"), { key: "ArrowRight" });
    expect(mudar).toHaveBeenCalledWith("livro");
  });
});
