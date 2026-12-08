---
{
 "id": "diario-e-modo-sombra",
 "trilha": "avancado",
 "ordem": 3,
 "titulo": "Como usar o diário e o que é o modo sombra",
 "descricao": "Registrar as próprias operações com esforço mínimo, ler o seu acerto real com intervalo de confiança, entender resultados apertados e saber como a plataforma testa estratégias ao vivo antes de mostrá-las.",
 "versao": 1,
 "atualizado_em": "2026-12-01",
 "minutos": 12,
 "objetivos": [
  "Registrar operações no diário e conferir o resultado automático",
  "Ler as estatísticas do diário: taxa, intervalo de confiança e equilíbrio",
  "Entender o que é um resultado apertado",
  "Explicar o que o modo sombra faz e por que ele existe"
 ],
 "termos": [
  "apertado"
 ],
 "resumo": [
  "O diário mostra o que você fez, não o que você lembra: registre todas as operações, inclusive as ruins.",
  "O botão 'Entrei' grava horário e preço pelo servidor; o resultado sai automaticamente pela Binance no vencimento.",
  "A sua taxa vem com intervalo de confiança de 95% e é comparada ao ponto de equilíbrio do payout.",
  "Resultado apertado: o vencimento ficou tão perto da entrada que a corretora pode ter visto outro resultado.",
  "Modo sombra: estratégias rodam ao vivo e são liquidadas sem aparecer para o cliente; só viram sinal se provarem vantagem."
 ],
 "fontes": [
  {
   "titulo": "Why keep a trade journal",
   "editora": "BabyPips",
   "url": "https://www.babypips.com/school/undergraduate/junior-year/keeping-a-trading-journal/why-keep-a-trade-journal.html"
  },
  {
   "titulo": "Trading Journal: Writing Things Down Can Offer Profitable Insight",
   "editora": "TD Ameritrade (Ticker Tape)",
   "url": "https://tickertape.tdameritrade.com/trading/trading-journal-insights-mindset-15736"
  },
  {
   "titulo": "Engineering Statistics Handbook — Confidence intervals for proportions",
   "editora": "NIST/SEMATECH",
   "url": "https://itl.nist.gov/div898/handbook/prc/section2/prc241.htm"
  },
  {
   "titulo": "The Probability of Backtest Overfitting (Bailey, Borwein, López de Prado e Zhu)",
   "editora": "SSRN",
   "url": "https://papers.ssrn.com/abstract=2326253"
  }
 ],
 "quiz": [
  {
   "pergunta": "Por que registrar também as operações que deram errado por 'motivo bobo'?",
   "alternativas": [
    "Para a corretora",
    "Não é necessário",
    "Para aumentar o payout",
    "Porque a taxa real inclui todas as decisões; deixar as ruins de fora infla o resultado"
   ],
   "correta": 3,
   "explicacao": "Um diário seletivo mede uma versão idealizada de você. A memória já faz essa seleção; o diário existe para corrigi-la."
  },
  {
   "pergunta": "O diário mostra 62% de acerto em 24 operações, com intervalo de 43% a 79%. O equilíbrio é 53,76%. A conclusão correta é:",
   "alternativas": [
    "Você tem vantagem comprovada",
    "Você está perdendo",
    "Ainda não dá para saber: o intervalo inclui valores abaixo do equilíbrio",
    "O payout está errado"
   ],
   "correta": 2,
   "explicacao": "Só faz sentido falar em vantagem com 95% de confiança quando o limite inferior do intervalo passa do equilíbrio."
  },
  {
   "pergunta": "O que é um resultado 'apertado'?",
   "alternativas": [
    "Uma operação com valor alto",
    "Um vencimento muito perto do preço de entrada, em que pequenas diferenças entre a Binance e a corretora podem inverter o resultado",
    "Uma operação feita no último segundo da janela",
    "Um empate"
   ],
   "correta": 1,
   "explicacao": "A liquidação automática usa a Binance como referência. Quando a margem é minúscula, a corretora pode ter registrado o lado oposto; por isso esses casos são marcados."
  },
  {
   "pergunta": "O que acontece com uma estratégia no modo sombra?",
   "alternativas": [
    "Ela gera candidatos ao vivo que são gravados e liquidados pela regra da Exnova, sem aparecer para o cliente",
    "Ela aparece para todos os clientes",
    "Ela opera na corretora automaticamente",
    "Ela é apagada"
   ],
   "correta": 0,
   "explicacao": "O modo sombra é um teste ao vivo: mede a estratégia em dados reais futuros, sem expor ninguém a ela."
  },
  {
   "pergunta": "Quando um sinal público é desligado automaticamente?",
   "alternativas": [
    "Depois de qualquer derrota",
    "Às sextas-feiras",
    "Nunca",
    "Quando, nos últimos 100 sinais decididos, até o limite superior do intervalo de Wilson fica abaixo do equilíbrio do payout"
   ],
   "correta": 3,
   "explicacao": "Se nem o cenário otimista do intervalo alcança o equilíbrio, a combinação volta para o modo sombra e o admin é alertado."
  }
 ]
}
---
## Por que um diário

Memória é péssima contadora. Lembramos com nitidez da operação brilhante e esquecemos as três em que entramos atrasados. Um **diário de operações** corrige isso: ele registra tudo e transforma impressões em números. Profissionais de várias áreas usam registros parecidos — a ideia é a mesma de um piloto que preenche o diário de bordo depois de cada voo.

## Registrar com esforço mínimo

A plataforma foi desenhada para que registrar custe quase nada:

- **"Entrei" com um toque**: no cartão de um sinal ou no painel de registro do terminal. O servidor grava o horário pelo relógio dele e o preço do último negócio da Binance, calcula o vencimento pela regra da corretora e usa o payout e o valor das suas preferências. Por 5 minutos dá para corrigir.
- **Resultado automático**: no vencimento, a plataforma compara o preço de 1 segundo da Binance na entrada e no vencimento e grava WIN, LOSS ou empate. A tela avisa que o resultado é pela Binance e que a corretora pode diferir; você pode corrigir manualmente, e o automático nunca sobrescreve a sua correção.
- **Lançamento manual e importação** do histórico da corretora, para quem prefere registrar depois.

O seu diário é só seu. Nenhuma rota recebe o id de outro usuário, e a plataforma não usa diários para treinar modelos.

## Lendo as estatísticas

O diário mostra a sua **taxa de acerto** (vitórias divididas por vitórias mais derrotas; empates à parte) junto com um **intervalo de confiança de 95%**, calculado pelo método de Wilson, e o **ponto de equilíbrio** do payout médio que você lançou. As três leituras possíveis:

- o limite **inferior** do intervalo está acima do equilíbrio: há evidência de vantagem;
- o limite **superior** está abaixo do equilíbrio: há evidência de que você perde;
- o equilíbrio está **dentro** do intervalo: ainda não dá para saber.

Com poucas operações o intervalo é largo. 62% em 24 operações parece ótimo, mas o intervalo vai de cerca de 43% a 79% — inclui perder dinheiro. O relatório semanal ("Seu acerto real nesta semana") e os recortes por expiração, horário, dia da semana e setup ajudam a achar onde você vai melhor ou pior, desde que você lembre que cada recorte tem amostra menor.

## Resultados apertados

A liquidação usa a Binance como **referência**. A Exnova mostra preços muito próximos, mas não idênticos. Quando o preço no vencimento fica a uma distância minúscula do preço de entrada, essa pequena diferença entre as fontes pode inverter o resultado. Esses casos são marcados como **apertados** e reportados à parte. Uma taxa de acerto que depende muito de apertados é frágil: na corretora ela pode ser outra.

## O modo sombra

Antes de qualquer estratégia mostrar um sinal a um cliente, ela precisa provar que funciona **em dados que ainda não existiam quando ela foi criada**. É isso que o **modo sombra** faz:

1. o motor de sinais roda ao vivo e grava cada candidato com a decisão, o preço de referência, a tolerância e o vencimento pela regra da corretora;
2. o liquidador fecha cada um no vencimento, com a mesma regra usada para os sinais públicos;
3. o resultado é medido com o intervalo de Wilson e comparado ao equilíbrio do payout vigente;
4. só o administrador vê os sinais de sombra.

Uma estratégia só sai da sombra se estiver aprovada pela validação estatística. E o caminho de volta também é automático: se, nos últimos 100 sinais públicos decididos, até o **limite superior** do intervalo de Wilson cair abaixo do equilíbrio, a combinação é desligada e volta para a sombra, com um alerta ao admin.

Por que tanto cuidado? Porque backtests enganam. Pesquisadores como Bailey, Borwein, López de Prado e Zhu mostraram que, quando se testam muitas variações de uma estratégia no mesmo histórico, a melhor delas quase sempre parece boa no passado e decepciona no futuro. O teste ao vivo em sombra é a forma mais direta de proteger o cliente disso.

## Erros comuns

- **Registrar só as operações boas.** O diário vira propaganda pessoal.
- **Comemorar 70% em 15 operações.** Olhe o intervalo, não só a porcentagem.
- **Ignorar os apertados.** Eles podem estar sustentando a sua taxa.
- **Fatiar demais as estatísticas.** Recortes pequenos geram 'descobertas' por acaso.
- **Achar que a sombra é segredo comercial.** Ela é a etapa de prova; nenhum sinal sem prova chega ao cliente.
