// @vitest-environment node
import { NextRequest } from "next/server";
import { describe, expect, it } from "vitest";
import { proxy } from "@/proxy";

describe("proxy: site público", () => {
  it.each(["/", "/precos", "/transparencia", "/termos", "/privacidade", "/aviso-de-risco", "/cadastro", "/verificar-email", "/redefinir-senha", "/checkout/3", "/minha-assinatura"])(
    "%s não exige sessão",
    (rota) => {
      expect(proxy(new NextRequest(`http://localhost${rota}`)).headers.get("location")).toBeNull();
    },
  );

  it("rotas do app continuam protegidas", () => {
    for (const rota of ["/terminal", "/historico", "/admin/negocio", "/precosx"]) {
      expect(proxy(new NextRequest(`http://localhost${rota}`)).status).toBe(307);
    }
  });
});
