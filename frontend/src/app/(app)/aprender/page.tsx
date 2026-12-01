import type { Metadata } from "next";
import { Trilhas } from "@/components/educacao/Trilhas";

export const metadata: Metadata = { title: "Aprender" };

export default function PaginaAprender() {
  return <Trilhas />;
}
