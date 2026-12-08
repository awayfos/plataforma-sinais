import type { Metadata } from "next";
import { Aula } from "@/components/educacao/Aula";

export const metadata: Metadata = { title: "Aula" };

export default async function PaginaAula({ params }: { params: Promise<{ aula: string }> }) {
  const { aula } = await params;
  return <Aula id={aula} />;
}
