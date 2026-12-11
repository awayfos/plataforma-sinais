import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import NaoEncontrada from "@/app/not-found";

describe("página 404", () => {
  it("fala português e oferece caminhos de volta", () => {
    render(<NaoEncontrada />);
    expect(screen.getByRole("heading", { level: 1, name: "Página não encontrada" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Voltar ao início" })).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", { name: "Abrir o terminal" })).toHaveAttribute("href", "/terminal");
    expect(document.body.textContent).not.toMatch(/could not be found/i);
  });
});
