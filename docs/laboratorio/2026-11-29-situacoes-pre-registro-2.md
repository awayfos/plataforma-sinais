# Pré-registro 2 do Motor de Situações — RASCUNHO, aguardando o cliente

> **RASCUNHO — aguardando o cliente. NÃO ESTÁ ATIVO.** Nada aqui vale como pré-registro enquanto não for
> aprovado e ativado num commit próprio, que troque este aviso pela data de ativação. Só podem ser
> avaliados meses que **fecham depois** da ativação. O cliente pode refinar a regra de 1m (§3) antes disso.

- **Data do rascunho:** 2026-11-29.
- **Origem:** resultado da Fase 6c (`2026-11-26-situacoes-resultado.md`) e revisão do PR #18. A S7 não foi
  testada (n < 300). O cliente mostrou um gráfico de 1m do BTC: a mesma zona de topo (~60.970–60.990) foi
  tocada várias vezes em ~2 h e cada toque recuou ~150–200 USD. A S6/S6a da Fase 6c usa máximas de 15m e
  não captura esse padrão.
- **Regra de ouro:** só meses novos. Nada da descoberta 2024-11..2026-10 conta como prova. Os números da
  Fase 6c sobre S7 só motivam a hipótese.

## 1. Família (Benjamini-Hochberg, q = 0,05, sobre 3 testes)

Para ganhar poder, cada teste **junta espelhos e ativos** (topo + fundo, BTC + ETH). A regra de um sinal
por vencimento continua valendo dentro de cada ativo × espelho, e as operações são somadas depois.

| Teste | Situação | Expiração |
|---|---|---|
| T1 | S7 (regra idêntica à do pré-registro 1, §2) | 15 min |
| T2 | S7 | 30 min |
| T3 | S6-1m (§3) | 15 min |

## 2. Execução e dados

Execução idêntica ao pré-registro 1, §3: entrada em decisão + 2..10 s por hash, tolerância de
0,5 × ATR(1m), vencimento da Exnova válido só no prazo de compra, 1 s da Binance, payout 0,86
(p* = 53,76%). Os dados vêm de `situacoes/confirmacao.py`, com o 1 s do mês de aquecimento.

## 3. S6-1m — "toques repetidos na máxima/mínima do 1m em ~2 h" (a refinar com o cliente)

Topo (o fundo é o espelho exato):

1. **Janela:** os últimos 120 candles de 1m fechados (2 h). M = maior máxima da janela.
2. **Zona:** [M − 0,15 × ATR(14) de 15m, M], com o ATR do último 15m fechado. Escolha do rascunho: no BTC,
   0,15 × ATR(15m) dá algo em torno de 20–45 USD, compatível com a zona de ~20 USD do exemplo.
3. **Toque prévio:** pivô de alta de 1m (k = 3, entra ao confirmar) com máxima dentro da zona. Toques
   precisam estar a ≥ 10 min um do outro. Entre dois toques, e depois do último, o preço precisa ter
   recuado: alguma mínima ≤ zona − 0,5 × ATR(15m). O exemplo do cliente recua 150–200 USD, cerca de
   0,5–1 ATR(15m).
4. **Nenhum fechamento de 1m acima de M** na janela.
5. **Disparo:** com **1 ou 2 toques prévios** (o novo é o 2º ou o 3º, como S6a), o primeiro candle de 1m
   cuja máxima entra na zona, que fecha abaixo da zona e com pressão compradora < 0,50. Direção: venda.
6. **Antes da ativação:** contar as ocorrências dessa regra sem rótulo nos meses antigos, só para estimar
   o n esperado por mês. Essa contagem não olha resultado e não muda a regra.

Pontos para o cliente decidir: o tamanho da zona (0,15 × ATR(15m) ou um valor fixo em %), o recuo mínimo
entre toques, a janela de 2 h, e se entram o 2º e o 3º toque ou só o 2º.

## 4. Estratégia simples com n grande

A estratégia aleatória da Fase 6c tinha o n da própria chave e por isso ruído alto (54–67% só por acaso).
Aqui:

- **Aleatória com n grande:** direção sorteada (semente 42) em **todos** os minutos dos meses avaliados,
  simulada com a mesma execução e um sinal por vencimento, por ativo, somando os ativos. Também comprar
  sempre, vender sempre e seguir o último candle.
- **Critério:** taxa da situação > taxa da melhor estratégia simples **e** teste de duas proporções
  unilateral contra essa estratégia com p < 0,05.

## 5. Horizonte e critérios (uma única avaliação, sem espiar)

- **Horizonte fixo:** os 12 primeiros meses fechados depois da ativação. Avaliação única no fim, sem
  avaliações intermediárias com direito a aprovação. O acompanhamento mensal só imprime n.
- **Critérios por teste**, todos obrigatórios:
  1. n ≥ 300 operações decididas (somando espelhos e ativos);
  2. p-valor binomial unilateral contra p* sobrevive a Benjamini-Hochberg sobre os 3 testes;
  3. Wilson inferior 95% > p*;
  4. supera a melhor estratégia simples (§4);
  5. ≥ 70% dos meses com ≥ 10 operações decididas e taxa > p*.
- **Poder esperado** (binomial exata, nível 0,05/3 no pior caso do BH). A S7 em 15 min teve cerca de 58
  operações por mês na descoberta (somando espelhos e ativos), ou seja, n ≈ 700 em 12 meses:

  | n | Taxa observada mínima | Poder se a real for 56% | 58% | 60% |
  |---|---|---|---|---|
  | 350 | 59,7% | 9% | 28% | 57% |
  | 700 | 57,9% | 17% | 55% | 88% |
  | 1.000 | 57,2% | 23% | 71% | 97% |

  Com 6 meses (n ≈ 350) o poder é baixo. Por isso o rascunho propõe 12.
- **Aprovação:** um teste aprovado vira "Validado" para a combinação **somada**. A liberação por ativo ×
  espelho exige seguir com o modo sombra ao vivo (design §7) e com a regra de desligamento (§9b.4).

## 6. Proibido depois da ativação

Mudar qualquer número, trocar a família, mudar o horizonte, avaliar antes do fim do horizonte com direito
a aprovação, ou usar meses que fecharam antes da ativação.
