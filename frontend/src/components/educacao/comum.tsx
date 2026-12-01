import type { ErroApi } from "@/lib/api/cliente";
import type { Nivel } from "@/lib/api/educacao";
import { ErroEstado } from "@/components/ui/Estado";

export const NOMES_NIVEL: Record<Nivel, string> = {
  iniciante: "Iniciante",
  intermediario: "Intermediário",
  avancado: "Avançado",
};

/** 403 recurso_nao_incluido vira um aviso de plano; o resto, erro com "Tentar de novo". */
export function ErroEducacao({ erro, aoTentarDeNovo }: { erro: ErroApi; aoTentarDeNovo?: () => void }) {
  if (erro.codigo === "recurso_nao_incluido") {
    return (
      <div role="alert" className="rounded-lg border border-ouro/40 bg-ouro/5 p-5 text-sm text-suave">
        <p className="font-semibold text-ouro">Disponível em outro plano</p>
        <p className="mt-1">{erro.mensagem} Fale com o suporte para incluir os cursos e o modo treino na sua assinatura.</p>
      </div>
    );
  }
  return <ErroEstado mensagem={erro.mensagem} aoTentarDeNovo={aoTentarDeNovo} />;
}

export function BarraProgresso({ fracao, rotulo }: { fracao: number; rotulo: string }) {
  const p = Math.max(0, Math.min(1, fracao));
  return (
    <div className="h-1.5 overflow-hidden rounded-full bg-painel-2" role="progressbar" aria-label={rotulo} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(p * 100)}>
      <div className="h-full rounded-full bg-ouro" style={{ width: `${p * 100}%` }} />
    </div>
  );
}
