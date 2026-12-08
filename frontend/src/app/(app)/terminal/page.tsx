import type { Metadata } from "next";
import { EntradaTerminal } from "@/components/simples/EntradaTerminal";

export const metadata: Metadata = { title: "Terminal" };

export default function PaginaTerminal() {
  return <EntradaTerminal />;
}
