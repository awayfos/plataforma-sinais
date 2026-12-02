import Link from "next/link";
import { Marca } from "@/components/ui/Marca";

export function RodapeSite() {
  return (
    <footer className="border-t border-borda bg-painel/60">
      <div className="mx-auto grid w-full max-w-6xl gap-8 px-4 py-10 text-sm md:grid-cols-[1.4fr_1fr_1fr]">
        <div>
          <Marca />
          <p className="mt-3 max-w-sm text-xs leading-relaxed text-apagado">
            Análise de mercado e educação em criptoativos. Não somos corretora, não executamos ordens e não recebemos
            comissão de nenhuma corretora. Nada aqui é recomendação de investimento.
          </p>
        </div>
        <nav aria-label="Produto" className="space-y-2">
          <p className="text-[11px] font-semibold tracking-[0.14em] text-apagado uppercase">Produto</p>
          <Link href="/precos" className="block text-suave hover:text-texto">Preços</Link>
          <Link href="/transparencia" className="block text-suave hover:text-texto">Transparência</Link>
          <Link href="/login" className="block text-suave hover:text-texto">Entrar</Link>
        </nav>
        <nav aria-label="Legal" className="space-y-2">
          <p className="text-[11px] font-semibold tracking-[0.14em] text-apagado uppercase">Legal</p>
          <Link href="/termos" className="block text-suave hover:text-texto">Termos de Uso</Link>
          <Link href="/privacidade" className="block text-suave hover:text-texto">Política de Privacidade</Link>
          <Link href="/aviso-de-risco" className="block text-suave hover:text-texto">Aviso de Risco</Link>
        </nav>
      </div>
      <p className="border-t border-borda px-4 py-4 text-center text-[11px] text-apagado">
        <span className="font-semibold text-alerta">Aviso de risco:</span> operar no mercado financeiro, em especial
        derivativos e criptoativos, envolve alto risco e pode levar à perda de todo o valor aplicado. Resultados passados
        não garantem resultados futuros.
      </p>
    </footer>
  );
}
