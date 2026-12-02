import Link from "next/link";
import { Marca } from "@/components/ui/Marca";
import { BotaoConta } from "./BotaoConta";

const LINKS = [
  { href: "/#recursos", rotulo: "Recursos" },
  { href: "/precos", rotulo: "Preços" },
  { href: "/transparencia", rotulo: "Transparência" },
  { href: "/#perguntas", rotulo: "Perguntas" },
];

export function CabecalhoSite() {
  return (
    <header className="sticky top-0 z-40 border-b border-borda/70 bg-fundo/85 backdrop-blur">
      <div className="mx-auto flex h-14 w-full max-w-6xl items-center gap-6 px-4">
        <Link href="/" aria-label="Plataforma Sinais — início" className="shrink-0">
          <Marca />
        </Link>
        <nav aria-label="Site" className="hidden items-center gap-1 md:flex">
          {LINKS.map((l) => (
            <Link key={l.href} href={l.href} className="rounded px-2.5 py-1.5 text-sm text-apagado transition hover:text-texto">
              {l.rotulo}
            </Link>
          ))}
        </nav>
        <div className="ml-auto">
          <BotaoConta />
        </div>
      </div>
    </header>
  );
}
