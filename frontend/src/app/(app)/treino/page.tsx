import type { Metadata } from "next";
import { Treino } from "@/components/treino/Treino";

export const metadata: Metadata = { title: "Modo treino" };

export default function PaginaTreino() {
  return <Treino />;
}
