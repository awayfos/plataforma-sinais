"use client";

import { Icone } from "@/components/hud/Icone";
import type { Desenho } from "@/lib/api/tipos";
import { descreverDesenho, estiloEfetivo } from "@/lib/grafico/desenhos";

const BTN = "flex size-7 items-center justify-center rounded text-apagado hover:bg-painel-2 hover:text-texto";

/** Árvore de objetos: lista os desenhos do ativo com mostrar/ocultar, bloquear e remover (e as ações em massa). */
export function PainelObjetos({
  desenhos,
  selecionado,
  aoSelecionar,
  aoMudar,
  aoFechar,
}: {
  desenhos: Desenho[];
  selecionado: string | null;
  aoSelecionar: (id: string | null) => void;
  aoMudar: (lista: Desenho[]) => void;
  aoFechar: () => void;
}) {
  const todosOcultos = desenhos.length > 0 && desenhos.every((d) => d.oculto);
  const todosBloqueados = desenhos.length > 0 && desenhos.every((d) => d.bloqueado);
  const trocar = (id: string, campo: "oculto" | "bloqueado") => aoMudar(desenhos.map((d) => (d.id === id ? { ...d, [campo]: !d[campo] } : d)));
  return (
    <aside aria-label="Árvore de objetos" data-testid="painel-objetos" className="absolute top-2 left-2 z-30 flex max-h-[70%] w-72 flex-col rounded-md border border-borda bg-painel shadow-lg">
      <header className="flex items-center justify-between border-b border-borda px-2 py-1">
        <h2 className="text-[12px] font-semibold">Objetos ({desenhos.length})</h2>
        <div className="flex">
          <button type="button" aria-label={todosOcultos ? "Mostrar todos" : "Ocultar todos"} title={todosOcultos ? "Mostrar todos" : "Ocultar todos"} disabled={desenhos.length === 0} onClick={() => aoMudar(desenhos.map((d) => ({ ...d, oculto: !todosOcultos })))} className={`${BTN} disabled:opacity-40`}>
            <Icone nome={todosOcultos ? "olhoOculto" : "olho"} tamanho={15} />
          </button>
          <button type="button" aria-label={todosBloqueados ? "Desbloquear todos" : "Bloquear todos"} title={todosBloqueados ? "Desbloquear todos" : "Bloquear todos"} disabled={desenhos.length === 0} onClick={() => aoMudar(desenhos.map((d) => ({ ...d, bloqueado: !todosBloqueados })))} className={`${BTN} disabled:opacity-40`}>
            <Icone nome={todosBloqueados ? "cadeado" : "cadeadoAberto"} tamanho={15} />
          </button>
          <button type="button" aria-label="Fechar objetos" onClick={aoFechar} className={BTN}>
            <Icone nome="fechar" tamanho={15} />
          </button>
        </div>
      </header>
      {desenhos.length === 0 ? (
        <p className="p-3 text-[12px] text-apagado">Nenhum desenho neste ativo.</p>
      ) : (
        <ul className="min-h-0 overflow-y-auto p-1">
          {[...desenhos].reverse().map((d) => (
            <li key={d.id} className={`flex items-center gap-1 rounded ${d.id === selecionado ? "bg-painel-2" : ""}`}>
              <span className="ml-1 size-2.5 shrink-0 rounded-full" style={{ background: estiloEfetivo(d).cor }} aria-hidden="true" />
              <button type="button" onClick={() => aoSelecionar(d.id)} className={`min-w-0 flex-1 truncate px-1 py-1.5 text-left text-[12px] ${d.oculto ? "text-apagado line-through" : "text-texto"}`}>
                {descreverDesenho(d)}
              </button>
              <button type="button" aria-label={`${d.oculto ? "Mostrar" : "Ocultar"} ${descreverDesenho(d)}`} onClick={() => trocar(d.id, "oculto")} className={BTN}>
                <Icone nome={d.oculto ? "olhoOculto" : "olho"} tamanho={15} />
              </button>
              <button type="button" aria-label={`${d.bloqueado ? "Desbloquear" : "Bloquear"} ${descreverDesenho(d)}`} onClick={() => trocar(d.id, "bloqueado")} className={BTN}>
                <Icone nome={d.bloqueado ? "cadeado" : "cadeadoAberto"} tamanho={15} />
              </button>
              <button type="button" aria-label={`Remover ${descreverDesenho(d)}`} onClick={() => aoMudar(desenhos.filter((x) => x.id !== d.id))} className={BTN}>
                <Icone nome="lixeira" tamanho={15} />
              </button>
            </li>
          ))}
        </ul>
      )}
    </aside>
  );
}
