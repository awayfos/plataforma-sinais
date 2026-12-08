import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ProvedorSessao, useSessao } from "@/components/sessao/ProvedorSessao";
import { usuarioTeste } from "../apoio/dados";
import { caminho, simularFetch, type Chamada } from "../apoio/fetch";

vi.mock("next/navigation", async () => {
  const { roteador } = await import("../apoio/navegacao");
  return { useRouter: () => roteador, usePathname: () => "/terminal" };
});

function Espiao() {
  const s = useSessao();
  return (
    <div>
      <p data-testid="usuario">{s.usuario?.email ?? "carregando"}</p>
      <p data-testid="layout">{JSON.stringify(s.layout)}</p>
      <button onClick={() => void s.salvarLayout({ tempo: "5m" }).catch(() => {})}>tempo</button>
      <button onClick={() => void s.salvarLayout({ ima: true }).catch(() => {})}>ima</button>
      <button onClick={() => void s.salvarLayout({ simbolo: "ETHUSDT" }).catch(() => {})}>simbolo</button>
    </div>
  );
}

async function montar() {
  window.localStorage.clear();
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
  await vi.waitFor(() => expect(screen.getByTestId("usuario")).toHaveTextContent(usuarioTeste.email));
  return chamadas;
}

const patches = (c: Chamada[]) => c.filter((x) => x.metodo === "PATCH");
const bater = (nome: string) => fireEvent.click(screen.getByRole("button", { name: nome }));

describe("salvarLayout: debounce e mesclagem", () => {
  it("junta alterações rápidas em um único PATCH com tudo mesclado", async () => {
    const chamadas = await montar();
    bater("tempo");
    bater("ima");
    bater("simbolo");
    // a tela já reflete tudo, antes de qualquer requisição
    expect(JSON.parse(screen.getByTestId("layout").textContent!)).toEqual({ tempo: "5m", ima: true, simbolo: "ETHUSDT" });
    expect(patches(chamadas)).toHaveLength(0);
    await vi.waitFor(() => expect(patches(chamadas)).toHaveLength(1), { timeout: 2000 });
    expect(patches(chamadas)[0]!.corpo).toEqual({ layout: { tempo: "5m", ima: true, simbolo: "ETHUSDT" } });
  });

  it("alteração feita depois de uma gravação não se perde nem passa na frente", async () => {
    const chamadas = await montar();
    bater("tempo");
    await vi.waitFor(() => expect(patches(chamadas)).toHaveLength(1), { timeout: 2000 });
    bater("ima");
    await vi.waitFor(() => expect(patches(chamadas)).toHaveLength(2), { timeout: 2000 });
    const p = patches(chamadas);
    expect(p[0]!.corpo).toEqual({ layout: { tempo: "5m" } });
    expect(p[1]!.corpo).toEqual({ layout: { tempo: "5m", ima: true } }); // a última mantém a primeira
  });
});
