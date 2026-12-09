import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DialogoIndicadores } from "@/components/terminal/indicadores/DialogoIndicadores";

afterEach(() => vi.restoreAllMocks());

describe("DialogoIndicadores: Restaurar padrão 15m", () => {
  it("pede confirmação e restaura o perfil", async () => {
    const restaurar = vi.fn();
    const fechar = vi.fn();
    vi.spyOn(window, "confirm").mockReturnValue(true);
    render(<DialogoIndicadores contagem={{}} diario={false} aoAdicionar={() => {}} aoRestaurarPadrao={restaurar} aoFechar={fechar} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Restaurar padrão 15m" }));
    expect(window.confirm).toHaveBeenCalled();
    expect(restaurar).toHaveBeenCalledTimes(1);
    expect(fechar).toHaveBeenCalled();
  });

  it("não restaura se o usuário cancelar", () => {
    const restaurar = vi.fn();
    vi.spyOn(window, "confirm").mockReturnValue(false);
    render(<DialogoIndicadores contagem={{}} diario={false} aoAdicionar={() => {}} aoRestaurarPadrao={restaurar} aoFechar={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: "Restaurar padrão 15m" }));
    expect(restaurar).not.toHaveBeenCalled();
  });

  it("sem a ação, o botão não aparece", () => {
    render(<DialogoIndicadores contagem={{}} diario={false} aoAdicionar={() => {}} aoFechar={() => {}} />);
    expect(screen.queryByRole("button", { name: "Restaurar padrão 15m" })).toBeNull();
  });
});
