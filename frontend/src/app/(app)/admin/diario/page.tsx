import type { Metadata } from "next";
import { AgregadoDiario } from "@/components/admin/AgregadoDiario";

export const metadata: Metadata = { title: "Diários (agregado)" };

export default function PaginaAgregadoDiario() {
  return <AgregadoDiario />;
}
