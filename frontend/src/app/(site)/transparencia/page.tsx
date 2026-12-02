import type { Metadata } from "next";
import { Transparencia } from "@/components/site/Transparencia";

export const metadata: Metadata = {
  title: "Transparência",
  description: "Estatísticas públicas de todos os sinais liquidados, incluindo as derrotas.",
  alternates: { canonical: "/transparencia" },
};

export default function PaginaTransparencia() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-16">
      <h1 className="text-3xl font-semibold tracking-tight">Transparência</h1>
      <p className="mt-4 text-sm leading-relaxed text-suave">
        Todo sinal emitido pela plataforma é liquidado automaticamente pelo preço de referência da Binance, sem
        interferência humana, e entra nesta página — acertos, erros e empates. Mostramos só números agregados por ativo e
        expiração (sem sinais individuais recentes), com o tamanho da amostra ao lado de cada taxa.
      </p>
      <div className="mt-10">
        <Transparencia />
      </div>
      <h2 className="mt-14 text-lg font-semibold">Como ler esta tabela</h2>
      <ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-relaxed text-suave">
        <li><strong className="text-texto">n</strong> é a quantidade de sinais liquidados. Com poucos sinais, a taxa oscila muito: desconfie de números com n pequeno.</li>
        <li>A <strong className="text-texto">taxa de acerto</strong> só faz sentido comparada ao ponto de equilíbrio do payout (com payout de 87%, é preciso acertar mais de 53,5% só para empatar).</li>
        <li>Empates (preço de fechamento igual ao de abertura) devolvem o valor e não contam como acerto nem como erro.</li>
      </ul>
    </div>
  );
}
