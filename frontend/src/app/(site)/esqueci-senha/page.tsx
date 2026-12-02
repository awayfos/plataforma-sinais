import type { Metadata } from "next";
import { CartaoAuth } from "@/components/conta/CartaoAuth";
import { FormEsqueci } from "@/components/conta/FormSenhaEsquecida";

export const metadata: Metadata = { title: "Esqueci minha senha", robots: { index: false } };

export default function PaginaEsqueci() {
  return (
    <CartaoAuth titulo="Esqueci minha senha" subtitulo="Enviaremos um link para você criar uma nova senha.">
      <FormEsqueci />
    </CartaoAuth>
  );
}
