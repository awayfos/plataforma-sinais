import type { Metadata } from "next";
import Link from "next/link";
import { GraficoIlustracao } from "@/components/landing/GraficoIlustracao";
import { AvisoSemSinais } from "@/components/landing/AvisoSemSinais";
import { ParaQuemOpera } from "@/components/landing/ParaQuemOpera";
import { PlanosLanding } from "@/components/landing/Planos";
import { RodapeLanding, TopoLanding } from "@/components/landing/Estrutura";

export const metadata: Metadata = {
  title: { absolute: "RAVORA — o mercado fala, a RAVORA traduz" },
  description:
    "Leitura de mercado de BTC e ETH para quem opera opções binárias, spot ou futuros: gráfico tick a tick idêntico à Binance, leitura da IA, diário de operações e gestão de risco. Sinais só quando comprovados; quando houver sinais, o histórico será público.",
  alternates: { canonical: "/" },
};

const PROVAS = [
  ["Tick a tick", "conferido contra as velas oficiais da Binance"],
  ["2 anos de testes", "cada estratégia medida em dados reais"],
  ["Meses novos", "sinal só vale se provar onde a IA nunca viu"],
  ["Histórico público", "quando um sinal for publicado, entra com vitórias e derrotas"],
];

const PERGUNTAS = [
  ["A RAVORA garante lucro?", "Não. Nenhuma ferramenta honesta garante. A RAVORA mostra o mercado com clareza, mede tudo e só libera um sinal quando ele se comprovou em meses que a IA nunca viu."],
  ["Quais ativos a RAVORA cobre?", "Somente Bitcoin (BTC) e Ethereum (ETH). Nenhum outro ativo é analisado."],
  ["De onde vêm os dados?", "Do fluxo público da Binance, negócio a negócio. O gráfico é verificado contra as velas oficiais."],
  ["Por que às vezes aparece só ESPERAR?", "Porque esperar é a decisão certa na maior parte do tempo. Mostrar um sinal sem prova seria vender sorte."],
  ["Funciona no celular?", "Sim. A RAVORA instala na tela inicial e tem o Modo Simples pensado para o celular."],
  ["Como pago?", "Por Pix, direto na plataforma. A assinatura ativa na hora."],
];

function Exemplo({ children }: { children: React.ReactNode }) {
  return (
    <div className="exemplo">
      <small>Exemplo ilustrativo</small>
      {children}
    </div>
  );
}

export default function Inicio() {
  return (
    <>
      <a href="#conteudo" className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded focus:bg-ouro focus:px-3 focus:py-1 focus:text-fundo">
        Pular para o conteúdo
      </a>
      <TopoLanding />
      <main id="conteudo">
        <section className="wrap heroi" aria-labelledby="titulo-heroi">
          <div className="heroi-txt">
            <span className="eyebrow">Leitura de mercado de BTC e ETH</span>
            <h1 id="titulo-heroi" className="marca h1">
              O mercado fala.{" "}
              <br />
              <span>A RAVORA traduz.</span>
            </h1>
            <p className="lead">
              Leitura de mercado de BTC e ETH para quem opera opções binárias, spot ou futuros: a RAVORA lê cada negócio em
              tempo real, explica o que está acontecendo e mostra a verdade sobre cada sinal — inclusive quando a melhor
              decisão é esperar.
            </p>
            <div className="linha">
              <a href="#planos" className="btn btn-ouro btn-g">
                Começar agora
              </a>
              <a href="#recursos" className="btn btn-g">
                Ver como funciona
              </a>
            </div>
            <ul className="selos">
              <li>Dados ao vivo da Binance</li>
              <li>Pagamento por Pix</li>
              <li>Sem promessa de lucro</li>
            </ul>
          </div>
          <div className="cartao-graf">
            <div className="graf-topo">
              <b>BTCUSDT · 15m</b>
              <span className="tag-ilu">Ilustração</span>
            </div>
            <GraficoIlustracao />
            <p className="graf-nota">Desenho de exemplo: não é preço nem dado ao vivo. O gráfico real fica dentro da plataforma.</p>
            <div className="chips">
              <span className="chip">Leitura da IA: zona de decisão</span>
              <span className="chip chip-n">15 min · ESPERAR</span>
            </div>
          </div>
        </section>

        <section className="faixa" aria-label="Provas">
          <div className="wrap">
            {PROVAS.map(([t, d]) => (
              <div key={t}>
                <strong>{t}</strong>
                <span>{d}</span>
              </div>
            ))}
          </div>
        </section>

        <ParaQuemOpera />

        <section id="recursos" className="wrap sec" aria-labelledby="titulo-recursos">
          <div style={{ maxWidth: 720 }}>
            <span className="eyebrow">Recursos</span>
            <h2 id="titulo-recursos" className="marca h2">
              Tudo o que um trader sério precisa. Nada do que engana.
            </h2>
          </div>
          <div className="grade">
            <article className="card">
              <span className="kick">Gráfico profissional</span>
              <h3>Tick a tick, idêntico à Binance</h3>
              <p>Cada negócio aparece na hora. Zonas de oferta e demanda, quebras de estrutura e topos e fundos desenhados para você.</p>
              <div className="tags" aria-label="Exemplos de marcações">
                <span className="tag tag-of">Oferta · 4 toques</span>
                <span className="tag tag-de">Demanda · 3 toques</span>
                <span className="tag">BOS · CHoCH</span>
                <span className="tag">HH · HL · LH · LL</span>
              </div>
            </article>
            <article className="card">
              <span className="kick">Leitura da IA</span>
              <h3>O mercado explicado em uma frase</h3>
              <p>A IA pesa tendência, pressão, estrutura e regiões e diz o que está acontecendo — e o que confirmaria ou invalidaria a leitura.</p>
              <Exemplo>
                <div className="tags">
                  <span className="tag tag-of" style={{ borderRadius: 999 }}>Viés vendedor · moderado</span>
                  <span className="tag" style={{ borderRadius: 999 }}>Zona de decisão</span>
                </div>
                <div className="barra" aria-hidden="true">
                  <div style={{ width: "71%" }} />
                </div>
                <div>O que esperar: rompimento de 60.420 com volume confirma a queda.</div>
              </Exemplo>
            </article>
            <article className="card">
              <span className="kick">IA em pesquisa</span>
              <h3>Ela estuda o mercado em modo sombra</h3>
              <p>A IA aprende em modo sombra: faz operações simuladas e confere cada uma pelo preço do vencimento. Os resultados são publicados na transparência.</p>
              <Exemplo>
                <div className="mono" style={{ color: "#9aa3b5" }}>02:52 · observando resistência (4º toque)</div>
                <div className="mono" style={{ color: "#ff6b66" }}>02:53 · simulação: VENDA 15m · entrada 60.255</div>
                <div className="mono" style={{ color: "#26d07c" }}>03:08 · conferido pelo preço do vencimento</div>
              </Exemplo>
            </article>
            <article className="card">
              <span className="kick">Modo Simples</span>
              <h3>Só o que fazer agora</h3>
              <p>Para quem não quer análise: comprar, vender ou esperar — e, quando houver sinal, com a janela de entrada.</p>
              <div className="tres" aria-label="Os três estados do Modo Simples">
                <div style={{ color: "#c3c8d2" }}>ESPERAR</div>
                <div style={{ color: "#26d07c" }}>COMPRAR</div>
                <div style={{ color: "#ff6b66" }}>VENDER</div>
              </div>
            </article>
            <article className="card">
              <span className="kick">Diário e risco</span>
              <h3>Descubra onde você perde dinheiro</h3>
              <p>Um toque em “Entrei” e a RAVORA registra, confere e mostra seu desempenho real, com limites diários e cálculo de banca.</p>
              <Exemplo>
                <div>Seu acerto real nesta semana, por horário e expiração — e o aviso “sequência de perdas, pare por hoje”.</div>
              </Exemplo>
            </article>
            <article className="card">
              <span className="kick">Educação</span>
              <h3>Aprenda com quem mede tudo</h3>
              <p>Aulas do básico ao avançado, com gráficos reais e quiz, e um modo treino para praticar sem arriscar nada.</p>
              <ul className="lista-pontos">
                <li>Candles e price action</li>
                <li>Estrutura, suporte e resistência</li>
                <li>Gestão de banca — sem martingale</li>
                <li>Modo treino com gráfico real</li>
              </ul>
            </article>
          </div>
        </section>

        <section id="transparencia" className="wrap sec" aria-labelledby="titulo-transp">
          <div className="transp">
            <div className="transp-txt">
              <span className="eyebrow">Transparência</span>
              <h2 id="titulo-transp" className="marca">Enquanto outros vendem sinais, a gente mede.</h2>
              <p>
                Cada estratégia passa por testes rígidos em dados reais e precisa se confirmar em meses novos antes de virar
                sinal. Se não passa, você vê ESPERAR — e o motivo. Quando um sinal for publicado, ele entra no histórico público, com vitórias e derrotas.
              </p>
              <AvisoSemSinais />
              <Link href="/transparencia" className="mais">
                Ver as estatísticas públicas →
              </Link>
            </div>
            <ol className="passos">
              <li>1 · Testado em 2 anos de dados reais</li>
              <li>2 · Confirmado em meses que a IA nunca viu</li>
              <li>3 · Acompanhado ao vivo — e desligado se piorar</li>
            </ol>
          </div>
        </section>

        <section id="planos" className="wrap sec" aria-labelledby="titulo-planos">
          <div style={{ textAlign: "center" }}>
            <span className="eyebrow">Planos</span>
            <h2 id="titulo-planos" className="marca h2">Escolha como quer operar</h2>
          </div>
          <PlanosLanding />
        </section>

        <section id="faq" className="wrap sec" aria-labelledby="titulo-faq">
          <div className="faq">
            <h2 id="titulo-faq" className="marca">Dúvidas</h2>
            {PERGUNTAS.map(([p, r]) => (
              <details key={p}>
                <summary>{p}</summary>
                <p>{r}</p>
              </details>
            ))}
          </div>
        </section>

        <section className="wrap sec" aria-label="Chamada final">
          <div className="final">
            <h2 className="marca">Pare de operar no escuro.</h2>
            <Link href="/cadastro" className="btn-escuro btn" style={{ minHeight: 56 }}>
              Criar minha conta
            </Link>
          </div>
        </section>
      </main>
      <RodapeLanding />
    </>
  );
}
