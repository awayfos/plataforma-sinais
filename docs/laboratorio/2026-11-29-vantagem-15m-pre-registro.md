# Pré-registro da descoberta — Fase 6d (vantagem no 15m)

- **Data:** 2026-11-29, antes de qualquer rodada rotulada desta fase. Nada aqui muda depois de ver
  resultados; qualquer desvio vai para "Desvios" no relatório, com o motivo.
- **Pergunta:** qual a maior taxa de acerto alcançável de forma honesta no 15m (e no 30m, secundário), e
  com qual frequência? O cliente quer 70%. O equilíbrio com payout 0,86 é 53,76%.
- **Natureza:** **descoberta**. Os meses 2024-11..2026-10 já foram usados por fases anteriores; nada
  daqui liga sinal. O resultado escolhe de 1 a 3 configurações para um **pré-registro confirmatório em
  meses novos** (2026-11 em diante), escrito depois desta rodada e antes de os meses novos existirem.

## 1. Dados e período

- Binance: spot 1m e 1 s; USD-M futuros: klines 1m, premiumIndexKlines 1m, fundingRate, metrics (5 min),
  bookDepth (~30 s). BTCUSDT e ETHUSDT. Período carregado 2024-11..2026-10.
- **Descoberta:** walk-forward 6/1/1 (treino 6 meses, calibração 1, teste 1) com meses de teste
  **2025-06..2026-07** (14 dobras). Purga pelo vencimento real, embargo de 1 h.
- **Holdout já visto:** meses de teste 2026-08, 2026-09, 2026-10, mesmas regras de dobra; reportado **uma
  vez**, marcado como "já visto", **sem uso em nenhuma escolha**.
- **Modelo congelado para 2026-11:** treino 2026-04..09, calibração 2026-10; os limiares numéricos são
  impressos para o pré-registro confirmatório.

## 2. Execução (Exnova, 15m)

- Vencimentos alinhados ao relógio (:00/:15/:30/:45). **Slot** = vencimento E; decisões nos fechamentos
  de minuto E − 15, …, E − 6 min (10 por slot; janela do cliente E − 15 min a E − 5 min). 30m: grade 30,
  corte 10 min (hipótese), decisões E − 30, …, E − 11 (20 por slot).
- Entrada **imediata**: decisão + 2..10 s (sorteio por hash do instante, como na Fase 6c); recusa se
  |preço na entrada − preço na decisão| > 0,5 × ATR14(1m) (`FORA_DA_TOLERANCIA`); entrada depois do prazo
  de compra = `FORA_DA_JANELA`. Preço = fechamento do candle de 1 s. Empate devolve (fora da taxa).
- **No máximo uma operação por slot e ativo.**

## 3. Features

- `fs-2` (Fase 6b, intacto).
- `fs-3` (novo, derivativos e calendário): taxa agressora do futuro (1/5/15 min), volume futuro/spot
  (15 min), base futuro/spot e sua variação (15 min) e z-score (60 min), retorno do futuro menos o do spot
  (5 min), prêmio (último, média 60 min, z-score 24 h, variação 15/60 min), último funding liquidado e
  minutos até o próximo, OI (variação 5/15/60 min e z-score 24 h; **atraso de 5 min**), razões long/short
  (top traders e contas; nível e variação 60 min), taker long/short, proxy de liquidação
  (min(ΔOI 5 min, 0) × sinal do retorno do mesmo intervalo), desequilíbrio do livro em ±1/2/5% e variação
  do de 1% em 15 min, minutos desde a abertura de Nova York (09:30 local) e de Londres (08:00 local), fim
  de semana.
- `fs-radar` (ideia do cliente, §6): estado dos últimos 15 e 60 min.
- Janela: minutos restantes até o vencimento, retorno desde o início da janela em ATR.
- Situações (Fase 6c, código intacto): para cada família S1–S8, direção do último evento nos 15 min
  anteriores (0 se nenhum).

## 4. Configurações (fixas)

| Id | Primário (direção) | Pontuação | Política |
|---|---|---|---|
| A | HGB `fs-2` + janela | \|p − 0,5\| | P1 |
| B | HGB `fs-2` + `fs-3` + janela | \|p − 0,5\| | P1 |
| C | B | secundário (meta-rotulagem): HGB sobre `fs-2` + `fs-3` + `fs-radar` + situações + janela + p, \|p − 0,5\| e lado do primário, rótulo = "o lado do primário acertou", treinado nas previsões **fora da dobra** do primário (3 blocos de 2 meses do treino, purgados) | P1 |
| C2 | C | igual a C | P2 |
| R | B | \|p − 0,5\|, só nas células de regime aprovadas no treino | P1 |

- HGB com os hiperparâmetros da Fase 6 (sem busca). Treino com metade das decisões de cada slot (paridade
  de minuto alternada) no 15m e um quarto no 30m.
- **P1 (parada causal no minuto):** percorre os minutos da janela em ordem; entra no primeiro em que a
  pontuação ≥ limiar; se a entrada for recusada pela tolerância, continua olhando; sem passagem, pula o slot.
- **P2 (recuo na janela, ideia do cliente):** sobre o minuto escolhido por P1, com direção d, espera até
  `espera` segundos (sem passar do prazo de compra − 2 s) o primeiro segundo s em que
  d × (preço(s) − preço(decisão)) ≤ −k × ATR; entra em s + 2 s. Sem recuo: `entrar` (no fim da espera
  + 2 s) ou `pular`. Grade: k ∈ {0,25; 0,5} × espera ∈ {60, 180 s} × {entrar, pular}, mais "imediata"
  (9 opções). Escolha por dobra **no OOF do treino** (linhas do top 20% de \|p − 0,5\|), pelo maior valor
  esperado por candidato (pulos valem 0). Recusa só se o preço correu a favor do lado > 0,5 × ATR
  (perseguir), não no recuo.
- **R (regime):** células = bloco de 4 h (UTC) × tercil de volatilidade (ATR/preço, tercis do treino) ×
  (retorno de 60 min a favor ou contra o lado) = 36 células; ficam as células com taxa OOF ≥ 53,76% e
  n ≥ 100 nas linhas do top 20% de \|p − 0,5\| do treino.
- **Limiares:** quantis da pontuação sobre **todas** as linhas de decisão do mês de calibração. Níveis de
  cobertura: top 50%, 20%, 10%, 5%, 2%, 1% das linhas.

## 5. Família, critérios e correção

- **Família principal 15m (BH, q = 0,05): 32 testes** = {B, C, C2, R} × {BTC, ETH} × níveis {20%, 10%,
  5%, 2%}. p-valor binomial exato unilateral contra 53,76%.
- **Família 30m (BH próprio): 16 testes** = {B, C} × {BTC, ETH} × {20%, 10%, 5%, 2%}.
- **Família do radar (BH próprio): 16 testes** (§6).
- **Diagnósticos (sem BH, sem direito a candidatura):** A; níveis 50% e 1%; BTC + ETH somados; P0 (só o
  primeiro minuto da janela, mesma pontuação de B); C2 − C pareado (ganho do recuo); C − B; B − A;
  situações com meta-rotulagem (ativos e espelhos juntos, por família S1–S8); estratégia ingênua de
  momento (sinal do retorno de 15 min, todo slot).
- **Candidata ao pré-registro confirmatório:** sobreviver ao BH **ou**, se nada sobreviver, as até 3
  linhas da família principal com maior Wilson inferior com n ≥ 300, desde que a taxa ≥ 53,76% e ≥ 60%
  dos meses de teste (com ≥ 10 operações) acima do equilíbrio — declaradas como "melhor aposta, sem
  significância". O holdout já visto não entra nessa escolha.
- Relatório por linha: operações/dia, n, taxa, Wilson 95%, valor esperado por operação, meses acima,
  p, BH.

## 6. Radar dos últimos 15 minutos (ideia do cliente)

Features `fs-radar`, para janelas W = 15 e 60 min de candles de 1m fechados até a decisão:
amplitude (máx − mín) em USD e em ATR14(1m); posição do preço na faixa (0 = mínima, 1 = máxima); toques
da máxima e da mínima (grupos de candles consecutivos com máxima ≥ máx − 0,15 × ATR, ou mínima ≤ mín +
0,15 × ATR); minutos desde a máxima e desde a mínima; máxima/mínima do bloco de 15m anterior fechado e do
de 1 h anterior: rompeu (alguma máxima do bloco atual passou) e falhou (rompeu e o fechamento atual voltou
para dentro); pressão compradora agressora do spot em 3/5/15 min; variação de OI e do prêmio em 15/60 min.

**Tabela condicional (fora da amostra, 15m, primeiro minuto da janela em que a condição vale, entrada
imediata, um por slot).** Oito condições, cada uma com espelho (topo → VENDA; fundo → COMPRA; espelhos
juntos numa célula):

| Célula | Condição no topo (fundo = espelho) | Lado |
|---|---|---|
| R1 esticado | amp15 ≥ 2 ATR e pos15 ≥ 0,9 | venda |
| R2 esticado + toques | R1 e toques da máx (15) ≥ 2 | venda |
| R3 falha no 15m | rompeu a máx do 15m anterior e voltou para dentro | venda |
| R4 falha + topo repetido | R3 e toques da máx (60) ≥ 2 e pos60 ≥ 0,8 | venda |
| R5 falha na 1 h | rompeu a máx da 1 h anterior e voltou | venda |
| R6 continuação | amp15 ≥ 2 ATR, pos15 ≥ 0,9 e pressão 5 ≥ 0,6 | compra |
| R7 pressão esgotada | pos15 ≥ 0,9 e pressão 3 < 0,45 | venda |
| R8 rompimento comprimido | amp60 ≤ 3 ATR e rompeu a máx do 15m anterior sem voltar | compra |

**16 testes** = 8 células × {BTC, ETH} (BTC + ETH somados como diagnóstico), meses de teste
2025-06..2026-07 (as células não têm parâmetro ajustado; o período é o mesmo da família principal para
comparar). Se um slot satisfaz topo e fundo da mesma célula no mesmo minuto, a célula não opera nele.

## 7. O que não pode acontecer

- Usar 2026-08..10 para escolher qualquer coisa.
- Acrescentar configuração, nível ou célula depois de ver números (vai para "Desvios" e não entra na
  família).
- Escolher o melhor preço de entrada depois do fato: toda política só usa preços até o instante da
  decisão de entrar.

## Emenda 1 (2026-11-30, antes de qualquer rodada rotulada): busca de indicadores e cartão do sinal

Pedido do cliente, registrado antes de qualquer número. Não muda nada das seções 1–7; só acrescenta.

### E1.1 Configuração I — busca automática de configurações de indicadores (aninhada)

Espaço de busca **fechado** (105 regras = 35 regras-base × 3 filtros de regime). Cada regra dá, em cada
minuto de decisão, COMPRA, VENDA ou nada; no slot vale o primeiro minuto com sinal (P1, entrada imediata).

| Família | Variações | Lado |
|---|---|---|
| RSI(n) no 1m e no 15m (blocos fechados) | n ∈ {7, 14, 21} × limites (inf, sup) ∈ {(30, 70), (25, 75), (20, 80)} × 2 tempos = 18 | reversão: RSI ≥ sup → venda; ≤ inf → compra |
| Bollinger(n, k) no 1m e no 15m | n ∈ {20, 50} × k ∈ {2; 2,5} × 2 tempos = 8 | reversão: fechamento acima da banda sup. → venda; abaixo da inf. → compra |
| Cruzamento de EMAs no 15m e na 1 h | (rápida, lenta) ∈ {(9, 21), (20, 50)} × 2 tempos = 4 | continuação: rápida > lenta → compra |
| MACD(12, 26, 9) no 15m e na 1 h | sinal do histograma × 2 tempos = 2 | continuação |
| Divergência de RSI14 no 1m | janela L ∈ {10, 20, 30} = 3 | máxima nova em L com RSI abaixo do RSI da máxima anterior da janela → venda (espelho: compra) |

Filtros de regime (× 3): nenhum; ADX14 do 15m ≥ 25 (tendência); ADX14 do 15m < 20 (lateral).

Procedimento por dobra (só dados da dobra): **busca no treino** — taxa de cada regra nos 6 meses de
treino (primeiro sinal por slot, rótulo com entrada por hash); ficam as 5 de maior Wilson inferior com
n ≥ 200. **Seleção na calibração** — entre as 5, a de maior taxa no mês de calibração (n ≥ 30; senão a
1ª do treino). **Nota no teste** — só a regra escolhida opera no mês de teste, com a simulação completa.
A taxa reportada de I é a do **procedimento** (regras diferentes por mês), então já inclui o custo da
busca. I entra na família principal de 15m: **+2 testes** (I × {BTC, ETH}); a família passa a 34 testes.
Diagnóstico: quais regras foram escolhidas em cada mês (estabilidade).

### E1.2 Melhor célula fora da amostra na maior seletividade

O relatório mostra, à parte, a célula (configuração × ativo × nível) com a maior taxa fora da amostra
no nível de 1% e em toda a curva, com n e Wilson 95%. É uma escolha **depois** de ver o teste (viés de
seleção): aparece marcada como tal e, se n < 300, como "n pequeno demais para significar algo".

### E1.3 Cartão do sinal

Para toda configuração que passar (e, como exemplo marcado "não validado", para a melhor aposta), o
relatório produz o cartão exatamente nos campos pedidos:
`VENDER · 15 min · faixa de preço de venda X–Y · Z% de chance (n = …, IC 95% a–b)`, em que:

- direção e expiração do sinal; vencimento (horário) e prazo de compra (vencimento − 5 min);
- **faixa de preço** = preços aceitos para a entrada até o prazo de compra: de preço da decisão −
  0,5 × ATR14(1m) até preço da decisão + 0,5 × ATR14(1m) (a regra de tolerância simulada; com P2, a faixa
  começa no preço-alvo do recuo);
- **Z%** = taxa fora da amostra do nível de pontuação em que o sinal caiu (walk-forward), com n e Wilson,
  e a probabilidade isotônica ajustada no mês de calibração para aquele sinal.

## Emenda 2 (2026-11-30, antes de qualquer rodada rotulada): faixa incerta do preço da corretora

O cliente informa que o preço do BTC na Exnova difere do da Binance em até ~5 USD para cada lado.
**Verificação de robustez em todo resultado reportado (15m e 30m), sem mudar nenhum critério de
aprovação nem a família:**

- **Faixa incerta:** operação liquidada com |preço no vencimento − preço na entrada| ≤ 5 USD no BTCUSDT;
  no ETHUSDT, 5 USD × (preço do ETH / preço do BTC) no minuto da entrada (fechamento de 1m do BTC spot).
- Toda tabela mostra a taxa **normal** e a taxa **pessimista** (operações na faixa incerta contadas
  como LOSS; empates na faixa também), mais a **fração na faixa incerta**.
- As decisões de BH, candidatas e cartões continuam usando a taxa normal (como pré-registrado); a
  pessimista é leitura de robustez e aparece ao lado.
