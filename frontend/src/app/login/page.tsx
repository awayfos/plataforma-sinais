import type { Metadata } from "next";
import Link from "next/link";
import { FormLogin } from "@/components/auth/FormLogin";
import "@/components/landing/landing.css";
import { Marca } from "@/components/ui/Marca";

export const metadata: Metadata = { title: "Entrar" };

export default async function PaginaLogin({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const proximo = typeof params.proximo === "string" ? params.proximo : null;

  return (
    <main className="rv rv-login">
      <section className="lado" aria-label="Sobre a RAVORA">
        <div aria-hidden="true" className="lado-grade" />
        <Link href="/" aria-label="RAVORA, início" className="relative inline-flex w-fit items-center gap-2.5">
          <Marca compacta className="[&_img]:size-[34px]" />
          <span className="marca text-2xl tracking-[3px] text-texto" aria-hidden="true">RAVORA</span>
        </Link>
        <div className="relative max-w-lg">
          <h1 className="marca">
            O mercado fala.{" "}
            <br />
            <span>A RAVORA traduz.</span>
          </h1>
          <ul>
            <li>Leitura de mercado de BTC e ETH em tempo real, para opções binárias, spot e futuros, explicada em português claro.</li>
            <li>Sinal só quando provado em meses novos. Fora disso, ESPERAR.</li>
            <li>Histórico público com vitórias e derrotas, sem esconder nada.</li>
          </ul>
        </div>
        <p className="relative text-xs text-apagado">Operar tem alto risco. Nada aqui é promessa de retorno.</p>
      </section>

      <section className="flex items-center justify-center px-5 py-10 sm:px-6 sm:py-12">
        <div className="w-full max-w-sm">
          <div className="mb-8 lg:hidden">
            <Link href="/" aria-label="RAVORA, início">
              <Marca />
            </Link>
          </div>
          <h2 className="text-xl font-semibold tracking-tight">Entrar</h2>
          <p className="mt-1 mb-8 text-sm text-apagado">Acesse com o e-mail da sua assinatura.</p>
          <FormLogin proximo={proximo} />
          <p className="mt-6 flex flex-wrap justify-between gap-2 text-sm text-apagado">
            <Link href="/esqueci-senha" className="hover:text-texto">Esqueci minha senha</Link>
            <Link href="/cadastro" className="text-ouro underline-offset-2 hover:underline">Criar conta</Link>
          </p>
        </div>
      </section>
    </main>
  );
}
