import type { ReactNode } from "react";

export function CartaoAuth({ titulo, subtitulo, children }: { titulo: string; subtitulo?: string; children: ReactNode }) {
  return (
    <div className="mx-auto w-full max-w-md px-4 py-16">
      <div className="rounded-xl border border-borda bg-painel p-6 sm:p-8">
        <h1 className="text-xl font-semibold tracking-tight">{titulo}</h1>
        {subtitulo && <p className="mt-1 mb-6 text-sm text-apagado">{subtitulo}</p>}
        <div className={subtitulo ? "" : "mt-6"}>{children}</div>
      </div>
    </div>
  );
}
