# Resultado da etapa exploratória — lead-lag, fluxo e sessões (2025-11 a 2026-04)

- **Pré-registro:** `docs/pesquisa/preregistro-leadlag-fluxo.md` (hash dos parâmetros
  `e520132640774d609dfff8858d54b1fc7f68390a2a723ef7207e3011b15fbea5`; código no commit `89c75dd`,
  congelado antes da rodada).
- **Rodada:** workflow "Pesquisa lead-lag e fluxo", run 48482733492, etapa `exploratoria`, aggTrades
  oficiais da Binance (spot e USD-M) reduzidos a barras de 1 s, walk-forward expansivo (2 meses só de
  treino, 4 meses de teste = 120 dias), purga de 20 min, embargo de 60 min, payout 0,86 (equilíbrio
  53,76%). Os artefatos (`familia.csv`, `operacoes.csv.gz`) ficam no run por 30 dias; o relatório
  completo está no log do job `avaliar`.
- **Estatuto:** exploratória. Nada aqui aprova ou valida; só a confirmatória decide (bloqueada até
  2027-07-15).

## Disponibilidade dos dados (sonda no runner)

| Fonte | HTTP |
|---|---|
| aggTrades diário spot e USD-M | 200 (arquivos de 22 a 34 MB por dia no dia testado) |
| `metrics` e `bookDepth` USD-M | 200 |
| `liquidationSnapshot`, `bookTicker`, klines de 1 s de futuros | 404 |
| `fapi.binance.com/fapi/v1/ping` | **451** (como previsto na Fase 18) |

Os arquivos de data.binance.vision funcionam nos runners; a API REST de futuros não. As features de
livro por nível, as liquidações reais e o `bookTicker` não existem no histórico: ver
`plano-coleta-livro.md`.

## Resultado

**Nenhuma das 76 hipóteses foi aprovada. Não há vantagem demonstrada.** Só um teste passou nos
critérios de nível na regra normal (n ≥ 300, 30 dias, IC inferior > 53,76%): **FLUXO `liq_proxy` do ETH
em 1 min** (taxa 57,22%, IC 54,47%–60,03%, n = 1.171). Ele **não** sobrevive ao Benjamini-Hochberg
(p = 0,0076 contra o limiar de 0,00066 para o primeiro da fila) e, na regra pessimista, cai para
46,94% (IC 44,20%–49,65%). Os demais grupos acima do equilíbrio têm IC inferior abaixo de 53,76%.

| Grupo (regra normal) | n | Op/dia | Taxa | IC 95% por dia | Quase-empates | Taxa pessimista |
|---|---|---|---|---|---|---|
| H-LL, modo líder (segue o líder), 4 pares, 1/5/15 min | 4.600–12.600 | 38–105 | 47,1%–50,2% | todos com limite superior ≤ 51,6% | 3%–31% | 31,8%–47,4% |
| H-LL, modo divergência, BTC→ETH (fut e spot) | 1.375–4.915 | 11–41 | 54,2%–55,7% | inferior 52,2%–53,3% | 6%–27% | 40,7%–52,2% |
| H-LL, divergência BTCfut→BTCspot e ETHfut→ETHspot | 476–2.111 | 4–18 | 49,6%–56,5% | inferior 45,9%–50,9% | 5%–45% | 29,6%–47,6% |
| H-FLUXO `imbalance` e `burst` (segue o fluxo) | 3.700–24.300 | 31–202 | 45,5%–47,5% | limite superior ≤ 48,7% | 3%–28% | 33,5%–45,5% |
| H-FLUXO `cvd_div` | 284–731 | 2–6 | 49,1%–57,0% | inferior 44,4%–51,3% | 3%–34% | 34,8%–54,2% |
| H-FLUXO `liq_proxy` (contra o movimento) | 880–1.171 | 7–10 | 53,9%–57,2% | inferior 50,8%–54,5% | 4%–18% | 46,9%–52,6% |
| H-SESSAO, 28 células (sessão e regime de volatilidade) | 660–3.600 | 5–30 | 43,4%–49,5% | todas com limite superior ≤ 51,9% | 3%–23% | 35,7%–47,0% |

Leitura honesta:

- **Seguir o líder (H-LL modo líder) e seguir o fluxo (imbalance, burst) perdem do equilíbrio** e
  ficam abaixo de 50%: a janela mais curta (5 s) foi a escolhida no treino quase sempre, e o que ela
  capta é reversão de microestrutura, não continuação. Operar o contrário seria uma hipótese **nova**,
  que exige pré-registro novo e confirmatória; não foi testada aqui.
- **Estrutura de defasagem (treino):** a correlação dos retornos de 1 s entre BTCfut e ETHspot é
  0,70 em lag 0, 0,10 em lag +1 s e 0,03 em +2 s, e zero depois. Qualquer atraso explorável do spot
  tem ~1 s, **menor que a entrada de 5 s** do pré-registro e da corretora; sobra pouco.
- **Divergência BTC→ETH** (54–56%) é o sinal mais consistente, mas o IC inferior fica em 52,2%–53,3%
  (abaixo do equilíbrio), os p-valores (0,06–0,28) não passam no BH e a regra pessimista derruba a
  taxa para 40,7%–52,2%.
- **Quase-empates pesam:** em 1 min no ETH, 26%–31% das operações terminam a menos de US$ 0,50 da
  entrada; mesmo no BTC (US$ 5) são 14%–42% em 1 min. A regra pessimista mostra que qualquer
  vantagem pequena em 1 min seria frágil ao desvio do preço do corretor.
- **Frequência:** de 2 a 200 operações por dia de teste por teste (uma por vencimento dentro do
  teste); os sinais úteis, quando existem, são raros (3–20 por dia).
- **Sessão/regime:** nenhuma célula chega perto do equilíbrio (máximo 49,5%). Como as hipóteses de
  base não têm vantagem, não há "melhor leitura" cujo desempenho por sessão faça diferença.
- **Nota de formatação:** os nomes de teste têm `|` e quebram a tabela Markdown do relatório; o
  `familia.csv` está íntegro. O código está fixado pelo SHA-256 e não foi alterado por isso.
