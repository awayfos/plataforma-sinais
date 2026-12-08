import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Checkout } from "@/components/conta/Checkout";

export const metadata: Metadata = { title: "Pagamento com Pix" };

export default async function PaginaCheckout({ params }: { params: Promise<{ plano: string }> }) {
  const { plano } = await params;
  const id = Number(plano);
  if (!Number.isInteger(id) || id <= 0) notFound();
  return (
    <div className="mx-auto w-full max-w-4xl px-4 py-8">
      <h1 className="mb-6 text-xl font-semibold tracking-tight">Pagamento com Pix</h1>
      <Checkout planoId={id} />
    </div>
  );
}
