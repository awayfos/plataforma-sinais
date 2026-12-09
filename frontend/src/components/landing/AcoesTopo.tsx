"use client";

import Link from "next/link";
import { useTemSessao } from "@/lib/navegador";

/** Entrar + Criar conta para visitantes; "Abrir o terminal" para quem já tem sessão. */
export function AcoesTopo() {
  const logado = useTemSessao();
  return (
    <div className="topo-acoes">
      {logado ? (
        <Link href="/terminal" className="btn btn-ouro">
          Abrir o terminal
        </Link>
      ) : (
        <>
          <Link href="/login" className="btn">
            Entrar
          </Link>
          <Link href="/cadastro" className="btn btn-ouro">
            Criar conta
          </Link>
        </>
      )}
    </div>
  );
}
