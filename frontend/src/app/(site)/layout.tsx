import { CabecalhoSite } from "@/components/site/CabecalhoSite";
import { RodapeSite } from "@/components/site/RodapeSite";

export default function LayoutSite({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col">
      <a href="#conteudo" className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded focus:bg-ouro focus:px-3 focus:py-1 focus:text-fundo">
        Pular para o conteúdo
      </a>
      <CabecalhoSite />
      <main id="conteudo" className="flex-1">
        {children}
      </main>
      <RodapeSite />
    </div>
  );
}
