---
{
 "id": "volume-e-pressao",
 "trilha": "intermediario",
 "ordem": 3,
 "titulo": "Volume e pressão compradora ou vendedora",
 "descricao": "Volume relativo, agressão de compradores e vendedores medida pelos dados da Binance, VWAP e o que cada um diz — e não diz — sobre o próximo movimento.",
 "versao": 1,
 "atualizado_em": "2026-12-01",
 "minutos": 13,
 "objetivos": [
  "Ler o volume relativo do painel",
  "Entender o que é agressão (taker) e como a pressão compradora é calculada",
  "Usar o VWAP como referência de preço médio do dia",
  "Reconhecer os limites do volume em cripto"
 ],
 "termos": [
  "volume_relativo",
  "pressao_compradora",
  "vwap"
 ],
 "resumo": [
  "Volume relativo = volume do candle ÷ média dos últimos 20: 2,0 é o dobro do normal.",
  "Agressor é quem executa a mercado; a Binance informa quanto do volume foi de compradores agressores.",
  "A pressão do painel vai de −1 (só vendedores agressores) a +1 (só compradores), somada nos últimos 20 candles.",
  "VWAP é o preço médio do dia ponderado pelo volume, reiniciado à meia-noite UTC.",
  "Volume confirma participação, não direção futura: rompimento com volume alto também falha."
 ],
 "fontes": [
  {
   "titulo": "On Balance Volume (OBV)",
   "editora": "StockCharts ChartSchool",
   "url": "https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/on-balance-volume-obv"
  },
  {
   "titulo": "Volume-Weighted Average Price (VWAP)",
   "editora": "StockCharts ChartSchool",
   "url": "https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-overlays/volume-weighted-average-price-vwap"
  },
  {
   "titulo": "Market Data endpoints — Kline/Candlestick data (campo taker buy base asset volume)",
   "editora": "Binance Developers",
   "url": "https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints"
  },
  {
   "titulo": "Volume weighted average price (VWAP) — glossário",
   "editora": "Investor.gov — U.S. Securities and Exchange Commission",
   "url": "https://www.investor.gov/introduction-investing/investing-basics/glossary/volume-weighted-average-price-vwap"
  }
 ],
 "quiz": [
  {
   "pergunta": "O painel mostra volume relativo 0,4. O que isso quer dizer?",
   "alternativas": [
    "Volume de 40% acima da média",
    "Volume menor que a metade da média dos últimos 20 candles",
    "40 negócios no minuto",
    "Pressão vendedora de 40%"
   ],
   "correta": 1,
   "explicacao": "Volume relativo é a razão entre o volume do candle e a média recente. 0,4 é 40% do normal: mercado parado."
  },
  {
   "pergunta": "Quem é o 'agressor' num negócio?",
   "alternativas": [
    "Quem executou a mercado, aceitando o preço de quem estava esperando",
    "Quem deixou a ordem parada no livro",
    "A corretora",
    "Quem ganhou dinheiro"
   ],
   "correta": 0,
   "explicacao": "O agressor (taker) cruza o livro de ofertas. Compra agressora consome ofertas de venda; venda agressora consome ofertas de compra."
  },
  {
   "pergunta": "A pressão do painel está em −0,45. Qual a leitura?",
   "alternativas": [
    "Compradores agressores predominaram nos últimos 20 candles",
    "O preço vai cair 45%",
    "O volume caiu 45%",
    "Vendedores agressores predominaram nos últimos 20 candles"
   ],
   "correta": 3,
   "explicacao": "A medida vai de −1 a +1: (compra agressora − venda agressora) ÷ volume, somados em 20 candles. Negativo indica predomínio de venda agressora."
  },
  {
   "pergunta": "Sobre o VWAP do painel, é correto dizer que:",
   "alternativas": [
    "É uma média simples de 20 candles",
    "Prevê o fechamento do dia",
    "É o preço médio negociado no dia (UTC), ponderado pelo volume",
    "Só existe em ações"
   ],
   "correta": 2,
   "explicacao": "O VWAP acumula preço × volume desde a meia-noite UTC e divide pelo volume acumulado. É referência de preço justo do dia, não previsão."
  },
  {
   "pergunta": "Um rompimento veio com volume 3× a média. O que isso garante?",
   "alternativas": [
    "Que o preço vai continuar",
    "Que há mais participação no movimento; não garante continuação",
    "Que é falso rompimento",
    "Que o payout sobe"
   ],
   "correta": 1,
   "explicacao": "Volume alto mostra mais gente agindo naquele preço. Muitos rompimentos com volume alto ainda assim voltam."
  }
 ]
}
---
## Por que olhar o volume

O preço conta **onde** o mercado negociou; o volume conta **quanto**. Um movimento com pouca gente participando é mais frágil do que um movimento com muita. A ideia vem de longe — Joseph Granville popularizou o *On Balance Volume* nos anos 1960 com a noção de que o volume costuma anteceder o preço — e continua útil como **confirmação**, desde que não seja tratada como previsão.

## Volume relativo

Volume absoluto depende do ativo e do horário: o BTC negocia muito mais às 14h UTC do que às 3h. Por isso o painel mostra o **volume relativo**: o volume do candle dividido pela média dos últimos 20 candles.

- **1,0**: volume normal;
- **2,0**: o dobro do normal — o resumo do painel cita volumes a partir de 1,5;
- **0,5 ou menos**: volume baixo, mercado parado.

[[figura:fig-volume-pressao]]

Na figura, a faixa tem volume comum e o rompimento vem com cerca de três vezes a média. Isso mostra que mais participantes agiram naquele preço. Não garante que o movimento continue.

## Agressão: quem tomou a iniciativa

Toda negociação tem dois lados. Um deles deixou uma ordem parada no livro de ofertas (o **passivo**, ou *maker*). O outro chegou e aceitou aquele preço, executando a mercado (o **agressor**, ou *taker*). Quando o comprador é o agressor, ele "levanta" a oferta de venda; quando o vendedor é o agressor, ele "bate" na oferta de compra.

A Binance informa, em cada candle, quanto do volume foi de **compra agressora** (o campo *taker buy base asset volume*). A plataforma usa esse dado para calcular a **pressão compradora**:

- em cada candle: compra agressora menos venda agressora;
- somado nos últimos 20 candles e dividido pelo volume total do período;
- resultado de **−1** (só vendedores agressores) a **+1** (só compradores agressores), com **0** em equilíbrio.

O resumo do painel fala em "agressão compradora predominante" a partir de +0,3 e "agressão vendedora predominante" a partir de −0,3. É uma medida real do que aconteceu no livro, não uma estimativa a partir do formato do candle.

## VWAP: o preço médio do dia

O **VWAP** (*volume-weighted average price*) é o preço médio de todos os negócios do dia, ponderado pelo volume. Na plataforma ele reinicia à meia-noite UTC (21h em Brasília). Grandes participantes o usam como referência de execução: comprar abaixo do VWAP é comprar "mais barato que a média do dia". Na prática:

- preço acima do VWAP indica que, no dia, quem comprou está em média ganhando;
- o VWAP às vezes funciona como região de reação, como um suporte ou resistência móvel;
- no começo do dia ele se move muito (há pouco volume acumulado) e no fim quase não se mexe.

## Limites do volume em cripto

O volume que a plataforma mostra é o da **Binance Spot**, a fonte de referência. O mesmo ativo negocia em dezenas de outras bolsas e em mercados futuros, que às vezes lideram o movimento. Além disso, a Exnova não divulga volume próprio. O volume da Binance é uma amostra grande e de boa qualidade do mercado, mas não o mercado inteiro.

E o mais importante: volume e agressão descrevem o que **já** aconteceu. Uma pressão compradora forte pode terminar exatamente porque os compradores mais ansiosos já compraram.

## Erros comuns

- **Comparar volume absoluto entre horários.** Use o volume relativo.
- **Ler pressão compradora como previsão de alta.** É o placar do passado recente.
- **Confiar em rompimento só porque teve volume.** Volume aumenta a participação, não a certeza.
- **Esquecer que o VWAP reinicia.** No começo do dia (UTC) ele ainda é instável.
- **Tirar conclusões do volume de um candle de 1 minuto isolado.** Um único negócio grande distorce o minuto.
