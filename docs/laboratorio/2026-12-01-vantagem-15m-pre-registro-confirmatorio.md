# Pré-registro confirmatório — Fase 6d (meses novos)

- **Data:** 2026-12-01, depois da descoberta (`2026-12-01-vantagem-15m-resultado.md`) e **antes** de
  existir qualquer arquivo de 2026-11 na Binance (os mensais de futuros saem ~dia 15 do mês seguinte).
- **Regra de ouro:** só contam meses que fecham depois deste commit: **2026-11, 2026-12, 2027-01,
  2027-02, 2027-03 e 2027-04** (6 meses). Nada da descoberta (2024-11..2026-10) conta como prova.
- Esta família é **separada** da confirmatória da Fase 6b (1m/5m e emenda A 15m/30m, entrada + 2..10 s
  em todo minuto) e da Fase 6c. Cada uma tem o próprio BH.

## 1. Família (Benjamini-Hochberg q = 0,05 sobre 3 testes)

| Teste | Ativo | Exp. | Configuração | Nível | Ops/dia esperadas (descoberta / holdout visto) | Taxa esperada (descoberta / holdout visto) |
|---|---|---|---|---|---|---|
| T1 | ETHUSDT | 15m | B | 5% | 10,7 / 13,7 | 57,3% / 54,6% |
| T2 | ETHUSDT | 15m | B | 10% | 19,7 / 23,5 | 56,4% / 55,0% |
| T3 | ETHUSDT | 30m | B | 2% | 3,7 / 4,2 | 58,8% / 54,3% |

Escolha: na família de 15m, as duas linhas do ETH com maior Wilson inferior entre as que sobreviveram ao
BH com ≥ 4.000 operações e ≥ 90% dos meses acima (5% e 10%); no 30m, a sobrevivente com maior taxa
(B ETH 2%). C, C2 e R não entram porque não superaram B; I não entra porque a regra muda a cada mês e o
30m não a tinha na família. BTC não entra.

## 2. Configuração congelada (código deste PR)

- **Modelo B:** HGB com os hiperparâmetros da Fase 6, features `fs-2` + `fs-3` + janela (minutos até o
  vencimento e retorno desde o início da janela em ATR); rótulo = alta/baixa do vencimento do slot contra a
  entrada em decisão + 2..10 s; treino com metade das decisões de cada slot (15m) ou um quarto (30m).
- **Walk-forward mensal:** para o mês de teste M, treino = M − 7 … M − 2 (6 meses), calibração = M − 1;
  purga pelo vencimento real e embargo de 1 h.
- **Pontuação** = |p − 0,5|. **Limiar** = quantil da pontuação sobre todas as linhas de decisão do mês de
  calibração: 0,95 (nível 5%), 0,90 (nível 10%), 0,98 (nível 2%).
- **Limiares numéricos do primeiro mês (2026-11)**, impressos pela rodada da descoberta (modelo congelado
  treinado em 2026-04..09 e calibrado em 2026-10):

  | Teste | Limiar de \|p − 0,5\| em 2026-11 |
  |---|---|
  | T1 (15m, 5%) | 0,151937 |
  | T2 (15m, 10%) | 0,128089 |
  | T3 (30m, 2%) | 0,236137 |

  Os meses seguintes recalculam o limiar com a mesma regra (o modelo é retreinado todo mês).
- **Política P1:** em cada slot, o primeiro minuto da janela (15m: E − 15 … E − 6; 30m: E − 30 … E − 11)
  com pontuação ≥ limiar; lado = COMPRA se p > 0,5. Entrada em decisão + 2..10 s; recusa se o preço andou
  > 0,5 × ATR14(1m) (continua olhando os minutos seguintes); uma operação por slot.
- **Execução e liquidação:** vencimento alinhado ao relógio da Exnova (15m: corte 5 min; 30m: corte
  10 min, hipótese), preço = fechamento do candle de 1 s da Binance, empate devolve, payout 0,86
  (equilíbrio 53,76%).

## 3. Critérios (os do projeto, §13.3, sobre os 6 meses somados)

Uma linha **passa** se: n ≥ 300; Wilson inferior > 54,76% (equilíbrio + 1 p.p.); ≥ 70% dos meses (com ≥ 10
operações) acima de 53,76%; sobrevive ao BH das 3. Leitura obrigatória ao lado, sem mudar a decisão: taxa
pessimista com a faixa incerta de 5 USD (Emenda 2 da descoberta) e valor esperado por operação.

**Poder declarado** (probabilidade de Wilson inferior > equilíbrio em 6 meses): T1 87% se a taxa real for
a da descoberta, 12% se for a do holdout visto; T2 88% / 35%; T3 76% / 5%. Com o critério do projeto
(equilíbrio + 1 p.p.), e a taxa da descoberta: T1 61%, T2 49%, T3 56%. **Não passar não prova que não há vantagem; passar não prova 57%.**

## 4. Execução

Depois da publicação de 2027-04 (a partir de ~2027-05-16), no `main`, workflow **"Vantagem 15m"**:

- `argumentos`: `--inicio 2026-04 --fim 2027-04 --novos-desde 2026-11`
- `extra_ativo`: `--congelar=`

O relatório imprime a seção "CONFIRMATÓRIA em meses novos" com as 3 linhas, o BH e os critérios. Leituras
mensais intermediárias (com `--fim` no último mês publicado) são **só descritivas**: a decisão é a dos 6
meses.

## 5. Implicação de produto, se passar

Cartão no primeiro minuto da janela, nos campos pedidos pelo cliente, com a taxa medida na confirmatória:
`COMPRAR · 15 min · faixa de preço de compra X–Y · Z% de chance (n = …, IC 95% a–b)` — faixa = preço da
decisão ± 0,5 × ATR14(1m), válida até o prazo de compra (vencimento − 5 min).

Se qualquer item mudar, a rodada deixa de ser confirmatória e precisa de outros meses novos.
