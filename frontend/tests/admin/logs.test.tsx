import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LogAcessos, LogAuditoria } from "@/components/admin/Logs";
import { caminho, simularFetch } from "../apoio/fetch";

describe("logs do admin: ids ausentes", () => {
  it("log de acesso de login falho (usuário desconhecido, usuario_id nulo) não mostra '#null'", async () => {
    simularFetch((c) =>
      caminho(c.url) === "/api/admin/acessos"
        ? {
            corpo: [
              { id: 2, usuario_id: null, ts: 1_765_000_000_000, evento: "login_falha", ip: "172.18.0.1", user_agent: "Mozilla/5.0" },
              { id: 1, usuario_id: 7, ts: 1_764_000_000_000, evento: "login", ip: "172.18.0.1", user_agent: "Mozilla/5.0" },
            ],
          }
        : undefined,
    );
    render(<LogAcessos />);
    expect(await screen.findByText("login_falha")).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("#null");
    expect(screen.getByText("#7")).toBeInTheDocument();
    expect(screen.getAllByText("—").length).toBeGreaterThan(0);
  });

  it("auditoria sem admin_id não mostra '#null'", async () => {
    simularFetch((c) =>
      caminho(c.url) === "/api/admin/auditoria"
        ? { corpo: [{ id: 1, admin_id: null, ts: 1_765_000_000_000, acao: "usuario.criar", alvo: "usuario:7", antes: null, depois: null }] }
        : undefined,
    );
    render(<LogAuditoria />);
    expect(await screen.findByText("usuario.criar")).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("#null");
  });
});
