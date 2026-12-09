"use client";

import { Icone } from "@/components/hud/Icone";
import { DEF } from "@/lib/grafico/indicadores/catalogo";
import { rotuloInstancia, type InstanciaIndicador } from "@/lib/grafico/indicadores/instancias";

export interface LinhaLegenda {
  inst: InstanciaIndicador;
  /** Valor de cada linha na barra do cursor, já formatado. */
  valores: { chave: string; cor: string; texto: string }[];
}
export interface AcoesLegenda {
  alternarOculto: (id: string) => void;
  configurar: (id: string) => void;
  remover: (id: string) => void;
  mover?: (id: string, delta: -1 | 1) => void;
  alternarMaximizar?: (id: string) => void;
  alternarMinimizar?: (id: string) => void;
}

const BTN = "flex size-6 items-center justify-center rounded text-apagado hover:bg-painel-2 hover:text-texto";

/** Linha da legenda de um indicador: nome com entradas, valores e botões (olho, engrenagem, ×; e os do painel). */
export function LinhaIndicador({ linha, acoes, painel = false, maximizado = false, minimizado = false }: { linha: LinhaLegenda; acoes: AcoesLegenda; painel?: boolean; maximizado?: boolean; minimizado?: boolean }) {
  const { inst } = linha;
  const nome = rotuloInstancia(inst);
  return (
    <div data-testid="legenda-indicador" className={`pointer-events-auto flex w-fit max-w-full items-center gap-1.5 rounded bg-painel/70 px-1.5 py-0.5 text-[11px] ${inst.oculto ? "opacity-60" : ""}`}>
      <span className="font-medium text-suave">{nome}</span>
      {!inst.oculto && !minimizado &&
        linha.valores.map((v) => (
          <span key={v.chave} className="num" style={{ color: v.cor }}>
            {v.texto}
          </span>
        ))}
      <span className="flex items-center">
        <button type="button" aria-label={`${inst.oculto ? "Mostrar" : "Ocultar"} ${nome}`} title={inst.oculto ? "Mostrar" : "Ocultar"} onClick={() => acoes.alternarOculto(inst.id)} className={BTN}>
          <Icone nome={inst.oculto ? "olhoOculto" : "olho"} tamanho={14} />
        </button>
        <button type="button" aria-label={`Configurações de ${nome}`} title="Configurações" onClick={() => acoes.configurar(inst.id)} className={BTN}>
          <Icone nome="engrenagem" tamanho={14} />
        </button>
        {painel && acoes.mover && (
          <>
            <button type="button" aria-label={`Mover ${nome} para cima`} title="Mover para cima" onClick={() => acoes.mover!(inst.id, -1)} className={BTN}>
              <Icone nome="cima" tamanho={14} />
            </button>
            <button type="button" aria-label={`Mover ${nome} para baixo`} title="Mover para baixo" onClick={() => acoes.mover!(inst.id, 1)} className={BTN}>
              <Icone nome="baixo" tamanho={14} />
            </button>
            <button type="button" aria-label={`${maximizado ? "Restaurar" : "Maximizar"} ${nome}`} title={maximizado ? "Restaurar" : "Maximizar"} onClick={() => acoes.alternarMaximizar?.(inst.id)} className={BTN}>
              <Icone nome="maximizar" tamanho={14} />
            </button>
            <button type="button" aria-label={`${minimizado ? "Expandir" : "Minimizar"} ${nome}`} title={minimizado ? "Expandir" : "Minimizar"} onClick={() => acoes.alternarMinimizar?.(inst.id)} className={BTN}>
              <Icone nome="minimizar" tamanho={14} />
            </button>
          </>
        )}
        <button type="button" aria-label={`Remover ${nome}`} title="Remover" onClick={() => acoes.remover(inst.id)} className={BTN}>
          <Icone nome="fechar" tamanho={14} />
        </button>
      </span>
    </div>
  );
}

export const ehPainelProprio = (i: InstanciaIndicador) => DEF[i.tipo].painel === "proprio";
