import type { Metadata } from "next";
import { TextoLegal } from "@/components/site/TextoLegal";

export const metadata: Metadata = { title: "Aviso de Risco", alternates: { canonical: "/aviso-de-risco" } };

export default function AvisoDeRisco() {
  return (
    <TextoLegal titulo="Aviso de Risco" versao="2026-12-01-rascunho">
      <p>
        <strong>Operar no mercado financeiro envolve alto risco.</strong> Criptoativos são muito voláteis, e derivativos
        de curtíssimo prazo (como contratos com expiração de minutos) podem levar à perda de <strong>todo</strong> o valor
        aplicado em segundos. Só opere com dinheiro que você pode perder.
      </p>
      <h2>O que a Plataforma é — e o que não é</h2>
      <ul>
        <li>É uma ferramenta de análise de mercado e de educação. Não é recomendação de investimento.</li>
        <li>Não é corretora, não executa ordens e não tem parceria nem comissão com corretoras.</li>
        <li>Não promete nem garante lucro, taxa de acerto ou renda.</li>
      </ul>
      <h2>Sobre estatísticas e probabilidades</h2>
      <ul>
        <li>Toda probabilidade mostrada é uma estimativa baseada em desempenho passado, fora da amostra de treino, e vem sempre com o tamanho da amostra (n).</li>
        <li>Resultados passados não garantem resultados futuros. O mercado muda.</li>
        <li>Com payout abaixo de 100%, é preciso acertar bem mais da metade das vezes só para não perder dinheiro.</li>
        <li>Os preços de referência (Binance) podem diferir dos preços da plataforma em que você opera.</li>
      </ul>
      <h2>Regulação</h2>
      <p>
        Alguns produtos financeiros, como opções binárias oferecidas por plataformas estrangeiras, não são autorizados
        pela Comissão de Valores Mobiliários (CVM) para oferta no Brasil. Informe-se antes de operar.
        [REVISAR ESTE PARÁGRAFO COM O ADVOGADO — PORTÃO JURÍDICO DA FASE 11]
      </p>
      <h2>Cuide de você</h2>
      <p>
        Defina limites de perda, faça pausas e não tente recuperar perdas aumentando o risco. Se operar estiver afetando
        suas finanças ou sua saúde, pare e procure ajuda.
      </p>
    </TextoLegal>
  );
}
