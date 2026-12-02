import type { Metadata } from "next";
import { Diario } from "@/components/diario/Diario";

export const metadata: Metadata = { title: "Diário" };

export default function PaginaDiario() {
  return <Diario />;
}
