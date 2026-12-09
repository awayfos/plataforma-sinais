---
{
 "id": "leitura-de-candles",
 "trilha": "iniciante",
 "ordem": 2,
 "titulo": "Leitura de candles: o que cada vela conta",
 "descricao": "Abertura, máxima, mínima e fechamento; corpo e pavios; tempos gráficos; e o ATR, a régua que a plataforma usa para medir distâncias.",
 "versao": 1,
 "atualizado_em": "2026-12-01",
 "minutos": 12,
 "objetivos": [
  "Ler os quatro preços de um candle e a cor dele",
  "Interpretar corpo e pavios como disputa entre compradores e vendedores",
  "Entender o que muda entre tempos gráficos",
  "Usar o ATR como régua de tamanho de candle"
 ],
 "termos": [
  "atr"
 ],
 "resumo": [
  "Cada candle resume um período com quatro preços: abertura, máxima, mínima e fechamento (OHLC).",
  "Corpo = abertura até fechamento; pavios = até onde o preço foi e voltou.",
  "Pavio longo mostra rejeição: o preço chegou lá e não ficou.",
  "Um candle de 5 minutos é a soma de cinco candles de 1 minuto: mesmo mercado, outra lente.",
  "O ATR é o tamanho médio dos candles recentes; a plataforma mede distâncias em ATR."
 ],
 "fontes": [
  {
   "titulo": "Introduction to Candlesticks",
   "editora": "StockCharts ChartSchool",
   "url": "https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/introduction-to-candlesticks"
  },
  {
   "titulo": "Candlestick chart (glossário)",
   "editora": "Investor.gov — U.S. Securities and Exchange Commission",
   "url": "https://www.investor.gov/introduction-investing/investing-basics/glossary/candlestick-chart"
  },
  {
   "titulo": "Introduction to Candlestick Charting",
   "editora": "American Association of Individual Investors (AAII)",
   "url": "https://www.aaii.com/journal/article/introduction-to-candlestick-charting"
  },
  {
   "titulo": "Average True Range (ATR)",
   "editora": "StockCharts ChartSchool",
   "url": "https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/average-true-range-atr"
  }
 ],
 "quiz": [
  {
   "pergunta": "Um candle abriu em 100, foi até 106, caiu até 98 e fechou em 104,5. Que tipo de candle é?",
   "alternativas": [
    "De alta, porque fechou acima da abertura",
    "De baixa, porque tocou 98",
    "Doji, porque tem pavios",
    "Não dá para saber sem o volume"
   ],
   "correta": 0,
   "explicacao": "A cor depende só da relação entre fechamento e abertura. Fechou em 104,5, acima de 100: candle de alta."
  },
  {
   "pergunta": "O que um pavio superior longo costuma indicar?",
   "alternativas": [
    "Que compradores dominaram até o fim",
    "Que o volume foi alto",
    "Que o próximo candle será de baixa com certeza",
    "Que o preço subiu, encontrou venda e voltou: rejeição de preços altos"
   ],
   "correta": 3,
   "explicacao": "O pavio mostra um preço que foi negociado mas não se sustentou até o fechamento. Indica rejeição, não garante o próximo movimento."
  },
  {
   "pergunta": "Como a plataforma monta um candle de 5 minutos?",
   "alternativas": [
    "Com o preço médio dos 5 minutos",
    "Com o último candle de 1 minuto repetido",
    "Com a abertura do primeiro minuto, máxima e mínima dos cinco, fechamento do último e soma do volume",
    "Ela não usa 5 minutos"
   ],
   "correta": 2,
   "explicacao": "A agregação segue a regra da Binance: abertura do primeiro, maior máxima, menor mínima, fechamento do último e volumes somados, alinhados em UTC."
  },
  {
   "pergunta": "O painel diz que o preço está a 0,5 ATR de uma região. O que isso significa?",
   "alternativas": [
    "Está a 0,5% de distância",
    "Está a meio candle típico de distância",
    "Está a 50 pontos",
    "A região tem 0,5 de força"
   ],
   "correta": 1,
   "explicacao": "ATR é o tamanho médio dos candles recentes. 0,5 ATR é metade de um candle típico, qualquer que seja o preço do ativo."
  },
  {
   "pergunta": "Por que medir distâncias em ATR em vez de em preço?",
   "alternativas": [
    "Porque torna a distância comparável entre ativos e momentos de volatilidade diferentes",
    "Porque o ATR prevê a direção",
    "Porque a corretora exige",
    "Porque o ATR é sempre 1"
   ],
   "correta": 0,
   "explicacao": "A ideia é comparabilidade: 100 dólares no BTC e 100 dólares no ETH são distâncias muito diferentes; em ATR, as duas viram 'quantos candles típicos'. O ATR não indica direção."
  }
 ]
}
---
## Quatro preços por período

Um gráfico de candles (velas japonesas) mostra, para cada período, quatro preços:

- **abertura**: o primeiro negócio do período;
- **máxima**: o preço mais alto negociado;
- **mínima**: o preço mais baixo;
- **fechamento**: o último negócio do período.

O retângulo é o **corpo**, que vai da abertura ao fechamento. As linhas finas acima e abaixo são os **pavios** (ou sombras), que vão até a máxima e a mínima. Se o fechamento ficou acima da abertura, o candle é de alta (verde no terminal); se ficou abaixo, é de baixa (vermelho).

[[figura:fig-anatomia-candle]]

Repare que a cor não diz se o preço subiu em relação ao candle anterior: diz só o que aconteceu dentro do próprio período. Um candle vermelho pode abrir bem acima do fechamento anterior e ainda assim terminar acima dele.

## Corpo e pavios contam uma disputa

Pense em cada candle como o placar de uma disputa entre quem quer comprar e quem quer vender:

- **Corpo grande, pavios pequenos**: um lado dominou o período inteiro. O preço andou e ficou onde chegou.
- **Corpo pequeno, pavios dos dois lados**: indecisão. O preço foi para cima, foi para baixo e terminou perto de onde começou.
- **Pavio superior longo**: o preço subiu, encontrou vendedores e voltou. Houve *rejeição* dos preços altos.
- **Pavio inferior longo**: o preço caiu, encontrou compradores e voltou. Houve rejeição dos preços baixos.

Essas leituras são descritivas: elas contam o que aconteceu, não o que vai acontecer. Na próxima aula você vai ver os padrões que juntam um ou mais candles e por que o contexto pesa mais do que o desenho.

## Tempos gráficos: o mesmo mercado, outra lente

O terminal mostra candles de 1 minuto até 1 semana. Um candle de 5 minutos é exatamente a soma de cinco candles de 1 minuto: abertura do primeiro, a maior máxima, a menor mínima, o fechamento do último e o volume somado. A plataforma monta os tempos maiores assim, alinhados em UTC, e confere a montagem contra os candles oficiais da Binance.

Por isso, a mesma hora de mercado pode parecer uma alta limpa no 15 minutos e um vai e vem confuso no 1 minuto. Nenhuma das duas visões está errada. O que importa é **combinar o tempo gráfico com a expiração** que você pretende usar: para uma operação de 15 minutos, um candle de 1 minuto isolado tem pouco peso.

Outro detalhe que engana iniciantes: o candle que ainda está em formação muda até o último segundo. Um martelo bonito aos 40 segundos pode virar um candle de baixa comum no fechamento. A análise da plataforma só usa **candles fechados**; o candle em formação aparece no gráfico apenas para você acompanhar o preço.

## ATR: a régua do mercado

O **ATR** (Average True Range, amplitude média verdadeira) mede o tamanho típico dos candles recentes. Para cada candle se calcula a amplitude verdadeira — o maior entre máxima menos mínima e as distâncias até o fechamento anterior, para incluir saltos entre candles — e se tira uma média móvel suavizada de 14 períodos.

O ATR não diz a direção. Ele diz quanto o preço costuma andar. Isso o torna uma régua excelente:

- quando o painel diz que o preço está **a 0,4 ATR de uma resistência**, significa menos da metade de um candle típico de distância;
- a tolerância de preço de um sinal é uma fração do ATR de 1 minuto: se o preço já fugiu mais do que isso, a entrada deixou de valer;
- medidas como impulso e correção também são expressas em ATR, o que permite comparar BTC e ETH, ou um dia calmo com um dia agitado.

Sem uma régua dessas, "perto" e "longe" não querem dizer nada: 50 dólares é quase nada no BTC num dia agitado e é muito no ETH num dia calmo.

## Erros comuns

- **Ler o candle em formação como se estivesse fechado.** O desenho muda até o último segundo.
- **Achar que a cor do candle prevê o próximo.** Uma sequência de verdes não obriga o próximo a ser verde.
- **Olhar só o fechamento e ignorar os pavios.** Os pavios mostram onde houve rejeição.
- **Comparar distâncias em preço entre ativos diferentes.** Use o ATR para comparar.
- **Usar o tempo gráfico errado para a expiração.** Para 15 minutos, observe 5 e 15 minutos antes de tirar conclusões de um candle de 1 minuto.
