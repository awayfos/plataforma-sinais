import type { Metadata } from "next";
import { CartaoAuth } from "@/components/conta/CartaoAuth";
import { VerificarEmail } from "@/components/conta/VerificarEmail";

export const metadata: Metadata = { title: "Confirmar e-mail", robots: { index: false } };

export default function PaginaVerificar() {
  return (
    <CartaoAuth titulo="Confirmar e-mail">
      <VerificarEmail />
    </CartaoAuth>
  );
}
