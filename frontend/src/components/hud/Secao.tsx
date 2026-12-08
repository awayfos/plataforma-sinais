"use client";

import { useId, type ReactNode } from "react";
import { Icone } from "./Icone";

/** Seção recolhível do painel direito (botão real, aria-expanded). */
export function Secao({
  titulo,
  aberta,
  aoAlternar,
  nota,
  children,
  id,
}: {
  titulo: string;
  aberta: boolean;
  aoAlternar: () => void;
  nota?: string;
  children: ReactNode;
  id?: string;
}) {
  const corpo = useId();
  return (
    <section className="border-b border-borda" data-secao={id}>
      <h2 className="m-0">
        <button
          type="button"
          aria-expanded={aberta}
          aria-controls={corpo}
          onClick={aoAlternar}
          className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-[13px] font-bold text-texto hover:bg-painel-2"
        >
          <span className={`text-apagado transition-transform ${aberta ? "" : "-rotate-90"}`}>
            <Icone nome="seta" tamanho={14} />
          </span>
          <span className="flex-1">{titulo}</span>
          {nota && <span className="text-[10px] font-medium text-apagado">{nota}</span>}
        </button>
      </h2>
      <div id={corpo} hidden={!aberta} className="px-4 pb-3">
        {children}
      </div>
    </section>
  );
}
