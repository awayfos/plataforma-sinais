"use client";

import { useId, useState } from "react";
import { useSessao } from "@/components/sessao/ProvedorSessao";

const OPCOES = [
  { simples: true, rotulo: "Simples", dica: "Só o essencial: o que fazer agora, em cartões grandes." },
  { simples: false, rotulo: "Completo", dica: "Gráfico, análise e todos os painéis (com Essencial e Avançado)." },
] as const;

/** Simples / Completo. A escolha fica salva nas preferências (layout) do usuário. */
export function AlternadorSimples({ className = "" }: { className?: string }) {
  const { usuario, layout, salvarLayout } = useSessao();
  const [erro, setErro] = useState(false);
  const nome = useId();
  const simples = layout.simples === true;
  return (
    <fieldset className={`relative flex w-fit items-center rounded-md border border-borda bg-fundo p-0.5 ${className}`} disabled={!usuario}>
      <legend className="sr-only">Versão da plataforma</legend>
      {OPCOES.map((o) => (
        <label
          key={o.rotulo}
          title={o.dica}
          className={`cursor-pointer rounded px-3 py-1.5 text-xs font-semibold transition-colors has-[:focus-visible]:ring-1 has-[:focus-visible]:ring-ouro ${
            simples === o.simples ? "bg-acento text-fundo shadow-sm" : "text-apagado hover:text-suave"
          }`}
        >
          <input
            type="radio"
            name={nome}
            value={o.rotulo}
            checked={simples === o.simples}
            onChange={() => {
              setErro(false);
              salvarLayout({ simples: o.simples }).catch(() => setErro(true));
            }}
            className="sr-only"
          />
          {o.rotulo}
        </label>
      ))}
      {erro && (
        <span role="alert" className="absolute top-full right-0 mt-1 text-[11px] whitespace-nowrap text-baixa">
          Não foi possível salvar; mantido neste navegador.
        </span>
      )}
    </fieldset>
  );
}
