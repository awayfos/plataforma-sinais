import type { Metadata } from "next";
import Link from "next/link";
import { TabelaPrecos } from "@/components/site/TabelaPrecos";
import { botao } from "@/components/ui/estilos";

export const metadata: Metadata = {
  title: { absolute: "Plataforma Sinais — análise de mercado de cripto ao vivo, com honestidade" },
  description:
    "Análise ao vivo de Bitcoin e Ethereum, gráfico tick a tick idêntico à Binance, diário de operações, gestão de risco e cursos. Sinais só quando comprovados, com histórico público.",
  alternates: { canonical: "/" },
};

const RECURSOS = [
  {
    titulo: "Análise ao vivo",
    texto:
      "Tendência por tempo gráfico, regiões difíceis de romper, estrutura, volume e força do movimento, recalculados a cada minuto fechado e explicados em português claro.",
  },
  {
    titulo: "Gráfico tick a tick idêntico à Binance",
    texto:
      "Cada negócio atualiza a vela na hora. A igualdade com os candles oficiais da Binance é conferida automaticamente, minuto a minuto, nos nossos testes.",
  },
  {
    titulo: "Diário de operações",
    texto:
      "Registre suas operações e veja seu desempenho real ao longo do tempo, sem planilha e sem enfeite.",
  },
  {
    titulo: "Gestão de risco",
    texto:
      "Limites de perda, tamanho de posição e pausas: ferramentas para proteger o seu capital antes de pensar em lucro.",
  },
  {
    titulo: "Cursos e treino",
    texto:
      "Conteúdo didático sobre leitura de gráfico, estatística e risco, para quem está começando e para quem quer ir além.",
  },
  {
    titulo: "Modo essencial e avançado",
    texto:
      "Comece com o necessário para decidir. Quando quiser, abra todos os indicadores, RSI, MACD e os detalhes da estrutura.",
  },
];

const PERGUNTAS = [
  {
    p: "Vocês dão sinais de compra e venda?",
    r: "Só quando um sinal passa por validação estatística fora da amostra, acima do ponto de equilíbrio. Hoje nenhum modelo foi aprovado, por isso o painel mostra AGUARDAR em todas as expirações. Preferimos não mostrar nada a mostrar um palpite com cara de certeza.",
  },
  {
    p: "Isso é recomendação de investimento?",
    r: "Não. A plataforma é uma ferramenta de análise de mercado e de educação em criptoativos. Não somos corretora, não executamos ordens, não administramos dinheiro e não recebemos comissão de corretoras. A decisão e o risco são sempre seus.",
  },
  {
    p: "De onde vêm os preços?",
    r: "Da Binance, em tempo real (Bitcoin e Ethereum contra USDT). O gráfico é montado negócio a negócio e conferido com os candles oficiais.",
  },
  {
    p: "Como funciona o pagamento?",
    r: "Por Pix, pelo Mercado Pago. Você paga o período escolhido e o acesso é liberado assim que o pagamento é aprovado, geralmente em segundos. Não há renovação automática: quando quiser continuar, gera um novo Pix e os dias que sobraram são somados.",
  },
  {
    p: "Posso usar no celular?",
    r: "Sim. O site funciona no navegador do celular e pode ser instalado na tela inicial como um aplicativo.",
  },
  {
    p: "E os meus dados?",
    r: "Coletamos o mínimo para a conta e o pagamento, seguindo a LGPD. Você pode pedir uma cópia ou a exclusão dos seus dados a qualquer momento. Detalhes na Política de Privacidade.",
  },
];

function Grade() {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 opacity-40"
      style={{
        backgroundImage:
          "linear-gradient(var(--color-borda) 1px, transparent 1px), linear-gradient(90deg, var(--color-borda) 1px, transparent 1px)",
        backgroundSize: "56px 56px",
        maskImage: "radial-gradient(ellipse at 50% 0%, black 25%, transparent 70%)",
      }}
    />
  );
}

export default function Inicio() {
  return (
    <>
      <section className="relative overflow-hidden border-b border-borda">
        <Grade />
        <div className="relative mx-auto max-w-6xl px-4 pt-20 pb-24 text-center sm:pt-28">
          <p className="text-[11px] font-semibold tracking-[0.22em] text-ouro uppercase">Inteligência de mercado em cripto</p>
          <h1 className="mx-auto mt-5 max-w-3xl text-4xl leading-tight font-semibold tracking-tight sm:text-5xl">
            Leia o mercado com clareza.
            <br />
            <span className="text-suave">Sinal só quando houver vantagem comprovada.</span>
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-base leading-relaxed text-suave">
            Análise ao vivo de Bitcoin e Ethereum, gráfico tick a tick idêntico à Binance, diário de operações, gestão de
            risco e cursos — num terminal escuro, rápido e honesto sobre o que sabe e o que não sabe.
          </p>
          <div className="mt-9 flex flex-wrap items-center justify-center gap-3">
            <Link href="/cadastro" className={`${botao.primario} px-6 py-2.5`}>
              Criar minha conta
            </Link>
            <Link href="/transparencia" className={`${botao.secundario} px-5 py-2.5`}>
              Ver a transparência
            </Link>
          </div>
          <p className="mt-6 text-xs text-apagado">Sem promessa de retorno. Sem link de corretora. Sem letra miúda.</p>
        </div>
      </section>

      <section id="recursos" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-20">
        <h2 className="text-2xl font-semibold tracking-tight">O que você recebe</h2>
        <p className="mt-2 max-w-2xl text-sm text-suave">Tudo o que um terminal profissional precisa, explicado para quem está começando.</p>
        <ul className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {RECURSOS.map((r) => (
            <li key={r.titulo} className="rounded-xl border border-borda bg-painel p-6">
              <h3 className="font-semibold text-texto">{r.titulo}</h3>
              <p className="mt-2 text-sm leading-relaxed text-suave">{r.texto}</p>
            </li>
          ))}
        </ul>
      </section>

      <section className="border-y border-borda bg-painel/60">
        <div className="mx-auto grid max-w-6xl gap-10 px-4 py-20 md:grid-cols-2">
          <div>
            <p className="text-[11px] font-semibold tracking-[0.2em] text-ouro uppercase">Honestidade em primeiro lugar</p>
            <h2 className="mt-3 text-2xl font-semibold tracking-tight">Sinais só quando comprovados</h2>
            <p className="mt-4 text-sm leading-relaxed text-suave">
              Um sinal só aparece se a combinação de ativo e expiração provou vantagem em dados que o modelo nunca viu,
              acima do ponto de equilíbrio do payout. Enquanto isso não acontece, o painel mostra{" "}
              <strong className="text-texto">AGUARDAR</strong> e explica por quê.
            </p>
            <p className="mt-3 text-sm leading-relaxed text-suave">
              Hoje <strong className="text-texto">nenhum modelo foi aprovado</strong>. Dizemos isso aqui, na página de
              vendas, porque é a verdade.
            </p>
          </div>
          <div>
            <p className="text-[11px] font-semibold tracking-[0.2em] text-ouro uppercase">Transparência pública</p>
            <h2 className="mt-3 text-2xl font-semibold tracking-tight">Acertos e erros, à vista</h2>
            <p className="mt-4 text-sm leading-relaxed text-suave">
              Quando houver sinais, todos serão liquidados automaticamente pelo preço de referência e entrarão nas
              estatísticas públicas — inclusive as derrotas. Qualquer pessoa pode conferir, sem login.
            </p>
            <Link href="/transparencia" className="mt-5 inline-block text-sm font-medium text-ouro underline-offset-4 hover:underline">
              Abrir a página de transparência →
            </Link>
          </div>
        </div>
      </section>

      <section id="precos" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-20">
        <h2 className="text-center text-2xl font-semibold tracking-tight">Preços</h2>
        <p className="mx-auto mt-2 mb-10 max-w-xl text-center text-sm text-suave">Escolha o período. Pague com Pix e comece na hora.</p>
        <TabelaPrecos />
      </section>

      <section id="perguntas" className="border-t border-borda bg-painel/40">
        <div className="mx-auto max-w-3xl scroll-mt-20 px-4 py-20">
          <h2 className="text-2xl font-semibold tracking-tight">Perguntas frequentes</h2>
          <div className="mt-8 divide-y divide-borda rounded-xl border border-borda bg-painel">
            {PERGUNTAS.map((q) => (
              <details key={q.p} className="group px-5 py-4">
                <summary className="cursor-pointer list-none font-medium text-texto marker:hidden">
                  <span className="mr-2 inline-block text-ouro transition group-open:rotate-90">›</span>
                  {q.p}
                </summary>
                <p className="mt-3 text-sm leading-relaxed text-suave">{q.r}</p>
              </details>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-20 text-center">
        <h2 className="text-2xl font-semibold tracking-tight">Pronto para ver o mercado com outros olhos?</h2>
        <div className="mt-6 flex justify-center gap-3">
          <Link href="/cadastro" className={`${botao.primario} px-6 py-2.5`}>
            Criar minha conta
          </Link>
          <Link href="/precos" className={`${botao.secundario} px-5 py-2.5`}>
            Ver preços
          </Link>
        </div>
      </section>
    </>
  );
}
