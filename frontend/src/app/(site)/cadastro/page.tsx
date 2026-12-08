import type { Metadata } from "next";
import { CartaoAuth } from "@/components/conta/CartaoAuth";
import { FormCadastro } from "@/components/conta/FormCadastro";

export const metadata: Metadata = { title: "Criar conta", alternates: { canonical: "/cadastro" } };

export default function PaginaCadastro() {
  return (
    <CartaoAuth titulo="Criar conta" subtitulo="Leva um minuto. Você confirma o e-mail e já pode assinar.">
      <FormCadastro />
    </CartaoAuth>
  );
}
