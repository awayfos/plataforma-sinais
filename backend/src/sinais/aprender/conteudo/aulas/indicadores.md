---
{
 "id": "indicadores",
 "trilha": "intermediario",
 "ordem": 4,
 "titulo": "Indicadores: RSI, MACD, Estocástico, Bollinger e Fibonacci",
 "descricao": "O que cada indicador do painel mede de fato, como é calculado, como costuma ser lido e onde ele falha.",
 "versao": 1,
 "atualizado_em": "2026-12-01",
 "minutos": 18,
 "objetivos": [
  "Explicar o que RSI, MACD, Estocástico e %B de Bollinger medem",
  "Entender por que sobrecomprado não é sinal de venda",
  "Usar as retrações de Fibonacci como regiões de atenção",
  "Saber que indicadores são transformações do próprio preço"
 ],
 "termos": [
  "rsi",
  "macd",
  "estocastico",
  "bollinger"
 ],
 "resumo": [
  "Indicadores são contas feitas com o próprio preço (e às vezes o volume): reorganizam a informação, não trazem informação nova.",
  "RSI (14) compara altas e baixas recentes, de 0 a 100; acima de 70 e abaixo de 30 são extremos que podem durar muito.",
  "MACD = EMA 12 − EMA 26; o histograma é a diferença entre o MACD e a sua média de 9.",
  "Estocástico %K e %B de Bollinger mostram a posição do preço dentro de uma faixa recente.",
  "Fibonacci marca proporções de um movimento; são regiões de atenção, não alvos exatos."
 ],
 "fontes": [
  {
   "titulo": "Relative Strength Index (RSI)",
   "editora": "StockCharts ChartSchool",
   "url": "https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/relative-strength-index-rsi"
  },
  {
   "titulo": "MACD (Moving Average Convergence/Divergence Oscillator)",
   "editora": "StockCharts ChartSchool",
   "url": "https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/macd-moving-average-convergence-divergence-oscillator"
  },
  {
   "titulo": "Bollinger Bands",
   "editora": "StockCharts ChartSchool",
   "url": "https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-overlays/bollinger-bands"
  },
  {
   "titulo": "Fibonacci Retracements",
   "editora": "StockCharts ChartSchool",
   "url": "https://chartschool.stockcharts.com/table-of-contents/chart-analysis/fibonacci-retracements"
  },
  {
   "titulo": "Relative Strength Index (RSI)",
   "editora": "Fidelity Learning Center",
   "url": "https://fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/RSI"
  }
 ],
 "quiz": [
  {
   "pergunta": "O RSI está em 78 há 20 candles e o preço segue subindo. Qual a leitura correta?",
   "alternativas": [
    "Numa tendência forte o RSI pode ficar acima de 70 por muito tempo; sobrecomprado descreve força, não indica topo",
    "Venda imediata: está sobrecomprado",
    "O indicador quebrou",
    "O RSI vai a 100 no próximo candle"
   ],
   "correta": 0,
   "explicacao": "Acima de 70 significa que as altas recentes foram muito maiores que as baixas. Em tendências fortes isso dura; vender só por esse motivo é lutar contra a força."
  },
  {
   "pergunta": "Como é calculada a linha do MACD?",
   "alternativas": [
    "Média simples de 12 menos média simples de 26",
    "RSI menos 50",
    "Volume vezes preço",
    "EMA de 12 menos EMA de 26 dos fechamentos"
   ],
   "correta": 3,
   "explicacao": "MACD = EMA(12) − EMA(26). A linha de sinal é a EMA(9) do MACD e o histograma é MACD − sinal."
  },
  {
   "pergunta": "O %B de Bollinger está em 1,05. O que isso significa?",
   "alternativas": [
    "O preço está 5% acima da média",
    "A volatilidade subiu 5%",
    "O preço fechou um pouco acima da banda superior",
    "O preço está no meio das bandas"
   ],
   "correta": 2,
   "explicacao": "%B = 0 na banda inferior, 0,5 na média e 1 na superior. Acima de 1, o fechamento passou da banda superior."
  },
  {
   "pergunta": "Por que se diz que indicadores 'não trazem informação nova'?",
   "alternativas": [
    "Porque são pagos",
    "Porque são calculados a partir do mesmo preço e volume que já estão no gráfico",
    "Porque só funcionam em ações",
    "Porque usam o futuro"
   ],
   "correta": 1,
   "explicacao": "RSI, MACD e Bollinger são transformações dos preços passados. Ajudam a ler, mas não sabem nada que o preço não saiba."
  },
  {
   "pergunta": "Depois de um impulso de 100 para 120, a retração de 61,8% fica em:",
   "alternativas": [
    "107,64",
    "112,36",
    "61,80",
    "118,00"
   ],
   "correta": 0,
   "explicacao": "Retração = topo − 0,618 × (topo − fundo) = 120 − 0,618 × 20 = 107,64."
  }
 ]
}
---
## O que é um indicador

Todo indicador do painel é uma conta feita com os preços (e às vezes o volume) que já estão no gráfico. Ele **reorganiza** a informação para destacar algo — velocidade, posição numa faixa, volatilidade — mas não acrescenta informação que o preço não tenha. Isso explica dois fatos importantes: indicadores diferentes costumam concordar entre si (porque vêm da mesma fonte), e nenhum deles sabe o futuro.

## RSI: a velocidade das altas e baixas

O **RSI** (Índice de Força Relativa), de J. Welles Wilder, compara o tamanho médio das altas com o das baixas nos últimos 14 candles e transforma isso numa escala de 0 a 100. RSI 50 é equilíbrio; perto de 100, quase só houve altas; perto de 0, quase só baixas.

A leitura tradicional chama de **sobrecomprado** acima de 70 e de **sobrevendido** abaixo de 30. O ponto que mais engana iniciantes: sobrecomprado **não** é sinal de venda. Numa tendência forte o RSI fica acima de 70 por dezenas de candles enquanto o preço continua subindo.

[[figura:fig-rsi-sobrecompra]]

O RSI é mais útil para ver **mudanças de ritmo** (aula de divergências) e para descrever o estado do momento do que para apontar topos e fundos.

## MACD: médias que se aproximam e se afastam

O **MACD**, de Gerald Appel, é a diferença entre duas médias exponenciais: EMA de 12 menos EMA de 26. Quando a média rápida se afasta para cima da lenta, o MACD cresce; quando as duas se aproximam, ele encolhe. A **linha de sinal** é a EMA de 9 do próprio MACD, e o **histograma** é a distância entre as duas.

O painel mostra o histograma em unidades de preço. Positivo e crescendo: o impulso de alta está acelerando. Positivo e diminuindo: a alta continua, mas perdendo velocidade. Como é feito de médias, o MACD é **atrasado** e dá muitos cruzamentos falsos em mercado lateral.

## Estocástico: onde o preço fechou na faixa

O **Estocástico %K** mede onde o fechamento ficou dentro da faixa máxima–mínima dos últimos 14 candles: 100 é fechar na máxima, 0 na mínima. Valores altos numa alta são normais; o estocástico é muito sensível e oscila bastante em prazos curtos.

## Bandas de Bollinger e o %B

As **Bandas de Bollinger**, de John Bollinger, ficam a 2 desvios-padrão acima e abaixo de uma média de 20 períodos. Quando a volatilidade cai, as bandas se apertam; quando sobe, se abrem.

[[figura:fig-bollinger]]

O painel mostra o **%B**: 0 na banda inferior, 0,5 na média, 1 na superior (pode passar de 1 ou ficar abaixo de 0). A largura das bandas também entra na regra de mercado lateral da plataforma. Duas leituras clássicas: bandas muito apertadas costumam anteceder um movimento maior (sem dizer a direção), e tocar a banda não é, por si só, sinal de reversão — numa tendência forte o preço "anda" encostado nela.

## Fibonacci: proporções de um movimento

As **retrações de Fibonacci** dividem um movimento (do fundo ao topo, por exemplo) nas proporções 23,6%, 38,2%, 50%, 61,8% e 78,6%. A ideia é que correções costumam parar perto dessas regiões. O cálculo é simples: numa alta de 100 a 120, a retração de 61,8% fica em 120 − 0,618 × 20 = 107,64.

[[figura:fig-fibonacci]]

Use com cuidado. Há muitos níveis e alguns sempre vão parecer "funcionar" depois do fato. A escolha do fundo e do topo muda tudo. Trate os níveis como regiões de atenção, sobretudo quando coincidem com suportes, resistências ou pivôs da estrutura.

## Onde os indicadores falham

- Todos são atrasados em algum grau.
- Os parâmetros (14, 12/26/9, 20/2) são convenções, não leis.
- Eles não sabem nada sobre notícias, liquidez ou o que acontece em outras bolsas.
- Usados em excesso, dão a ilusão de confirmação: cinco indicadores concordando podem ser a mesma informação contada cinco vezes.

## Erros comuns

- **Vender só porque o RSI passou de 70.** Em tendência forte, isso é lutar contra a força.
- **Empilhar indicadores para "confirmar".** Eles vêm da mesma fonte.
- **Operar cada cruzamento do MACD.** Na lateral, a maioria é falsa.
- **Tratar Fibonacci como alvo exato.** São regiões, e a escolha dos extremos muda os níveis.
- **Mudar parâmetros até o passado ficar bonito.** É sobreajuste: funciona no gráfico velho e falha no novo.
