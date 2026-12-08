---
{
 "id": "gestao-de-risco-e-banca",
 "trilha": "iniciante",
 "ordem": 6,
 "titulo": "Gestão de risco e banca: por que nunca martingale",
 "descricao": "Tamanho de posição em porcentagem fixa da banca, limites diários e a matemática que mostra por que dobrar depois de perder leva à ruína.",
 "versao": 1,
 "atualizado_em": "2026-12-01",
 "minutos": 15,
 "objetivos": [
  "Definir o valor de cada operação como fração fixa da banca",
  "Calcular quanto o martingale exige depois de uma sequência de perdas",
  "Estimar a chance de uma sequência longa de perdas acontecer",
  "Usar limites diários de perda, de ganho e de perdas seguidas"
 ],
 "termos": [],
 "resumo": [
  "Arrisque uma fração pequena e fixa da banca por operação (1% a 2% é a faixa usual).",
  "Martingale não cria vantagem: só troca muitas perdas pequenas por uma perda enorme e rara.",
  "Com payout de 86%, recuperar uma perda exige multiplicar a entrada por 2,16; sete perdas seguidas exigem quase 190 vezes a entrada inicial acumulada.",
  "Em 500 operações a 50%, a chance de ver 7 perdas seguidas em algum momento é de cerca de 86%.",
  "Limites diários (perda, ganho, perdas seguidas) protegem contra o pior momento: o emocional."
 ],
 "fontes": [
  {
   "titulo": "Martingale (betting system)",
   "editora": "Wikipedia",
   "url": "https://en.wikipedia.org/wiki/Martingale_(betting_system)"
  },
  {
   "titulo": "The Gambling Strategy That's Guaranteed to Make Money and Why You Should Never Use It",
   "editora": "Scientific American",
   "url": "https://scientificamerican.com/article/the-gambling-strategy-thats-guaranteed-to-make-money-and-why-you-should-never-use-it"
  },
  {
   "titulo": "Gambler's ruin",
   "editora": "Wikipedia",
   "url": "https://en.wikipedia.org/wiki/Gambler%27s_ruin"
  },
  {
   "titulo": "A New Interpretation of Information Rate (J. L. Kelly Jr., 1956)",
   "editora": "Bell System Technical Journal (cópia em homepage.sns.it)",
   "url": "https://homepage.sns.it/marmi/esameIUE/kelly.pdf"
  },
  {
   "titulo": "Calculating position size",
   "editora": "Britannica Money",
   "url": "https://WWW.Britannica.Com/money/calculating-position-size"
  }
 ],
 "quiz": [
  {
   "pergunta": "Com banca de R$ 2.000 e risco de 1% por operação, qual é o valor de cada entrada?",
   "alternativas": [
    "R$ 20",
    "R$ 2",
    "R$ 200",
    "R$ 100"
   ],
   "correta": 0,
   "explicacao": "1% de 2.000 = 20. Se a banca cair para 1.800, a entrada passa a 18: o valor acompanha a banca."
  },
  {
   "pergunta": "Por que o martingale não cria vantagem?",
   "alternativas": [
    "Porque as corretoras proíbem",
    "Porque só funciona em 1 minuto",
    "Porque o payout aumenta",
    "Porque cada operação continua com o mesmo valor esperado; o sistema só concentra o prejuízo em sequências raras e enormes"
   ],
   "correta": 3,
   "explicacao": "O valor esperado de cada aposta não muda com o tamanho. Somar apostas de valor esperado negativo dá um total negativo, apenas distribuído de outro jeito."
  },
  {
   "pergunta": "Com payout de 86%, quanto você precisa apostar depois de perder R$ 10 para recuperar a perda e lucrar os mesmos R$ 8,60 da primeira tentativa?",
   "alternativas": [
    "R$ 20,00",
    "R$ 10,00",
    "Cerca de R$ 21,63",
    "R$ 18,60"
   ],
   "correta": 2,
   "explicacao": "A nova aposta x precisa pagar 0,86x = 10 + 8,60. x = 18,60 / 0,86 ≈ 21,63, ou 2,16 vezes a anterior."
  },
  {
   "pergunta": "Quão rara é uma sequência de 7 perdas seguidas em 500 operações com 50% de acerto?",
   "alternativas": [
    "Quase impossível (menos de 1%)",
    "Acontece em cerca de 86% das vezes",
    "Cerca de 10%",
    "Exatamente 50%"
   ],
   "correta": 1,
   "explicacao": "A chance de 7 perdas numa operação específica é 0,5⁷ ≈ 0,8%, mas em 500 tentativas há centenas de oportunidades para a sequência começar. A conta dá cerca de 86%."
  },
  {
   "pergunta": "Qual destes limites diários é recomendado?",
   "alternativas": [
    "Parar depois de um número definido de perdas seguidas",
    "Aumentar a entrada depois de cada perda",
    "Operar até recuperar o prejuízo do dia",
    "Dobrar a entrada no último sinal do dia"
   ],
   "correta": 0,
   "explicacao": "Parar após N perdas seguidas (e ao atingir o stop de perda do dia) corta o momento em que a decisão emocional é mais provável."
  }
 ]
}
---
## O objetivo da gestão de risco

Gestão de risco não serve para ganhar mais. Serve para **continuar no jogo** tempo suficiente para que a sua taxa de acerto real apareça — e para que, se ela for ruim, o prejuízo seja pequeno e você descubra isso cedo. Mesmo uma forma de operar com vantagem real passa por sequências longas de perdas. Quem arrisca demais em cada operação quebra antes de a vantagem se manifestar.

## Porcentagem fixa da banca

A forma mais simples e robusta é decidir que cada operação arrisca uma **fração fixa da banca**, normalmente entre 1% e 2%:

- banca de R$ 2.000 com 1% por operação → entradas de R$ 20;
- depois de algumas perdas a banca vai a R$ 1.800 → entradas de R$ 18;
- depois de ganhos a banca vai a R$ 2.300 → entradas de R$ 23.

O valor acompanha a banca. Nas fases ruins, as entradas encolhem e o tombo desacelera; nas boas, crescem devagar. Com 1% por operação, dez perdas seguidas tiram cerca de 10% da banca — doloroso, mas recuperável.

Existe uma fórmula clássica para o tamanho ótimo de aposta quando a vantagem é conhecida, o **critério de Kelly** (1956). Para uma aposta que paga *r* com acerto *p*, a fração ótima é *p* − (1 − *p*)/*r*. Com acerto de 55% e payout de 86%, dá cerca de 2,7%. Com 53,76% (o equilíbrio), dá **zero**: sem vantagem, a aposta ótima é não apostar. E como a taxa de acerto real nunca é conhecida com precisão, usar Kelly cheio é arriscado; frações bem menores são a prática prudente.

## O martingale e a sua conta escondida

O **martingale** é dobrar a entrada depois de cada perda, para que a primeira vitória recupere tudo. Na opção binária, como o payout é menor que 100%, dobrar nem basta: para recuperar a perda e ainda lucrar o mesmo da primeira tentativa, a próxima entrada precisa ser **2,16 vezes** a anterior (com payout de 86%).

Começando com R$ 10:

| Perdas seguidas | Próxima entrada | Total já investido |
|---|---|---|
| 1 | R$ 21,63 | R$ 10,00 |
| 3 | R$ 101,17 | R$ 78,40 |
| 5 | R$ 473,23 | R$ 398,38 |
| 6 | R$ 1.023,50 | R$ 871,61 |
| 7 | R$ 2.213,61 | R$ 1.895,11 |

Tudo isso para ganhar R$ 8,60. Com banca de R$ 2.000, a sétima perda seguida deixa você sem dinheiro para a próxima entrada.

## Sequências longas não são raras

Parece improvável perder sete vezes seguidas. Numa operação específica, com 50% de acerto, a chance é 0,5⁷ ≈ 0,8%. Mas você não faz uma operação: faz centenas. Cada operação é uma nova chance de a sequência começar. Fazendo a conta para 500 operações com 50% de acerto, a probabilidade de aparecer **pelo menos uma** sequência de 7 perdas é de cerca de **86%**. Mesmo com 54% de acerto, ainda é cerca de 69%.

O martingale transforma uma vida de pequenos ganhos num evento quase certo de ruína. Matematicamente, nenhum sistema de variação de apostas muda o valor esperado de apostas independentes: se cada operação tem valor esperado negativo, a soma também tem — o martingale só esconde o prejuízo até o dia em que ele chega inteiro. Isso vale também para variações como o "soros" agressivo e as "mãos de recuperação".

## Limites diários

Defina antes de começar o dia, e respeite:

- **stop de perda**: parar ao perder X% da banca no dia;
- **stop de ganho**: parar ao ganhar Y% (protege contra o excesso de confiança depois de um bom início);
- **perdas seguidas**: parar depois de N perdas em sequência, mesmo que o stop de perda não tenha sido atingido.

O momento mais perigoso para a banca é logo depois de uma sequência ruim, quando a vontade de recuperar é maior. Os limites existem para decidir isso com a cabeça fria, antes.

## Erros comuns

- **Aumentar a entrada para recuperar.** É martingale com outro nome.
- **Arriscar 10% ou 20% por operação.** Algumas perdas seguidas destroem a banca.
- **Mudar os limites no meio do dia.** O limite vale justamente quando você não quer respeitá-lo.
- **Esquecer que o payout entra na conta.** Recuperar uma perda exige mais do que dobrar.
- **Medir o risco pelo resultado do dia.** Um dia bom com risco alto continua sendo risco alto.
