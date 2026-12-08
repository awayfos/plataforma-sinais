---
{
 "id": "expiracao-e-janela-de-compra",
 "trilha": "iniciante",
 "ordem": 5,
 "titulo": "Tempo de expiração e janela de compra na Exnova",
 "descricao": "Vencimento alinhado ao relógio, prazo de compra de 1 e 15 minutos, tolerância de preço e invalidação: por que um sinal tem hora para acabar.",
 "versao": 1,
 "atualizado_em": "2026-12-01",
 "minutos": 12,
 "objetivos": [
  "Calcular o vencimento de uma compra de 1 e de 15 minutos na Exnova",
  "Entender por que a mesma compra pode vencer em horários diferentes",
  "Ler a janela de entrada, a tolerância de preço e a invalidação de um sinal",
  "Escolher a expiração coerente com o tempo gráfico da análise"
 ],
 "termos": [
  "expiracao",
  "janela",
  "tolerancia",
  "invalidacao"
 ],
 "resumo": [
  "Na Exnova o vencimento é alinhado ao relógio: 1 min vence no próximo minuto cheio; 15 min vence em :00, :15, :30 ou :45.",
  "Prazo de compra: 30 s antes no 1 min; 5 min antes no 15 min. Depois dele, a compra vai para o vencimento seguinte.",
  "A janela de entrada de um sinal termina no prazo de compra (menos uma margem de segurança).",
  "Tolerância de preço: se o preço já andou mais que isso desde o sinal, não entre.",
  "Expiração e tempo gráfico precisam combinar; 1 minuto é o prazo mais sensível a diferenças de preço e de latência."
 ],
 "fontes": [
  {
   "titulo": "Como negociar opções binárias: um guia de A a Z",
   "editora": "IQ Option (plataforma Quadcode)",
   "url": "https://blog.iqoption.com/pt/how-to-trade-binary-options-an-a-z-guide-from-iq-option/"
  },
  {
   "titulo": "Basics of binary options trading explained",
   "editora": "IQ Option (plataforma Quadcode)",
   "url": "https://blog.iqoption.com/en/basics-of-binary-options-trading-explained/"
  },
  {
   "titulo": "Trading With and Without Expirations. What's the Difference?",
   "editora": "IQ Option (plataforma Quadcode)",
   "url": "https://blog.iqoption.com/en/trading-expirations"
  },
  {
   "titulo": "Binary options (glossário)",
   "editora": "Investor.gov — U.S. Securities and Exchange Commission",
   "url": "https://www.investor.gov/introduction-investing/investing-basics/glossary/binary-options"
  }
 ],
 "quiz": [
  {
   "pergunta": "Na Exnova, uma compra de 1 minuto feita às 10:30:20 vence quando?",
   "alternativas": [
    "10:31:20",
    "10:31:00",
    "10:32:00",
    "10:30:50"
   ],
   "correta": 1,
   "explicacao": "O vencimento é o primeiro minuto cheio com pelo menos 30 s pela frente. Às 10:30:20 faltam 40 s para 10:31:00, então vence às 10:31:00."
  },
  {
   "pergunta": "E se a mesma compra de 1 minuto for feita às 10:30:40?",
   "alternativas": [
    "Vence às 10:32:00, com cerca de 1 min 20 s pela frente",
    "Vence às 10:31:00",
    "Vence às 10:31:40",
    "É recusada"
   ],
   "correta": 0,
   "explicacao": "Depois do prazo de compra (30 s antes do minuto cheio), a compra passa para o vencimento seguinte: 10:32:00."
  },
  {
   "pergunta": "Para vencer às 14:45 numa operação de 15 minutos, até quando você pode comprar?",
   "alternativas": [
    "14:44:30",
    "14:30",
    "14:45",
    "14:40"
   ],
   "correta": 3,
   "explicacao": "No 15 minutos a compra fecha 5 minutos antes do vencimento. Para 14:45, o prazo é 14:40."
  },
  {
   "pergunta": "O cartão de sinal mostra 'Fora da janela, não entre'. O que aconteceu?",
   "alternativas": [
    "O sinal virou VENDA",
    "A corretora fechou",
    "Passou o prazo de compra para aquele vencimento ou o preço saiu da tolerância",
    "O modelo foi desligado"
   ],
   "correta": 2,
   "explicacao": "A janela tem limite de tempo (prazo de compra menos uma margem) e de preço (tolerância em ATR). Fora de qualquer um, a entrada já não corresponde ao que foi validado."
  },
  {
   "pergunta": "Por que a expiração de 1 minuto é a mais delicada?",
   "alternativas": [
    "Porque paga menos",
    "Porque pequenas diferenças de preço entre a corretora e a referência e alguns segundos de atraso pesam muito num movimento tão curto",
    "Porque não existe na Exnova",
    "Porque o gráfico de 1 minuto não tem candles"
   ],
   "correta": 1,
   "explicacao": "Em 1 minuto o preço anda pouco. Muitos resultados terminam 'apertados', e diferenças pequenas entre fontes ou de latência podem inverter o resultado."
  }
 ]
}
---
## Expiração não é cronômetro

Muita gente imagina que uma operação de 1 minuto dura exatamente 60 segundos a partir do clique. Na Exnova (e na IQ Option, que usa a mesma plataforma Quadcode) não é assim nas opções binárias clássicas: o **vencimento é alinhado ao relógio**. Existe uma grade de horários de vencimento e um **prazo de compra** antes de cada um.

## A regra de 1 minuto

Na expiração de 1 minuto, os vencimentos são os minutos cheios (10:31:00, 10:32:00…) e a compra para um vencimento fecha **30 segundos antes** dele. A regra prática: o vencimento é o primeiro minuto cheio com pelo menos 30 segundos pela frente.

| Horário da compra | Vencimento | Tempo real da operação |
|---|---|---|
| 10:30:05 | 10:31:00 | 55 s |
| 10:30:29 | 10:31:00 | 31 s |
| 10:30:35 | 10:32:00 | 1 min 25 s |

Repare: a mesma "operação de 1 minuto" pode durar de pouco mais de 30 segundos a quase 1 minuto e meio. Quem analisa um candle de 1 minuto e entra atrasado está, na prática, operando outra coisa.

## A regra de 15 minutos

Na expiração de 15 minutos, os vencimentos ficam em **:00, :15, :30 e :45** e a compra fecha **5 minutos antes**. Para vencer às 00:45, a compra vale até 00:40. Uma compra às 00:41 já vence às 01:00.

[[figura:fig-janela-15m]]

Isso tem uma consequência importante: dentro da janela de compra, o tempo até o vencimento varia de 15 a 5 minutos. Um sinal de 15 minutos emitido às 00:31 e outro às 00:39 miram o mesmo vencimento, mas o segundo tem bem menos tempo para o movimento acontecer. Por isso a plataforma trata o tempo restante como parte da decisão e o modo treino mostra o vencimento exato antes de você responder.

Para 5 e 30 minutos e 1 hora, a plataforma usa por hipótese a mesma lógica (grade do próprio prazo e corte proporcional) até a regra ser confirmada na corretora; essas expirações aparecem marcadas como hipótese onde isso importa.

## A janela de entrada de um sinal

Cada sinal COMPRA ou VENDA tem uma **janela de entrada** com dois limites:

- **Tempo**: vai até o prazo de compra do vencimento escolhido, menos uma pequena margem de segurança para a latência entre a plataforma, você e a corretora.
- **Preço**: a **tolerância de preço** é uma fração do ATR de 1 minuto em torno do preço de referência do sinal. Se o preço já andou mais do que isso, a vantagem medida no teste deixou de valer — o ponto de entrada é outro.

Fora de qualquer um dos dois limites, o cartão muda para **"Fora da janela, não entre"**. Também pode haver uma **invalidação**: uma condição que anula o sinal antes da entrada (por exemplo, um fechamento além de certo nível). Se ela acontecer, ignore o sinal.

## Combinando expiração e tempo gráfico

Uma regra simples ajuda: a análise deve olhar um tempo gráfico parecido com a expiração, e o contexto um tempo gráfico acima. Para 15 minutos, observe o 5 e o 15 minutos e confira a tendência de 1 hora. Para 5 minutos, o 1 e o 5 minutos com contexto de 15.

O prazo de 1 minuto merece cuidado extra. O movimento esperado é minúsculo, e a pesquisa desta plataforma mostrou que boa parte das operações de 1 minuto termina "apertada" — tão perto do preço de entrada que uma diferença mínima entre o preço da corretora e o da Binance pode inverter o resultado.

## Erros comuns

- **Entrar depois do prazo de compra sem perceber.** A operação passa para o vencimento seguinte e dura mais do que você planejou.
- **Achar que 15 minutos sempre duram 15 minutos.** Duram de 5 a 15, conforme o momento da compra.
- **Correr atrás do preço.** Se ele já saiu da tolerância, o sinal deixou de valer.
- **Ignorar a invalidação.** Ela existe justamente para os casos em que a condição do sinal se desfez.
- **Escolher a expiração depois de ver o gráfico andar.** A expiração faz parte do plano, não da desculpa.
