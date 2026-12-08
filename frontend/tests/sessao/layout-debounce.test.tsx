import { act, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ProvedorSessao, useSessao } from "@/components/sessao/ProvedorSessao";
import type { LayoutUsuario } from "@/lib/api/tipos";
import { usuarioTeste } from "../apoio/dados";
import { caminho, simularFetch } from "../apoio/fetch";

vi.mock("next/navigation", async () => {
  const { roteador } = await import("../apoio/navegacao");
  return { useRouter: () => roteador, usePathname: () => "/terminal" };
});

let salvar: ((p: Partial<LayoutUsuario>) => Promise<void>) | null = null;
function Espiao() {
  const s = useSessao();
  salvar = s.salvarLayout;
  return <p data-testid="layout">{JSON.stringify(s.layout)}</p>;
}

async function montar() {
  document.cookie = "sinais_csrf=abc; path=/";
  const chamadas = simularFetch((c) => {
    if (caminho(c.url) === "/api/eu" && c.metodo === "GET") return { corpo: usuarioTeste };
    if (caminho(c.url) === "/api/eu/preferencias") return { corpo: usuarioTeste };
    return undefined;
  });
  render(
    <ProvedorSessao>
      <Espiao />
    </ProvedorSessao>,
  );
  await vi.waitFor(() => expect(screen.getByTestId("layout")).toBeInTheDocument());
  await vi.waitFor(() => expect(chamadas.length).toBeGreaterThan(0));
  return chamadas;
}

const patches = (c: { metodo: string }[]) => c.filter((x) => x.metodo === "PATCH");

describe("salvarLayout: debounce e mesclagem", () => {
  it("junta alterações rápidas em um único PATCH com tudo mesclado", async () => {
    const chamadas = await montar();
    let fim: Promise<void>[] = [];
    act(() => {
      fim = [salvar!({ tempo: "5m" }), salvar!({ ima: true }), salvar!({ simbolo: "ETHUSDT" })];
    });
    // a tela já reflete tudo, antes de qualquer requisição
    expect(JSON.parse(screen.getByTestId("layout").textContent!)).toEqual({ tempo: "5m", ima: true, simbolo: "ETHUSDT" });
    expect(patches(chamadas)).toHaveLength(0);
    await act(async () => {
      await Promise.all(fim);
    });
    expect(patches(chamadas)).toHaveLength(1);
    expect(patches(chamadas)[0]!.corpo).toEqual({ layout: { tempo: "5m", ima: true, simbolo: "ETHUSDT" } });
  });

  it("alteração feita durante uma gravação em curso não se perde nem passa na frente", async () => {
    const chamadas = await montar();
    let primeira: Promise<void>[] = [];
    act(() => {
      primeira = [salvar!({ tempo: "5m" })];
    });
    await vi.waitFor(() => expect(patches(chamadas)).toHaveLength(1), { timeout: 2000 });
    let segunda: Promise<void>[] = [];
    act(() => {
      segunda = [salvar!({ ima: true })];
    });
    await act(async () => {
      await Promise.all([...primeira, ...segunda]);
    });
    const p = patches(chamadas);
    expect(p).toHaveLength(2);
    expect(p[0]!.corpo).toEqual({ layout: { tempo: "5m" } });
    expect(p[1]!.corpo).toEqual({ layout: { tempo: "5m", ima: true } }); // a última mantém a primeira
  });
});
