---
{
 "id": "validacao-e-sinais-falsos",
 "trilha": "avancado",
 "ordem": 4,
 "titulo": "O que significa 'validado' e por que a maioria dos sinais vendidos é falsa",
 "descricao": "Intervalo de Wilson, tamanho da amostra, sorte contra vantagem, comparações múltiplas e sobreajuste: as contas que separam um sinal real de um print bonito.",
 "versao": 1,
 "atualizado_em": "2026-12-01",
 "minutos": 18,
 "objetivos": [
  "Calcular e interpretar um intervalo de confiança de Wilson",
  "Entender quantas operações são necessárias para provar uma vantagem pequena",
  "Explicar por que muitos vendedores de sinais parecem bons só por sorte",
  "Conhecer os critérios que a plataforma exige antes de mostrar um sinal"
 ],
 "termos": [
  "amostra"
 ],
 "resumo": [
  "Uma taxa de acerto sem tamanho de amostra não diz nada: 6 em 10 é compatível com 31% a 83%.",
  "Vantagem só é demonstrada quando o limite inferior do intervalo de 95% passa do equilíbrio do payout.",
  "Para provar 56% de acerto contra um equilíbrio de 53,76% são necessárias cerca de 2.000 operações.",
  "Entre 1.000 pessoas operando ao acaso, cerca de 100 terão 60% ou mais em 50 operações — e são essas que vendem sinais.",
  "A plataforma exige n ≥ 300, Wilson acima do equilíbrio + 1 p.p., baselines, estabilidade mensal, correção para múltiplos testes e teste ao vivo."
 ],
 "fontes": [
  {
   "titulo": "Engineering Statistics Handbook — Confidence intervals for proportions",
   "editora": "NIST/SEMATECH",
   "url": "https://itl.nist.gov/div898/handbook/prc/section2/prc241.htm"
  },
  {
   "titulo": "Binomial proportion confidence interval (intervalo de Wilson)",
   "editora": "Wikipedia",
   "url": "https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval"
  },
  {
   "titulo": "The Probability of Backtest Overfitting (Bailey, Borwein, López de Prado e Zhu)",
   "editora": "SSRN",
   "url": "https://papers.ssrn.com/abstract=2326253"
  },
  {
   "titulo": "...and the Cross-Section of Expected Returns (Harvey, Liu e Zhu)",
   "editora": "National Bureau of Economic Research (NBER)",
   "url": "https://nber.org/papers/w20592"
  },
  {
   "titulo": "CFTC/SEC Investor Alert: Binary Options and Fraud",
   "editora": "Commodity Futures Trading Commission",
   "url": "https://www.cftc.gov/LearnAndProtect/AdvisoriesAndArticles/FraudAdv_BinaryOptions.html"
  }
 ],
 "quiz": [
  {
   "pergunta": "Um vendedor mostra 6 acertos em 10 sinais. O intervalo de 95% de Wilson vai de cerca de 31% a 83%. O que isso permite concluir?",
   "alternativas": [
    "Que ele acerta 60%",
    "Que ele é melhor que o equilíbrio",
    "Quase nada: o resultado é compatível tanto com perder quanto com ganhar muito",
    "Que ele perde"
   ],
   "correta": 2,
   "explicacao": "Com 10 operações o intervalo é enorme e inclui valores bem abaixo de 53,76%. Não há evidência de vantagem."
  },
  {
   "pergunta": "Quando se pode afirmar, com 95% de confiança, que há vantagem com payout de 86%?",
   "alternativas": [
    "Quando a taxa observada passa de 53,76%",
    "Quando o limite inferior do intervalo de Wilson passa de 53,76%",
    "Depois de 10 vitórias seguidas",
    "Quando o limite superior passa de 53,76%"
   ],
   "correta": 1,
   "explicacao": "A taxa observada oscila por sorte. Só quando até o cenário pessimista do intervalo supera o equilíbrio é que a vantagem está demonstrada."
  },
  {
   "pergunta": "Mil pessoas operam ao acaso (50%), 50 operações cada. Quantas, em média, terão 60% ou mais de acerto?",
   "alternativas": [
    "Cerca de 100",
    "Nenhuma",
    "Cerca de 10",
    "Cerca de 500"
   ],
   "correta": 0,
   "explicacao": "A chance de 30 ou mais acertos em 50 a 50% é de cerca de 10%. Em mil pessoas, cerca de cem — e são elas que costumam divulgar os resultados."
  },
  {
   "pergunta": "Por que testar muitas variações de uma estratégia no mesmo histórico é perigoso?",
   "alternativas": [
    "Porque gasta energia",
    "Porque a corretora proíbe",
    "Não é perigoso",
    "Porque a melhor variação tende a ser a que teve mais sorte naquele histórico, e decepciona em dados novos"
   ],
   "correta": 3,
   "explicacao": "É o problema das comparações múltiplas e do sobreajuste. Com 20 testes a 5% de significância, a chance de ao menos um falso positivo é de cerca de 64%."
  },
  {
   "pergunta": "Qual destes NÃO é um critério da plataforma para ligar um sinal?",
   "alternativas": [
    "Pelo menos 300 sinais não sobrepostos fora da amostra",
    "Limite inferior de Wilson acima do equilíbrio + 1 ponto percentual",
    "Prints de clientes satisfeitos",
    "Resultado melhor que estratégias simples de comparação"
   ],
   "correta": 2,
   "explicacao": "Depoimentos e prints não medem nada. Os critérios são estatísticos, fora da amostra, com correção para múltiplos testes e teste ao vivo."
  }
 ]
}
---
## A pergunta certa

"Quanto esse sinal acerta?" é a pergunta errada. A pergunta certa é: **"quanto ele acerta, em quantas operações, medidas como, e qual é a margem de erro?"**. Sem essas respostas, uma porcentagem é só um número bonito.

## O intervalo de confiança

Uma taxa de acerto observada é uma estimativa. Se uma moeda honesta for lançada 10 vezes, sair 6 caras é perfeitamente normal. O **intervalo de confiança** diz que faixa de taxas "verdadeiras" é compatível com o que foi observado. Para proporções, a plataforma usa o **intervalo de Wilson**, recomendado em manuais de estatística por se comportar bem mesmo com amostras pequenas e taxas perto de 0% ou 100%.

| Acertos | Taxa observada | Intervalo de 95% (Wilson) |
|---|---|---|
| 6 de 10 | 60% | 31% a 83% |
| 12 de 20 | 60% | 39% a 78% |
| 60 de 100 | 60% | 50% a 69% |
| 540 de 1.000 | 54% | 50,9% a 57,1% |
| 600 de 1.000 | 60% | 56,9% a 63,0% |

Com payout de 86%, o equilíbrio é 53,76%. Só a última linha mostra vantagem com 95% de confiança: o **limite inferior** passa do equilíbrio. Note que 54% em 1.000 operações — acima do equilíbrio! — ainda não prova nada.

## Quanto é preciso para provar uma vantagem pequena

Vantagens reais em mercados líquidos, quando existem, são pequenas. Suponha uma forma de operar que acerta de verdade 56%. Para o limite inferior do intervalo passar de 53,76%:

- com 300 operações, o intervalo vai de 50,3% a 61,5% — inconclusivo;
- com 1.000, de 52,9% a 59,1% — ainda inconclusivo;
- com cerca de **2.000**, de 53,8% a 58,2% — agora sim.

Ninguém que mostra "uma semana de resultados" tem dados para afirmar vantagem.

## Sorte contra vantagem

Imagine mil pessoas operando completamente ao acaso, 50 operações cada. A chance de uma delas acertar 60% ou mais (30 de 50) é de cerca de 10%. Ou seja, **cerca de cem** terão resultados "excelentes" só por sorte. Quem você acha que monta um grupo de sinais e posta os prints? Não são as outras novecentas.

Esse é o **viés de sobrevivência**: você só vê quem teve sorte. Somado a práticas comuns — apagar mensagens de sinais perdidos, mostrar só o dia bom, usar "gale" (martingale) para transformar derrotas em vitórias contadas, operar em ativos OTC cujo preço é definido pela própria corretora —, ele explica por que a maioria dos sinais vendidos por aí não resiste a uma conta honesta. Os reguladores americanos (SEC e CFTC) mantêm alertas sobre fraudes envolvendo opções binárias, incluindo promessas de retorno e manipulação de resultados.

## Comparações múltiplas e sobreajuste

O mesmo problema aparece dentro de um laboratório. Se você testa 20 estratégias sem vantagem nenhuma, cada uma com 5% de chance de parecer significativa por acaso, a chance de **pelo menos uma** parecer boa é de cerca de 64%. Teste centenas de combinações de indicadores e parâmetros e sempre haverá uma linda — no passado.

Pesquisadores de finanças levaram isso a sério. Harvey, Liu e Zhu mostraram que, com centenas de fatores testados pela academia, a barra estatística para aceitar um novo resultado precisa ser bem mais alta do que a usual. Bailey, Borwein, López de Prado e Zhu mostraram como estimar a probabilidade de a melhor estratégia de um backtest ser apenas sobreajuste. A conclusão das duas linhas é a mesma: **o melhor resultado de muitos testes é, em boa parte, sorte**, e precisa ser confirmado em dados novos.

## O que 'validado' quer dizer nesta plataforma

Uma combinação de ativo e expiração só mostra COMPRA ou VENDA se, nos dados fora da amostra (o modelo nunca os viu durante o treino) e no período final reservado:

1. tiver pelo menos **300 sinais não sobrepostos**;
2. o **limite inferior de Wilson** for maior que o equilíbrio do payout **mais 1 ponto percentual**;
3. for melhor que estratégias simples de comparação (comprar sempre, vender sempre, seguir o último candle, aleatório);
4. tiver **pelo menos 70% dos meses** acima do equilíbrio — não pode depender de um mês de sorte;
5. sobreviver à **correção para comparações múltiplas** (Benjamini-Hochberg) sobre todas as combinações testadas;
6. e passar por **60 a 90 dias de teste ao vivo** em modo sombra.

Até hoje, nenhuma combinação passou. Por isso a plataforma mostra AGUARDAR — e publica as derrotas no histórico quando houver sinais. Uma rodada confirmatória com meses novos está pré-registrada: as regras foram escritas antes de olhar os dados, para que ninguém possa ajustá-las depois.

## Como avaliar qualquer oferta de sinais

Pergunte: qual é o n? Há histórico completo, com as derrotas, com data e hora? O resultado está acima do equilíbrio do payout pelo intervalo de confiança, não pela média? Usa martingale? Opera OTC? Quantas estratégias foram testadas antes desta? Se as respostas não existirem, você já tem a resposta.

## Erros comuns

- **Aceitar porcentagem sem n.** "90% de assertividade" sem amostra é propaganda.
- **Olhar a taxa e não o intervalo.** 54% em 1.000 operações ainda não prova vantagem.
- **Confiar em prints.** Prints são selecionados.
- **Esquecer o 'gale'.** Contar a recuperação do martingale como vitória esconde as perdas grandes.
- **Acreditar no melhor backtest.** O melhor de muitos testes é, em boa parte, sorte.
