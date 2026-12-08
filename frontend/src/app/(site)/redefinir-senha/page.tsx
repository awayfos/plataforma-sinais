import type { Metadata } from "next";
import { CartaoAuth } from "@/components/conta/CartaoAuth";
import { FormRedefinir } from "@/components/conta/FormSenhaEsquecida";

export const metadata: Metadata = { title: "Nova senha", robots: { index: false } };

export default function PaginaRedefinir() {
  return (
    <CartaoAuth titulo="Criar nova senha">
      <FormRedefinir />
    </CartaoAuth>
  );
}
