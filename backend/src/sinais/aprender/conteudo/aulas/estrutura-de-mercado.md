---
{
 "id": "estrutura-de-mercado",
 "trilha": "intermediario",
 "ordem": 1,
 "titulo": "Estrutura de mercado: topos, fundos, BOS e CHoCH",
 "descricao": "Como a sequência de topos e fundos define a tendência, o que é uma quebra de estrutura (BOS) e uma mudança de caráter (CHoCH), e como a plataforma detecta os dois sem olhar o futuro.",
 "versao": 1,
 "atualizado_em": "2026-12-01",
 "minutos": 15,
 "objetivos": [
  "Classificar topos e fundos em HH, HL, LH e LL",
  "Definir tendência pela estrutura, não por impressão",
  "Diferenciar BOS de CHoCH",
  "Entender por que um pivô só é confirmado alguns candles depois"
 ],
 "termos": [
  "estrutura"
 ],
 "resumo": [
  "Alta = topos mais altos (HH) e fundos mais altos (HL); baixa = topos mais baixos (LH) e fundos mais baixos (LL).",
  "BOS: o fechamento rompe o último pivô a favor da tendência — a tendência continua.",
  "CHoCH: o fechamento rompe o último pivô contra a tendência — primeiro aviso de virada.",
  "Na plataforma, um pivô precisa de 3 candles de cada lado e só existe 3 candles depois: nada usa o futuro.",
  "Estrutura descreve o passado recente com regras claras; ela não garante o próximo movimento."
 ],
 "fontes": [
  {
   "titulo": "Dow Theory",
   "editora": "StockCharts ChartSchool",
   "url": "https://chartschool.stockcharts.com/table-of-contents/market-analysis/dow-theory"
  },
  {
   "titulo": "Dow Theory — Trends",
   "editora": "Incredible Charts",
   "url": "https://www.incrediblecharts.com/technical/dow_theory_trends.php"
  },
  {
   "titulo": "Break of Structure (BOS)",
   "editora": "TradingView Education",
   "url": "https://www.tradingview.com/education/breakofstructure"
  },
  {
   "titulo": "Market Structure Shift (MSS) & Break of Structure (BOS)",
   "editora": "TradingView Education",
   "url": "https://tradingview.com/education/marketstructure"
  }
 ],
 "quiz": [
  {
   "pergunta": "Uma sequência de topos 100 → 104 → 108 e fundos 96 → 99 → 103 descreve:",
   "alternativas": [
    "Tendência de baixa",
    "Lateral",
    "CHoCH de baixa",
    "Tendência de alta (HH e HL)"
   ],
   "correta": 3,
   "explicacao": "Topos mais altos e fundos mais altos são a definição clássica de tendência de alta, herdada da Teoria de Dow."
  },
  {
   "pergunta": "Numa tendência de alta, o preço fecha abaixo do último fundo. O que a plataforma marca?",
   "alternativas": [
    "BOS de alta",
    "BOS de baixa",
    "CHoCH de baixa",
    "Nada"
   ],
   "correta": 2,
   "explicacao": "Romper contra a tendência vigente é mudança de caráter (CHoCH). Romper a favor seria BOS."
  },
  {
   "pergunta": "Por que um topo só aparece no painel alguns candles depois de acontecer?",
   "alternativas": [
    "Por atraso da Binance",
    "Porque o pivô exige que os 3 candles seguintes não superem a máxima; antes disso ele não é conhecido",
    "Porque o painel atualiza a cada hora",
    "Para esconder informação"
   ],
   "correta": 1,
   "explicacao": "Um topo só é topo quando o preço deixa de superá-lo. Confirmar com 3 candles à direita evita usar o futuro — o que tornaria qualquer teste falsamente bom."
  },
  {
   "pergunta": "O que diferencia o BOS do CHoCH?",
   "alternativas": [
    "O BOS rompe a favor da tendência atual e o CHoCH rompe contra ela",
    "O BOS usa pavio e o CHoCH usa fechamento",
    "O CHoCH só existe em 1 minuto",
    "Não há diferença"
   ],
   "correta": 0,
   "explicacao": "Os dois são rompimentos do último pivô por fechamento. A diferença é o sentido em relação à tendência estrutural vigente."
  },
  {
   "pergunta": "Um CHoCH de baixa apareceu no 1 minuto, mas a estrutura de 1 hora segue em alta. Qual a leitura mais prudente?",
   "alternativas": [
    "A alta acabou em todos os tempos gráficos",
    "Vender com expiração de 1 hora",
    "Ignorar sempre o 1 minuto",
    "É um aviso no tempo curto; no contexto maior pode ser só uma correção"
   ],
   "correta": 3,
   "explicacao": "Cada tempo gráfico tem a sua estrutura. Uma virada no curto prazo dentro de uma alta maior é, muitas vezes, uma correção."
  }
 ]
}
---
## Tendência é uma sequência, não uma impressão

Dizer que "o mercado está subindo" é vago. A forma mais antiga e mais objetiva de definir tendência vem da **Teoria de Dow**, do início do século XX: numa alta, cada topo supera o anterior e cada fundo fica acima do anterior; numa baixa, o contrário. Os nomes em inglês ficaram populares:

- **HH** (higher high): topo mais alto que o anterior;
- **HL** (higher low): fundo mais alto que o anterior;
- **LH** (lower high): topo mais baixo;
- **LL** (lower low): fundo mais baixo.

Alta = HH + HL. Baixa = LH + LL. Quando os sinais se misturam (um topo mais alto com um fundo mais baixo, por exemplo), a estrutura está indefinida.

## Como a plataforma acha os pivôs

Para classificar topos e fundos, primeiro é preciso encontrá-los. A plataforma usa uma regra fixa, com **k = 3**:

- um **topo** é um candle cuja máxima é maior que as dos 3 candles anteriores e não é superada pelas dos 3 seguintes;
- um **fundo** é o espelho disso com as mínimas.

O detalhe que separa uma análise honesta de uma enganosa: o topo só pode ser confirmado **depois** dos 3 candles seguintes. Até lá, ninguém sabe se o preço vai continuar subindo. Por isso o pivô aparece na análise com 3 candles de atraso. Muitos indicadores "perfeitos" que circulam por aí desenham topos e fundos olhando o futuro — no gráfico passado parecem infalíveis e ao vivo não funcionam. Os testes desta plataforma verificam automaticamente que nenhum cálculo usa dado posterior ao instante da decisão.

## BOS e CHoCH

Com os pivôs em mãos, dois eventos importam:

- **BOS (break of structure, quebra de estrutura)**: o candle **fecha** além do último pivô **a favor** da tendência. Numa alta, fechar acima do último topo; numa baixa, fechar abaixo do último fundo. É a confirmação de que a tendência continua.
- **CHoCH (change of character, mudança de caráter)**: o candle fecha além do último pivô **contra** a tendência. Numa alta, fechar abaixo do último fundo. É o primeiro aviso de que a tendência pode estar virando.

[[figura:fig-estrutura-bos-choch]]

Na figura, todas as marcações foram feitas pelo próprio detector da plataforma sobre uma série ilustrativa: os pivôs com os rótulos HH/HL/LH/LL, as linhas de BOS na alta e o CHoCH quando o preço fecha abaixo do último fundo. Repare que o rompimento é sempre por **fechamento**. Um pavio que passa do pivô e volta não conta.

O painel mostra o **último evento** de estrutura e os preços do último topo e do último fundo. Quando aparece "Mudança de caráter para baixa (CHoCH)", leia: a sequência de alta acabou de ser contrariada no tempo gráfico de 1 minuto.

## Estrutura em vários tempos gráficos

Cada tempo gráfico tem a sua estrutura. É comum ver um CHoCH de baixa no 1 minuto dentro de uma alta firme no de 1 hora: no tempo maior, isso costuma ser só uma correção. O painel mostra a tendência estrutural em 1, 5, 15 minutos e 1 hora justamente para você enxergar esse quadro de uma vez. Para uma operação de 15 minutos, um CHoCH no 15 minutos pesa muito mais do que um no 1 minuto.

## O que a estrutura não faz

Estrutura é uma descrição disciplinada do passado recente. Ela ajuda a responder "a favor de quem o mercado tem andado?" e "onde fica o ponto que, se rompido, muda essa leitura?". Ela não diz quando a tendência vai acabar. Depois de um CHoCH, o preço pode retomar a tendência anterior; depois de um BOS, pode virar no candle seguinte. Por isso nenhum evento de estrutura vira sinal sozinho: só entra no motor de decisão o que passa na validação estatística.

## Erros comuns

- **Marcar pivô antes da confirmação.** Um topo de agora pode ser superado no próximo candle.
- **Usar pavio como rompimento.** BOS e CHoCH exigem fechamento além do nível.
- **Ler CHoCH como reversão garantida.** É um aviso, não uma certeza.
- **Misturar tempos gráficos sem perceber.** A estrutura de 1 minuto e a de 1 hora podem discordar — e as duas estão certas.
- **Desenhar a estrutura que você quer ver.** Use a regra fixa; a plataforma faz isso por você.
