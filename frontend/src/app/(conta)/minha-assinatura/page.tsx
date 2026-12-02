import type { Metadata } from "next";
import { MinhaAssinatura } from "@/components/conta/MinhaAssinatura";

export const metadata: Metadata = { title: "Minha assinatura" };

export default function PaginaMinhaAssinatura() {
  return (
    <div className="mx-auto w-full max-w-4xl px-4 py-8">
      <h1 className="mb-6 text-xl font-semibold tracking-tight">Minha assinatura</h1>
      <MinhaAssinatura />
    </div>
  );
}
