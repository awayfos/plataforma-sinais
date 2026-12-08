"use client";

import Link from "next/link";
import { useTemSessao } from "@/lib/navegador";
import { botao } from "@/components/ui/estilos";

/** "Entrar" + "Criar conta" para visitantes; "Abrir o terminal" para quem já tem sessão. */
export function BotaoConta() {
  const logado = useTemSessao();
  if (logado) {
    return (
      <Link href="/terminal" className={botao.primario}>
        Abrir o terminal
      </Link>
    );
  }
  return (
    <div className="flex items-center gap-2">
      <Link href="/login" className="rounded px-2.5 py-1.5 text-sm font-medium text-suave transition hover:text-texto">
        Entrar
      </Link>
      <Link href="/cadastro" className={botao.primario}>
        Criar conta
      </Link>
    </div>
  );
}
