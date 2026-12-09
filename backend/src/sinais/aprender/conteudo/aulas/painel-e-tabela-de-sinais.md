---
{
 "id": "painel-e-tabela-de-sinais",
 "trilha": "intermediario",
 "ordem": 5,
 "titulo": "Como ler o painel de análise e a tabela de sinais",
 "descricao": "Seção por seção, o que o painel da plataforma mostra, de onde vem cada número e como ler COMPRA, VENDA e AGUARDAR com probabilidade calibrada e tamanho da amostra.",
 "versao": 1,
 "atualizado_em": "2026-12-01",
 "minutos": 14,
 "objetivos": [
  "Ler cada seção do painel e ligar o número ao conceito das aulas anteriores",
  "Entender que o painel descreve o último minuto fechado",
  "Interpretar probabilidade calibrada e n",
  "Entender por que AGUARDAR é a resposta mais comum — e a mais honesta"
 ],
 "termos": [
  "aguardar",
  "probabilidade"
 ],
 "resumo": [
  "O painel descreve o último minuto fechado, com o mesmo código usado nos testes do laboratório.",
  "O resumo é montado por regras fixas só com os números do painel: nenhuma frase inventa dado.",
  "A tabela tem uma linha por expiração; cada expiração tem a sua validação.",
  "Probabilidade calibrada: entre os sinais parecidos testados, essa foi a frequência de acerto; n é quantos foram.",
  "AGUARDAR significa que não há vantagem comprovada para aquela expiração — e é a resposta enquanto nenhum modelo for aprovado."
 ],
 "fontes": [
  {
   "titulo": "Average True Range (ATR)",
   "editora": "StockCharts ChartSchool",
   "url": "https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/average-true-range-atr"
  },
  {
   "titulo": "Support and Resistance",
   "editora": "StockCharts ChartSchool",
   "url": "https://chartschool.stockcharts.com/table-of-contents/chart-analysis/support-and-resistance"
  },
  {
   "titulo": "Average Directional Index (ADX)",
   "editora": "StockCharts ChartSchool",
   "url": "https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/average-directional-index-adx"
  },
  {
   "titulo": "Binomial proportion confidence interval",
   "editora": "Wikipedia",
   "url": "https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval"
  }
 ],
 "quiz": [
  {
   "pergunta": "O painel mostra 'Último minuto fechado · 10:41–10:42'. O que isso significa?",
   "alternativas": [
    "A análise prevê o minuto 10:41–10:42",
    "O mercado fechou às 10:42",
    "Os sinais valem até 10:42",
    "Os números consideram candles até o que fechou às 10:42, sem o candle em formação"
   ],
   "correta": 3,
   "explicacao": "A análise usa só candles fechados. O candle em formação aparece no gráfico, mas não entra nas contas."
  },
  {
   "pergunta": "Uma linha da tabela mostra 'COMPRA · 57% · n = 640'. Como ler?",
   "alternativas": [
    "57% de chance garantida de ganhar",
    "O preço vai subir 57%",
    "Em 640 sinais parecidos fora da amostra, cerca de 57% acertaram; é uma estimativa com incerteza",
    "640 pessoas compraram"
   ],
   "correta": 2,
   "explicacao": "Probabilidade calibrada é frequência histórica em dados que o modelo nunca viu; o n diz em quantos casos ela se apoia."
  },
  {
   "pergunta": "Por que todas as expirações mostram AGUARDAR com 'Nenhum modelo validado para esta expiração'?",
   "alternativas": [
    "A plataforma está com defeito",
    "Nenhuma combinação passou ainda nos critérios estatísticos acima do equilíbrio do payout; a plataforma não inventa sinais",
    "O mercado está fechado",
    "É preciso pagar a mais"
   ],
   "correta": 1,
   "explicacao": "Só existe sinal onde houve vantagem comprovada fora da amostra. Sem isso, a resposta honesta é AGUARDAR."
  },
  {
   "pergunta": "De onde vêm as frases do resumo do painel?",
   "alternativas": [
    "De regras fixas que montam frases só com os números do próprio painel",
    "De um texto livre gerado por inteligência artificial",
    "De analistas humanos",
    "De notícias"
   ],
   "correta": 0,
   "explicacao": "O resumo é feito por templates determinísticos. Cada número citado está nos campos do painel; nada é inventado."
  },
  {
   "pergunta": "O que muda entre os modos Essencial e Avançado?",
   "alternativas": [
    "Os sinais são diferentes",
    "O Essencial atrasa os dados",
    "O Avançado tem probabilidades maiores",
    "O Avançado mostra mais detalhes (indicadores, price action); os dados e sinais são os mesmos"
   ],
   "correta": 3,
   "explicacao": "Os dois modos usam a mesma análise. O Essencial mostra o necessário para decidir; o Avançado abre os detalhes."
  }
 ]
}
---
## Uma descrição do último minuto fechado

O painel de análise é recalculado a cada fechamento de candle de 1 minuto. No topo ele mostra o preço e o intervalo do **último minuto fechado** (por exemplo, 10:41–10:42). Tudo o que aparece abaixo foi calculado com candles **fechados** até ali, com o mesmo código que o laboratório usa nos testes históricos — a regra de ouro da plataforma é que o que é testado e o que é mostrado ao vivo sejam a mesma conta.

## O resumo

Logo abaixo do preço vem uma lista de frases curtas, como "Tendência de alta em 1m e 5m" ou "Preço a 0,4 ATR de uma resistência tocada 5 vezes". Elas são montadas por **regras fixas** a partir dos números do próprio painel. Não há texto livre: se uma frase cita um número, ele está num campo do painel. Quando falta histórico para algum tempo gráfico, a frase diz "Sem dados de tendência em…" em vez de afirmar algo.

## Seção por seção

- **Tendência (1m, 5m, 15m, 1h)**: alta, baixa ou lateral pela estrutura de topos e fundos de cada tempo gráfico (aula de estrutura).
- **Força da tendência (ADX)**: abaixo de 20, fraca; acima de 25, firme (aula de tendência e força).
- **Regiões**: a resistência logo acima e o suporte logo abaixo, com distância em ATR, número de toques e o selo "difícil de romper" a partir de 3 (aula de suporte e resistência).
- **Estrutura**: o último evento (BOS ou CHoCH) e os preços do último topo e fundo.
- **Volume**: volume relativo e pressão de compradores contra vendedores agressores (aula de volume).
- **Indicadores** (modo Avançado): RSI, histograma do MACD, Estocástico, %B de Bollinger e ATR.
- **Price action** (modo Avançado): impulso e desaceleração em ATR e a marcação de mercado lateral.

O ícone **?** ao lado de cada termo abre a explicação curta e leva à aula correspondente. O modo **Essencial** mostra o necessário para decidir; o **Avançado** abre os detalhes. Os dados e os sinais são os mesmos nos dois.

## A tabela de sinais

A tabela tem **uma linha por expiração** (1, 5, 15 e 30 minutos e 1 hora). Cada expiração é tratada como um problema separado, com seu próprio modelo e sua própria validação — um sinal de 1 minuto não diz nada sobre 15 minutos. Cada linha mostra:

- **direção**: COMPRA, VENDA ou AGUARDAR;
- **probabilidade calibrada**: entre os sinais parecidos testados em dados que o modelo nunca viu, a frequência com que acertaram;
- **n**: quantos desses sinais sustentam a estimativa;
- **motivo**, **janela de entrada**, **tolerância de preço** e **invalidação** quando há sinal.

## O que é "calibrada"

Um modelo é **calibrado** quando as probabilidades que ele diz batem com o que acontece: dos sinais em que ele disse 57%, cerca de 57% acertam. Muitos sistemas mostram números como "90% de assertividade" que nunca foram conferidos dessa forma. Aqui, a probabilidade só aparece se o erro de calibração medido estiver abaixo de um limite.

O **n** importa tanto quanto a porcentagem. 57% em 640 casos é uma estimativa razoável; 57% em 30 casos é quase ruído — o intervalo de confiança vai de cerca de 39% a 73%. A aula sobre validação mostra essa conta.

## Por que quase sempre AGUARDAR

Um sinal só aparece se a combinação de ativo e expiração mostrou vantagem **acima do ponto de equilíbrio do payout**, com folga, em dados fora da amostra, passando por vários critérios estatísticos. Até hoje, nenhuma combinação passou; por isso todas as linhas mostram **AGUARDAR** com o motivo "Nenhum modelo validado para esta expiração".

Isso não é falha: é o produto funcionando como prometido. Mostrar COMPRA ou VENDA sem vantagem comprovada seria vender o acaso — e o acaso, com payout abaixo de 100%, perde dinheiro. Enquanto isso, o painel continua útil para a sua própria leitura, e o modo treino deixa você medir essa leitura com honestidade.

## Erros comuns

- **Ler o painel como previsão.** Ele descreve o último minuto fechado.
- **Ignorar o n.** Uma porcentagem sem tamanho de amostra não diz quase nada.
- **Usar o sinal de uma expiração em outra.** Cada expiração tem sua validação.
- **Entrar fora da janela.** O sinal validado tem hora e preço.
- **Desconfiar do AGUARDAR e procurar sinais em outro lugar.** Ele é o resultado honesto de testes que ninguém passou.
