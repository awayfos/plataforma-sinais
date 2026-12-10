import type { Metadata } from "next";
import Link from "next/link";
import { botao } from "@/components/ui/estilos";

export const metadata: Metadata = { title: "Página não encontrada", robots: { index: false, follow: false } };

/** 404 em português (o padrão do Next é em inglês). Serve a qualquer rota inexistente. */
export default function NaoEncontrada() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col items-center justify-center gap-4 px-6 text-center">
      <p className="num text-5xl font-semibold text-ouro" aria-hidden="true">
        404
      </p>
      <h1 className="text-xl font-semibold">Página não encontrada</h1>
      <p className="text-sm text-suave">O endereço que você abriu não existe ou foi movido. Confira o link ou volte para um lugar conhecido.</p>
      <div className="flex flex-wrap justify-center gap-3">
        <Link href="/" className={botao.primario}>
          Voltar ao início
        </Link>
        <Link href="/terminal" className={botao.secundario}>
          Abrir o terminal
        </Link>
      </div>
    </main>
  );
}
