"use client";

import { useEffect, useRef } from "react";
import type { Desenho } from "@/lib/api/tipos";
import { descreverDesenho } from "@/lib/grafico/desenhos";
import type { AcoesDesenho } from "./paleta";

/** Menu do botão direito sobre um desenho (as mesmas ações da mini-barra). */
export function MenuContextoDesenho({ d, x, y, acoes, aoFechar }: { d: Desenho; x: number; y: number; acoes: AcoesDesenho; aoFechar: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    ref.current?.querySelector("button")?.focus();
    const fora = (e: PointerEvent) => {
      if (!ref.current?.contains(e.target as Node)) aoFechar();
    };
    const tecla = (e: KeyboardEvent) => {
      if (e.key === "Escape") aoFechar();
    };
    window.addEventListener("pointerdown", fora, true);
    window.addEventListener("keydown", tecla);
    return () => {
      window.removeEventListener("pointerdown", fora, true);
      window.removeEventListener("keydown", tecla);
    };
  }, [aoFechar]);
  const item = (rotulo: string, fn: () => void, perigo = false) => (
    <button
      key={rotulo}
      type="button"
      role="menuitem"
      onClick={() => {
        fn();
        aoFechar();
      }}
      className={`w-full rounded px-3 py-1.5 text-left text-[12px] hover:bg-painel-2 ${perigo ? "text-baixa" : "text-texto"}`}
    >
      {rotulo}
    </button>
  );
  return (
    <div
      ref={ref}
      role="menu"
      aria-label={`Ações de ${descreverDesenho(d)}`}
      data-testid="menu-desenho"
      style={{ left: x, top: y }}
      className="absolute z-40 w-48 rounded-md border border-borda bg-painel p-1 shadow-lg"
    >
      {item("Configurações…", () => acoes.configurar(d.id))}
      {item("Duplicar", () => acoes.clonar(d.id))}
      {item(d.bloqueado ? "Desbloquear" : "Bloquear", () => acoes.alternarBloqueio(d.id))}
      {item(d.oculto ? "Mostrar" : "Ocultar", () => acoes.alternarOculto(d.id))}
      {item("Remover", () => acoes.remover(d.id), true)}
    </div>
  );
}
