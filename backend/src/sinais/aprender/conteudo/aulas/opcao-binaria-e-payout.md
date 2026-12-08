---
{
 "id": "opcao-binaria-e-payout",
 "trilha": "iniciante",
 "ordem": 1,
 "titulo": "Como a opção binária funciona e o que o payout exige de você",
 "descricao": "O contrato de tudo ou nada, o payout, o ponto de equilíbrio e o valor esperado: a conta que decide se uma forma de operar ganha ou perde no longo prazo.",
 "versao": 1,
 "atualizado_em": "2026-12-01",
 "minutos": 14,
 "objetivos": [
  "Explicar o que acontece numa operação de COMPRA ou VENDA até o vencimento",
  "Calcular o ponto de equilíbrio de qualquer payout",
  "Calcular o valor esperado de uma forma de operar a partir da taxa de acerto",
  "Entender por que 50% de acerto perde dinheiro com certeza"
 ],
 "termos": [
  "payout"
 ],
 "resumo": [
  "Opção binária é tudo ou nada: no vencimento você recebe o payout ou perde o valor investido; empate devolve o valor na Exnova.",
  "Ponto de equilíbrio = 1 / (1 + payout). Com payout de 86% é preciso acertar mais de 53,76%.",
  "Valor esperado por operação = acerto × payout − erro. Com 50% de acerto e payout de 86%, perde-se 7% do valor a cada operação.",
  "A corretora ganha a diferença entre o que paga e o que recebe: o jogo começa contra você.",
  "Opções binárias são produtos de alto risco; no Brasil a CVM já alertou contra ofertas irregulares."
 ],
 "fontes": [
  {
   "titulo": "Binary options (glossário)",
   "editora": "Investor.gov — U.S. Securities and Exchange Commission",
   "url": "https://www.investor.gov/introduction-investing/investing-basics/glossary/binary-options"
  },
  {
   "titulo": "CFTC/SEC Investor Alert: Binary Options and Fraud",
   "editora": "Commodity Futures Trading Commission",
   "url": "https://www.cftc.gov/LearnAndProtect/AdvisoriesAndArticles/FraudAdv_BinaryOptions.html"
  },
  {
   "titulo": "Como negociar opções binárias: um guia de A a Z",
   "editora": "IQ Option (plataforma Quadcode, a mesma da Exnova)",
   "url": "https://blog.iqoption.com/pt/how-to-trade-binary-options-an-a-z-guide-from-iq-option/"
  },
  {
   "titulo": "Deliberação sobre oferta irregular de opções binárias (processo 2718/22)",
   "editora": "Comissão de Valores Mobiliários (CVM)",
   "url": "https://conteudo.cvm.gov.br/export/sites/cvm/decisoes/anexos/2022/20221108/2718_22.pdf"
  }
 ],
 "quiz": [
  {
   "pergunta": "Com payout de 86%, qual é a taxa de acerto mínima para não perder dinheiro no longo prazo?",
   "alternativas": [
    "50%",
    "53,76%",
    "86%",
    "46,24%"
   ],
   "correta": 1,
   "explicacao": "O ponto de equilíbrio é 1 / (1 + 0,86) = 0,5376. Abaixo de 53,76% de acerto, o valor esperado é negativo."
  },
  {
   "pergunta": "Você acerta 50% das operações com payout de 86%. O que acontece com a banca no longo prazo?",
   "alternativas": [
    "Perde cerca de 7% do valor investido por operação, em média",
    "Fica igual, porque metade ganha e metade perde",
    "Cresce devagar",
    "Depende só da sorte"
   ],
   "correta": 0,
   "explicacao": "Valor esperado = 0,50 × 0,86 − 0,50 × 1 = −0,07. Cada operação custa, em média, 7% do valor apostado."
  },
  {
   "pergunta": "Na Exnova, o que acontece quando o preço no vencimento é exatamente igual ao de entrada?",
   "alternativas": [
    "Conta como derrota",
    "Conta como vitória",
    "A operação é prorrogada",
    "O valor investido é devolvido (empate)"
   ],
   "correta": 3,
   "explicacao": "Na plataforma Quadcode (Exnova e IQ Option), o empate devolve o valor investido. A plataforma conta empates à parte."
  },
  {
   "pergunta": "Qual destas afirmações sobre o payout é verdadeira?",
   "alternativas": [
    "Payout de 86% significa 86% de chance de ganhar",
    "O payout não muda a conta do equilíbrio",
    "Payout maior diminui a taxa de acerto necessária",
    "Payout acima de 100% é comum"
   ],
   "correta": 2,
   "explicacao": "Com payout r, o equilíbrio é 1/(1+r): quanto maior o payout, menor a taxa de acerto necessária. O payout é o retorno pago na vitória, não uma probabilidade."
  },
  {
   "pergunta": "Uma forma de operar acerta 55% com payout de 86%. Qual é o valor esperado por operação de R$ 100?",
   "alternativas": [
    "R$ 55,00",
    "Cerca de R$ 2,30",
    "R$ 0,00",
    "Cerca de −R$ 7,00"
   ],
   "correta": 1,
   "explicacao": "0,55 × 86 − 0,45 × 100 = 47,30 − 45,00 = 2,30. Positivo, mas pequeno: qualquer erro na estimativa do acerto apaga essa vantagem."
  }
 ]
}
---
## O contrato de tudo ou nada

Uma opção binária é uma aposta com prazo e só dois resultados. Você escolhe **COMPRA** (o preço vai terminar acima do preço de entrada) ou **VENDA** (vai terminar abaixo) e uma **expiração** (1, 5, 15 minutos…). No vencimento a corretora compara dois números: o preço de entrada e o preço naquele instante. Não importa quanto o preço andou nem o caminho que fez — só o lado em que terminou.

[[figura:fig-operacao-binaria]]

Se você acertou o lado, recebe o valor investido de volta mais o **payout**, que é uma porcentagem desse valor. Se errou, perde tudo o que investiu naquela operação. Na Exnova, que roda na mesma plataforma da IQ Option (Quadcode), o preço final igual ao de entrada é um **empate** e o valor volta inteiro.

Essa simplicidade é o que atrai e o que engana: parece um jogo de cara ou coroa em que basta acertar um pouco mais da metade. A conta mostra que não é bem assim.

## O payout e o ponto de equilíbrio

O payout é sempre menor que 100%. A Exnova paga entre 86% e 89% em BTC e ETH, segundo o que o cliente desta plataforma informou. Isso significa que uma vitória rende menos do que uma derrota tira.

Imagine 100 operações de R$ 100 com payout de 86%. Para empatar no total, as vitórias (cada uma rende R$ 86) precisam pagar as derrotas (cada uma tira R$ 100). Chamando de *p* a taxa de acerto:

- ganho total = *p* × 100 × 86
- perda total = (1 − *p*) × 100 × 100
- empate quando *p* × 86 = (1 − *p*) × 100, ou seja, *p* = 100 / 186 = **53,76%**

A fórmula geral é **ponto de equilíbrio = 1 / (1 + payout)**:

| Payout | Acerto mínimo |
|---|---|
| 80% | 55,56% |
| 85% | 54,05% |
| 86% | 53,76% |
| 89% | 52,91% |

Esse número é o centro de tudo nesta plataforma. Quando um sinal aparece, ele precisa ter acertado **com folga** acima desse equilíbrio, em dados que o modelo nunca viu. Sem isso, o painel mostra AGUARDAR.

## Valor esperado: a conta do longo prazo

O **valor esperado** é quanto você ganha ou perde, em média, por operação, se repetir a mesma forma de operar muitas vezes. Em unidades do valor investido:

**valor esperado = acerto × payout − erro**

Alguns casos com payout de 86%:

| Acerto | Valor esperado por operação |
|---|---|
| 50% | −7,0% |
| 53% | −1,4% |
| 55% | +2,3% |
| 60% | +11,6% |

Repare em duas coisas. Primeiro, **50% de acerto não é neutro**: custa 7% de cada aposta, para sempre. Uma pessoa que opera no puro acaso perde dinheiro com a mesma certeza de quem joga numa máquina de cassino. Segundo, a vantagem de quem acerta 55% é pequena: R$ 2,30 por operação de R$ 100. Um erro de poucos pontos na estimativa do acerto transforma lucro em prejuízo.

Os primeiros testes desta plataforma mostraram exatamente isso: estratégias simples (seguir o último candle, comprar sempre, vender sempre) acertaram perto de 50% nos dados reais da Binance, o que, com o payout da corretora, dá cerca de −7% por operação.

## De onde vem o dinheiro que você ganha

Numa opção binária de varejo, a contraparte costuma ser a própria corretora. Se os clientes acertassem, em média, acima do equilíbrio, ela perderia dinheiro. O payout abaixo de 100% é a margem dela: em média, o cliente que opera ao acaso devolve parte de cada aposta.

Isso não significa que ninguém possa ter vantagem, mas significa que **a vantagem precisa ser provada com números**, não com prints de operações ganhas.

## O lado regulatório

Opções binárias de curto prazo são consideradas produtos de altíssimo risco. Os reguladores dos EUA (SEC e CFTC) publicaram alertas sobre fraudes em plataformas de opções binárias. No Brasil, a CVM tratou ofertas de opções binárias a residentes como irregulares e emitiu ordens de suspensão contra corretoras. Esta plataforma não tem ligação com nenhuma corretora, não executa ordens e não promete retorno.

## Erros comuns

- **Achar que 50% de acerto empata.** Com payout abaixo de 100%, 50% perde 7% por operação.
- **Confundir payout com probabilidade.** Payout de 86% é o retorno da vitória, não a chance de ganhar.
- **Julgar uma forma de operar por poucos resultados.** Dez vitórias seguidas acontecem por sorte com frequência; só amostras grandes mostram a taxa real.
- **Ignorar o empate.** Na Exnova ele devolve o valor: não é vitória nem derrota e não entra na taxa de acerto.
- **Esquecer que o payout muda.** O equilíbrio depende do payout do momento; se ele cair, a taxa necessária sobe.
