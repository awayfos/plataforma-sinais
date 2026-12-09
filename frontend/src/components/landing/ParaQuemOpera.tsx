/** Para quem opera: os três usos reais da leitura de BTC e ETH. Só BTC e ETH; sem promessa de ganho. */
export const USOS_PARA_QUEM_OPERA = [
  {
    chave: "opcoes-binarias",
    titulo: "Opções binárias",
    texto: "Expirações de 1 a 15 minutos, com a janela de compra indicada na leitura.",
  },
  {
    chave: "spot",
    titulo: "Spot",
    texto: "Entrada e saída com leitura de estrutura: zonas, quebras e topos e fundos.",
  },
  {
    chave: "futuros",
    titulo: "Futuros",
    texto: "Tendência, pressão, livro de ofertas e fluxo de negócios para dar contexto à sua análise.",
  },
] as const;

export function ParaQuemOpera() {
  return (
    <section id="para-quem-opera" className="wrap sec" aria-labelledby="titulo-para-quem" data-testid="para-quem-opera">
      <div style={{ maxWidth: 720 }}>
        <span className="eyebrow">Para quem opera</span>
        <h2 id="titulo-para-quem" className="marca h2">
          Uma leitura, três formas de operar.
        </h2>
        <p data-testid="so-btc-eth">
          A RAVORA cobre somente Bitcoin (BTC) e Ethereum (ETH). Nenhum outro ativo é analisado.
        </p>
      </div>
      <ul className="grade" style={{ listStyle: "none", padding: 0 }}>
        {USOS_PARA_QUEM_OPERA.map((u) => (
          <li key={u.chave} className="card" data-testid={`uso-${u.chave}`}>
            <span className="kick">{u.titulo}</span>
            <p>{u.texto}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
