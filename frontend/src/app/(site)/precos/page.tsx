import type { Metadata } from "next";
import { TabelaPrecos } from "@/components/site/TabelaPrecos";

export const metadata: Metadata = {
  title: "Preços",
  description: "Planos da Plataforma Sinais: pagamento por Pix, sem renovação automática e sem fidelidade.",
  alternates: { canonical: "/precos" },
};

export default function PaginaPrecos() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-16">
      <h1 className="text-center text-3xl font-semibold tracking-tight">Preços</h1>
      <p className="mx-auto mt-3 mb-10 max-w-xl text-center text-sm text-suave">
        Pague o período que quiser por Pix. O acesso é liberado assim que o pagamento é aprovado.
      </p>
      <TabelaPrecos />
    </div>
  );
}
