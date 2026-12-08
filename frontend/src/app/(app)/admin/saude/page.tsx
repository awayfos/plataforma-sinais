import type { Metadata } from "next";
import { PainelSaude } from "@/components/admin/PainelSaude";

export const metadata: Metadata = { title: "Saúde da plataforma" };

export default function Pagina() {
  return <PainelSaude />;
}
