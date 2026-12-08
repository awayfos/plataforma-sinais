import type { ReactNode } from "react";
import { Rascunho } from "./Rascunho";

export function TextoLegal({ titulo, versao, children }: { titulo: string; versao: string; children: ReactNode }) {
  return (
    <article className="mx-auto max-w-3xl px-4 py-16">
      <Rascunho />
      <h1 className="text-3xl font-semibold tracking-tight">{titulo}</h1>
      <p className="mt-2 text-xs text-apagado">Versão {versao}</p>
      <div className="texto-legal mt-8 space-y-4 text-sm leading-relaxed text-suave [&_h2]:mt-10 [&_h2]:text-lg [&_h2]:font-semibold [&_h2]:text-texto [&_li]:ml-5 [&_li]:list-disc [&_strong]:text-texto">
        {children}
      </div>
    </article>
  );
}
