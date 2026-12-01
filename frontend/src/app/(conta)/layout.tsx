import type { Metadata } from "next";
import Link from "next/link";
import { AvisoRisco } from "@/components/ui/AvisoRisco";
import { Marca } from "@/components/ui/Marca";

export const metadata: Metadata = { robots: { index: false, follow: false } };

export default function LayoutConta({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="flex h-12 shrink-0 items-center gap-4 border-b border-borda bg-painel px-4">
        <Link href="/" aria-label="Plataforma Sinais — início">
          <Marca />
        </Link>
        <nav aria-label="Conta" className="ml-auto flex items-center gap-1 text-[13px]">
          <Link href="/terminal" className="rounded px-2.5 py-1 text-apagado hover:text-texto">Terminal</Link>
          <Link href="/minha-assinatura" className="rounded px-2.5 py-1 text-apagado hover:text-texto">Minha assinatura</Link>
        </nav>
      </header>
      <main id="conteudo" className="flex-1">{children}</main>
      <AvisoRisco />
    </div>
  );
}
