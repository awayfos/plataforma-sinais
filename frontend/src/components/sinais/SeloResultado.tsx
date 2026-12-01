import type { ResultadoSinal } from "@/lib/api/tipos";

const ESTILO: Record<ResultadoSinal, { texto: string; classe: string }> = {
  WIN: { texto: "WIN", classe: "border-alta/40 bg-alta/10 text-alta" },
  LOSS: { texto: "LOSS", classe: "border-baixa/40 bg-baixa/10 text-baixa" },
  EMPATE: { texto: "EMPATE", classe: "border-borda-forte bg-painel-2 text-neutro" },
  SEM_DADO: { texto: "SEM DADO", classe: "border-borda bg-painel-2 text-apagado" },
  FORA_DA_JANELA: { texto: "FORA DA JANELA", classe: "border-borda bg-painel-2 text-apagado" },
  FORA_DA_TOLERANCIA: { texto: "FORA DA TOLERÂNCIA", classe: "border-borda bg-painel-2 text-apagado" },
};

export function SeloResultado({ resultado }: { resultado: ResultadoSinal | null }) {
  if (resultado === null)
    return <span className="rounded border border-ouro/40 bg-ouro/10 px-1.5 py-0.5 text-[11px] font-semibold text-ouro">EM ANDAMENTO</span>;
  const e = ESTILO[resultado];
  return <span className={`rounded border px-1.5 py-0.5 text-[11px] font-semibold tracking-wide ${e.classe}`}>{e.texto}</span>;
}
