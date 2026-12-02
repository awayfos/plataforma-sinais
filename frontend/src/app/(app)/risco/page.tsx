import type { Metadata } from "next";
import { GestaoRisco } from "@/components/risco/GestaoRisco";

export const metadata: Metadata = { title: "Gestão de risco" };

export default function PaginaRisco() {
  return <GestaoRisco />;
}
