"use client";

import { useSessao } from "@/components/sessao/ProvedorSessao";
import { Terminal } from "@/components/terminal/Terminal";
import { ModoSimples } from "./ModoSimples";

/** Escolhe a tela do /terminal: Modo Simples (preferência salva) ou o terminal completo. */
export function EntradaTerminal() {
  const { layout, carregando } = useSessao();
  if (carregando) return <div role="status" aria-label="Carregando" className="flex-1" />;
  return layout.simples === true ? <ModoSimples /> : <Terminal />;
}
