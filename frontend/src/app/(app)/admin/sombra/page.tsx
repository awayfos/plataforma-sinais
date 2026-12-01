import type { Metadata } from "next";
import { ModoSombra } from "@/components/admin/ModoSombra";

export const metadata: Metadata = { title: "Modo sombra" };

export default function PaginaSombra() {
  return <ModoSombra />;
}
