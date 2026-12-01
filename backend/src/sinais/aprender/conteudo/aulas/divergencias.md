---
{
 "id": "divergencias",
 "trilha": "avancado",
 "ordem": 2,
 "titulo": "Divergências: quando o preço e o indicador discordam",
 "descricao": "Divergência regular e oculta entre preço e RSI ou MACD, divergência de volume, como desenhar sem enganar a si mesmo e por que a maioria das divergências não vira nada.",
 "versao": 1,
 "atualizado_em": "2026-12-01",
 "minutos": 13,
 "objetivos": [
  "Identificar divergência regular de alta e de baixa",
  "Diferenciar divergência regular de divergência oculta",
  "Entender a divergência entre preço e volume que a plataforma mede",
  "Evitar os vieses mais comuns ao procurar divergências"
 ],
 "termos": [],
 "resumo": [
  "Divergência regular de baixa: preço faz topo mais alto e o oscilador faz topo mais baixo — perda de força da alta.",
  "Divergência regular de alta: preço faz fundo mais baixo e o oscilador faz fundo mais alto.",
  "Divergência oculta aponta continuação da tendência, não reversão.",
  "A plataforma mede também preço subindo com volume caindo (alta fraca) e o contrário.",
  "Divergência mostra perda de ritmo, não o momento da virada; numa tendência forte ela pode se repetir várias vezes."
 ],
 "fontes": [
  {
   "titulo": "Relative Strength Index (RSI) — divergências",
   "editora": "StockCharts ChartSchool",
   "url": "https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/relative-strength-index-rsi"
  },
  {
   "titulo": "MACD (Moving Average Convergence/Divergence Oscillator)",
   "editora": "StockCharts ChartSchool",
   "url": "https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/macd-moving-average-convergence-divergence-oscillator"
  },
  {
   "titulo": "Identifying Trend Reversals With RSI",
   "editora": "Charles Schwab",
   "url": "https://www.schwab.com/learn/story/identifying-trend-reversals-with-rsi"
  },
  {
   "titulo": "On Balance Volume (OBV)",
   "editora": "Fidelity Learning Center",
   "url": "https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/obv"
  }
 ],
 "quiz": [
  {
   "pergunta": "O preço fez um topo acima do anterior, mas o RSI fez um topo abaixo. Que divergência é essa?",
   "alternativas": [
    "Regular de baixa",
    "Regular de alta",
    "Oculta de alta",
    "Não é divergência"
   ],
   "correta": 0,
   "explicacao": "Preço mais alto com oscilador mais baixo nos topos é a divergência regular de baixa: a alta perdeu ritmo."
  },
  {
   "pergunta": "Numa tendência de alta, o preço faz um fundo mais alto e o RSI faz um fundo mais baixo. Isso é:",
   "alternativas": [
    "Divergência regular de baixa",
    "Falso rompimento",
    "CHoCH",
    "Divergência oculta de alta, lida como sinal de continuação"
   ],
   "correta": 3,
   "explicacao": "Na divergência oculta, o oscilador exagera a correção enquanto o preço mantém a estrutura. É lida como continuação da tendência."
  },
  {
   "pergunta": "O que a divergência de volume da plataforma com valor −1 indica?",
   "alternativas": [
    "Preço caindo com volume subindo",
    "Volume zero",
    "Preço subindo com volume caindo: alta com menos participação",
    "Pressão compradora máxima"
   ],
   "correta": 2,
   "explicacao": "A medida vale −1 quando o preço sobe com volume em queda (alta fraca) e +1 quando o preço cai com volume em queda."
  },
  {
   "pergunta": "Por que uma divergência não é, sozinha, um bom gatilho de entrada?",
   "alternativas": [
    "Porque só funciona em ações",
    "Porque mostra perda de ritmo, não o momento da virada; numa tendência forte ela se repete várias vezes antes de qualquer reversão",
    "Porque o RSI é proibido",
    "Porque é rara demais"
   ],
   "correta": 1,
   "explicacao": "O preço pode continuar subindo por muito tempo com divergências sucessivas. Ela é contexto, não gatilho."
  },
  {
   "pergunta": "Qual destes é um erro comum ao procurar divergências?",
   "alternativas": [
    "Escolher só os pares de topos que confirmam a ideia e ignorar os outros",
    "Comparar topos de preço com topos do oscilador nos mesmos candles",
    "Usar candles fechados",
    "Olhar o tempo gráfico da operação"
   ],
   "correta": 0,
   "explicacao": "Com liberdade para escolher os pontos, quase sempre se encontra uma divergência. Isso é viés de confirmação."
  }
 ]
}
---
## O que é uma divergência

Osciladores como o RSI e o MACD medem a **velocidade** do movimento. Normalmente, preço e oscilador andam juntos: topos mais altos no preço vêm com topos mais altos no oscilador. Quando eles discordam, temos uma **divergência**. Ela diz que o preço continua indo na mesma direção, mas com menos força do que antes.

## Divergência regular

- **Regular de baixa**: o preço faz um topo **mais alto**, o oscilador faz um topo **mais baixo**. A alta continua, mas cada novo topo vem com menos ímpeto.
- **Regular de alta**: o preço faz um fundo **mais baixo**, o oscilador faz um fundo **mais alto**. A queda continua, mas perdendo força.

[[figura:fig-divergencia-rsi]]

Na figura, o RSI foi calculado com a mesma fórmula do gráfico da plataforma (RSI de Wilder, 14 períodos). O segundo topo de preço é maior; o RSI correspondente é menor. Repare na legenda: isso mostra perda de força, **não** o momento da virada.

## Divergência oculta

A divergência **oculta** é o caso inverso e é lida como sinal de **continuação**:

- **oculta de alta**: numa tendência de alta, o preço faz um fundo **mais alto** (a estrutura se mantém), mas o oscilador faz um fundo **mais baixo** (a correção pareceu forte no oscilador);
- **oculta de baixa**: numa tendência de baixa, o preço faz um topo mais baixo e o oscilador um topo mais alto.

A ideia é que a correção assustou o oscilador mas não quebrou a estrutura do preço.

## Divergência de volume

A biblioteca de análise da plataforma também mede a relação entre a direção do preço e a do volume nos últimos 14 candles:

- **−1**: preço subindo com volume caindo — uma alta com cada vez menos participação;
- **+1**: preço caindo com volume caindo — uma queda que perde participantes.

É a mesma lógica: o movimento continua, mas o combustível diminui.

## Como desenhar sem se enganar

Divergências são fáceis de "achar" depois do fato. Para não se enganar:

1. **Use pivôs confirmados.** Compare topos e fundos reais da estrutura, não pontos escolhidos a dedo. A regra de pivôs com 3 candles de cada lado ajuda.
2. **Compare os mesmos candles.** O topo do oscilador precisa corresponder ao topo do preço (ou estar muito perto).
3. **Use candles fechados.** Uma divergência desenhada no candle em formação pode sumir no fechamento.
4. **Conte também as que falharam.** É a única forma de saber quantas vezes a divergência "funciona" no seu mercado e no seu tempo gráfico.

## Um exemplo passo a passo

Imagine o ETH no gráfico de 5 minutos, numa alta que já dura algumas horas. O primeiro topo confirmado sai em 3.410 com RSI em 74. O preço corrige, volta a subir e faz um novo topo confirmado em 3.425, mas desta vez o RSI marca 66. Preço mais alto, RSI mais baixo: divergência regular de baixa.

O que fazer com isso? Primeiro, verificar o resto do quadro. Se o novo topo encostou numa resistência com quatro toques, se o painel mostra desaceleração negativa e o volume relativo caiu, as evidências apontam na mesma direção: a alta está cansada. Se, ao contrário, a estrutura de 15 minutos e 1 hora segue em alta firme, com ADX acima de 30, a divergência pode ser só uma pausa. Em nenhum dos casos ela diz em que minuto o preço vai virar — e numa opção binária o minuto importa.

## Os limites

Numa tendência forte, o preço pode fazer três, quatro, cinco divergências seguidas e continuar subindo. Quem vende na primeira divergência vende cedo demais muitas vezes. A pesquisa sobre osciladores em geral é cética quanto ao poder de previsão isolado deles; por isso, na plataforma, divergências são **contexto** e entram no laboratório como candidatas, nunca como sinal automático.

Na prática, a divergência ganha peso quando aparece junto com outras evidências: o preço numa resistência forte, uma desaceleração no impulso, um CHoCH na estrutura. Mesmo assim, é probabilidade.

## Erros comuns

- **Escolher os pontos que confirmam a ideia.** Com liberdade, sempre se acha uma divergência.
- **Usar divergência como gatilho.** Ela mostra perda de ritmo, não o instante da virada.
- **Confundir regular com oculta.** Uma aponta reversão, a outra continuação.
- **Ignorar o tempo gráfico.** Divergência no 1 minuto quase não pesa numa operação de 30 minutos.
- **Não registrar as que falharam.** Sem elas, a sua estatística mental fica otimista.
