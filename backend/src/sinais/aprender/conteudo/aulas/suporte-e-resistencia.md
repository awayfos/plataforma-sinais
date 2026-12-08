---
{
 "id": "suporte-e-resistencia",
 "trilha": "iniciante",
 "ordem": 4,
 "titulo": "Suporte, resistência e toques",
 "descricao": "Por que o preço reage em certas regiões, como a plataforma encontra essas regiões a partir de pivôs, o que significam os toques e a distância em ATR.",
 "versao": 1,
 "atualizado_em": "2026-12-01",
 "minutos": 14,
 "objetivos": [
  "Explicar por que suportes e resistências se formam",
  "Entender como a plataforma detecta regiões e conta toques",
  "Ler 'a 0,4 ATR de uma resistência tocada 5 vezes'",
  "Saber o que acontece quando uma região é rompida"
 ],
 "termos": [
  "suporte",
  "resistencia",
  "distancia_atr"
 ],
 "resumo": [
  "Suporte é onde compradores apareceram antes; resistência é onde vendedores apareceram antes.",
  "São regiões, não linhas exatas: a plataforma funde pivôs a até 0,5 ATR num só nível.",
  "Cada pivô novo perto do nível é um toque; o painel marca 'difícil de romper' a partir de 3.",
  "Distância em ATR diz quantos candles típicos faltam até a região.",
  "Rompida, a resistência costuma virar suporte (e vice-versa) — mas nem sempre."
 ],
 "fontes": [
  {
   "titulo": "Support and Resistance",
   "editora": "StockCharts ChartSchool",
   "url": "https://chartschool.stockcharts.com/table-of-contents/chart-analysis/support-and-resistance"
  },
  {
   "titulo": "Support and resistance",
   "editora": "Fidelity Learning Center",
   "url": "https://www.fidelity.com/learning-center/trading-investing/technical-analysis/support-and-resistance"
  },
  {
   "titulo": "Support for Resistance: Technical Analysis and Intraday Exchange Rates (Carol Osler, 2000)",
   "editora": "Federal Reserve Bank of New York — Economic Policy Review",
   "url": "https://www.newyorkfed.org/research/epr/00v06n2/0007osle.html"
  },
  {
   "titulo": "Support and Resistance Levels",
   "editora": "American Association of Individual Investors (AAII)",
   "url": "https://www.aaii.com/journal/article/support-and-resistance-levels"
  }
 ],
 "quiz": [
  {
   "pergunta": "Como a plataforma decide que dois topos parecidos são a mesma resistência?",
   "alternativas": [
    "Se tiverem o mesmo preço exato",
    "Se acontecerem no mesmo dia",
    "Se estiverem a até 0,5 ATR um do outro",
    "Se o volume for igual"
   ],
   "correta": 2,
   "explicacao": "Cada pivô novo é fundido ao nível mais próximo quando está a até 0,5 × ATR dele; vira um toque a mais. Senão, nasce um nível novo."
  },
  {
   "pergunta": "O painel mostra 'Resistência a 0,3 ATR · 6 toques · difícil de romper'. A leitura correta é:",
   "alternativas": [
    "O preço vai cair com certeza",
    "O preço está muito perto de uma região que já parou a alta várias vezes; comprar ali tem pouco espaço até o obstáculo",
    "A resistência fica a 0,3% do preço",
    "A resistência foi rompida 6 vezes"
   ],
   "correta": 1,
   "explicacao": "Toques medem quantas vezes a região segurou o preço; 0,3 ATR é menos de um terço de um candle típico. Isso descreve um obstáculo próximo, não uma previsão."
  },
  {
   "pergunta": "Por que suportes e resistências funcionam, quando funcionam?",
   "alternativas": [
    "Porque muitos participantes têm ordens e decisões ancoradas nesses preços",
    "Porque o gráfico tem memória mágica",
    "Porque a corretora segura o preço",
    "Porque o RSI fica em 50"
   ],
   "correta": 0,
   "explicacao": "Ordens pendentes, metas de lucro, stops e a lembrança de quem comprou ou vendeu ali criam concentração de decisões nesses preços. A pesquisa de Osler mostrou concentração de ordens perto de níveis publicados."
  },
  {
   "pergunta": "O que caracteriza um rompimento de resistência para a plataforma?",
   "alternativas": [
    "O pavio passar do nível",
    "Três candles verdes seguidos",
    "Volume acima da média",
    "O fechamento do candle passar de abaixo para acima do nível"
   ],
   "correta": 3,
   "explicacao": "Rompimento usa o fechamento: o candle anterior fechou abaixo ou no nível e este fechou acima. Se só o pavio passa e o fechamento volta, é falso rompimento."
  },
  {
   "pergunta": "Uma região com 10 toques é sempre a mais confiável?",
   "alternativas": [
    "Sim, quanto mais toques melhor, sem exceção",
    "Sim, porque 10 é o máximo",
    "Não: muitos toques também consomem as ordens que seguravam o preço, e a plataforma limita a contagem em 10",
    "Não, regiões com 1 toque são as melhores"
   ],
   "correta": 2,
   "explicacao": "Mais toques mostram uma região respeitada, mas cada teste gasta parte da demanda ou oferta ali. Por isso a contagem tem teto e o painel trata 3 ou mais como difícil, não como intransponível."
  }
 ]
}
---
## Onde o preço costuma parar

Olhe qualquer gráfico e você vai notar preços onde a queda parou mais de uma vez e preços onde a alta travou mais de uma vez. O primeiro tipo é um **suporte**: abaixo do preço atual, uma região onde compradores apareceram antes. O segundo é uma **resistência**: acima do preço, uma região onde vendedores apareceram antes.

[[figura:fig-suporte-resistencia]]

Por que isso acontece? Mercado é gente (e programas escritos por gente) tomando decisões. Quem comprou perto de 100 e viu o preço cair lembra desse preço e vende quando ele volta, para sair no zero a zero. Quem perdeu a alta que começou em 100 deixa uma ordem de compra ali esperando outra chance. Metas de lucro e ordens de proteção se acumulam em números redondos e em topos e fundos anteriores. Um estudo do Federal Reserve de Nova York (Osler, 2000) mostrou que níveis de suporte e resistência divulgados por bancos ajudavam a prever onde tendências intradiárias de câmbio iriam parar, e associou isso à concentração de ordens nesses preços.

## Regiões, não linhas

Um erro clássico é desenhar o suporte num preço exato e se frustrar quando o preço passa alguns centavos. Suporte e resistência são **faixas**. A plataforma lida com isso de forma objetiva:

1. Ela encontra **pivôs**: um topo é um candle cuja máxima supera as dos 3 candles anteriores e não é superada pelas dos 3 seguintes (o mesmo vale, ao contrário, para fundos). Por isso um pivô só é conhecido 3 candles depois — nada usa o futuro.
2. Cada pivô novo é comparado aos níveis já conhecidos. Se estiver a até **0,5 ATR** de um nível, é fundido nele (o preço do nível vira a média dos pivôs) e conta **um toque a mais**. Senão, vira um nível novo.
3. A contagem de toques tem teto de 10, e níveis muito antigos saem quando há níveis demais.
4. O painel mostra a resistência logo **acima** do preço e o suporte logo **abaixo**, com a distância em ATR e o número de toques.

## Lendo o painel

Uma linha como "Preço a 0,4 ATR de uma resistência tocada 5 vezes" quer dizer:

- **0,4 ATR**: menos da metade de um candle típico separa o preço da região. O espaço para subir antes do obstáculo é curto.
- **5 toques**: cinco pivôs diferentes pararam perto desse nível. A partir de 3 toques o painel mostra o selo **difícil de romper**.

[[figura:fig-painel-regioes]]

Para quem pensa numa COMPRA de 5 minutos, isso é informação valiosa: o preço precisa vencer uma região muito defendida em pouco tempo. Não quer dizer que vai cair; quer dizer que o caminho para cima tem um obstáculo conhecido logo à frente.

## Quando a região cede

Para a plataforma, **rompimento** acontece quando o fechamento passa para o outro lado do nível: o candle anterior fechou abaixo da resistência e este fechou acima. Se a máxima passou do nível, mas o fechamento voltou para baixo, é um **falso rompimento** — tema de uma aula da trilha avançada.

Depois de rompida, uma resistência muitas vezes passa a funcionar como suporte: quem vendeu ali e viu o preço subir pode querer recomprar no reteste. Esse comportamento é frequente, mas não é lei; trate-o como hipótese a ser confirmada pelo que o preço faz no reteste.

## Muitos toques: mais forte ou mais gasta?

Mais toques mostram que a região é respeitada. Ao mesmo tempo, cada teste consome parte das ordens que seguravam o preço ali. Uma região testada pela quinta vez em pouco tempo pode estar mais perto de ceder do que na segunda vez. Por isso a plataforma descreve (toques, distância) e não conclui sozinha.

## Erros comuns

- **Desenhar linhas exatas.** Pense em faixas da largura de meio ATR.
- **Ver suporte em todo lugar.** Uma região precisa de pivôs reais; um preço tocado uma vez é só um ponto.
- **Operar contra uma região forte sem motivo.** COMPRA a 0,2 ATR de uma resistência com 6 toques exige uma razão muito boa.
- **Confundir pavio com rompimento.** Rompimento é fechamento do outro lado.
- **Esquecer o tempo gráfico.** Regiões de 1 hora pesam mais do que regiões de 1 minuto.
