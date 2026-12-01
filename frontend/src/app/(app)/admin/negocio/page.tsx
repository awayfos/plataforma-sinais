import type { Metadata } from "next";
import { PainelNegocio } from "@/components/admin/PainelNegocio";

export const metadata: Metadata = { title: "Negócio" };

export default function Pagina() {
  return <PainelNegocio />;
}
