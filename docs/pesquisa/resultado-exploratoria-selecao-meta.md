# Resultado da etapa exploratória — seletividade extrema (H-SEL) e meta-rotulagem (H-META)

- **Pré-registro:** `docs/pesquisa/preregistro-selecao-meta.md` (hash dos parâmetros
  `f8cd27f712110384de17a9d1ed67842531d04c0641a5884004d51046c868dbc7`; fontes e commit fixados lá;
  nenhum parâmetro mudou depois do primeiro resultado).
- **Rodada:** workflow "Selecao Meta", run 48486773943, etapa `exploratoria` (meses de teste
  2025-06 a 2026-04, 11 dobras; treino 6 meses, calibração 1, purga e embargo de 60 min), dados
  oficiais da Binance (1m e 1 s), execução da Exnova (entrada em decisão + 2..10 s, empate devolve),
  payout 0,86 (equilíbrio 53,76%). Não houve rodada anterior nem repetição.
- **Estatuto:** exploratória. Nada aqui aprova ou valida; só a confirmatória (2027-01 a 2027-06,
  bloqueada no código até 2027-07-15) decide. Nenhum sinal, nenhuma probabilidade no produto.

## Resultado

**Nenhuma das 20 hipóteses foi aprovada. Não há vantagem demonstrada.** Nenhum teste teve limite
inferior do IC (bootstrap por blocos de 3 dias) acima de 53,76%, nem na regra normal nem na
pessimista; todos os p-valores ficaram em 0,13 ou mais, e nenhum sobrevive ao BH.

### H-SEL (seletividade extrema): a hipótese não se sustenta

A taxa **não sobe com a seletividade**; em geral cai. Todas as 12 configurações ficaram abaixo de 50%
(45,4% a 48,6%), com p ≈ 1.

| Ativo / expiração | q = 10% | q = 5% | q = 2% | Sem filtro (todas as chamadas) |
|---|---|---|---|---|
| BTC 5m | 48,63% (n 8715, 183/sem) | 48,23% (n 4311, 90/sem) | 47,60% (n 1794, 38/sem) | 48,99% |
| BTC 15m | 46,99% (n 2845, 60/sem) | 46,82% (n 1384, 29/sem) | 46,14% (n 557, 12/sem) | 48,02% |
| ETH 5m | 47,69% (n 8653, 182/sem) | 47,41% (n 4383, 92/sem) | 45,39% (n 1723, 36/sem) | 48,19% |
| ETH 15m | 45,61% (n 2861, 60/sem) | 45,83% (n 1475, 31/sem) | 45,56% (n 586, 12/sem) | 47,44% |

Frequência: com q = 2% sobram 12 a 38 operações por semana, ou seja, **a frequência não é o
problema** (n ≥ 300 e dias ≥ 30 foram atingidos em todos os 12 testes); o problema é que a
pontuação de confluência, **sem filtro, já fica abaixo do equilíbrio e a seleção pelo topo não a
melhora**. Observação *depois* de ver os dados, sem poder de decisão: a pontuação de tendência
parece apontar para o lado errado (o inverso não é hipótese pré-registrada nem foi testado).

### H-META (meta-rotulagem)

| Ativo / teste | n | Por semana | Taxa | IC 95% (blocos de 3 dias) | Taxa pessimista | p | Situações S1–S8 sem filtro |
|---|---|---|---|---|---|---|---|
| BTC sit 15m | 610 | 12,8 | 55,08% | 51,07%–59,66% | 52,86% | 0,27 | 49,94% |
| ETH sit 15m | 1174 | 24,6 | 54,68% | 51,80%–57,52% | 50,98% | 0,27 | 51,08% |
| BTC sit 5m | 434 | 9,1 | 50,00% | 45,36%–54,90% | 46,90% | 0,94 | 49,96% |
| ETH sit 5m | 211 | 4,4 | 54,50% | 46,54%–62,01% | 45,75% | 0,41 | 49,62% |
| BTC leit 15m | 49 | 1,0 | 32,65% | 18,92%–43,59% | 28,57% | 1,00 | 46,90% |
| ETH leit 15m | 173 | 3,6 | 43,35% | 36,90%–50,81% | 41,62% | 1,00 | 46,56% |
| BTC leit 5m | 18 | 0,4 | 55,56% | 33,33%–75,00% | 55,56% | 0,42 | 47,63% |
| ETH leit 5m | 50 | 1,1 | 60,00% | 47,37%–72,73% | 50,98% | 0,13 | 47,39% |

- **O único sinal de vida é o secundário sobre as situações no 15m**: levou as situações de ~50–51%
  para ~55% (BTC e ETH, n = 610 e 1174, 13 a 25 operações por semana). Mas **o limite inferior do IC
  (51,1% e 51,8%) fica abaixo do equilíbrio**, o p é 0,27 em ambos (nenhum sobrevive ao BH) e, na
  regra pessimista, a taxa cai para 52,9% e 51,0%. Estimativa pontual ~55% é compatível com o
  tamanho de efeito pequeno já visto na Fase 6d, mas **aqui não é distinguível de zero**.
- **Calibração fora da amostra:** o secundário é bem calibrado, porém quase sem poder de
  discriminação: Brier 0,2498 a 0,2500 contra 0,2500 da taxa-base nas situações (0,2490 contra 0,2489 e 0,2492 contra
  0,2494 na proxy da Leitura: nenhum ganho material). Por faixa de p (todas as H-META juntas), o acerto
  observado fica um pouco abaixo do previsto nas faixas altas (p 0,56–0,60: previsto 57,3%, observado
  53,4%; p > 0,60: previsto 62,5%, observado 56,0%, n = 141), ou seja, **há excesso de confiança nas
  caudas**. Só ~6.900 de ~217.000 candidatos com previsão passam de p = 0,53.
- **Proxy da Leitura (`leit`)** ficou abaixo do equilíbrio e com n pequeno (0,4 a 3,6 operações por
  semana): o limiar escolhido na calibração quase nunca foi atingido no teste, e o que foi operado
  perdeu. Lembrete: é um proxy offline, não a Leitura de produção.

### Robustez a desvio da corretora (quase-empates)

Fração das operações com |fechamento − entrada| ≤ US$ 5 (BTC) ou US$ 0,50 (ETH): **1,4% a 8,4%** em
H-SEL (maior no ETH e no 5m) e **3,4% a 16,0%** em H-META (ETH sit 5m: 16,0%; ETH sit 15m: 8,3%;
BTC sit 15m: 3,4%). Contando todas como derrota, as taxas caem 1 a 9 p.p. (ETH sit 5m: 54,5% para
45,8%). Com o limiar de US$ 0,50 no ETH (escolha conservadora, ver o pré-registro), o ETH é o ativo
mais sensível: mesmo que um dia houvesse uma vantagem de ~55% aparente, ela só sobreviveria se não
dependesse de operações que terminam a poucos centavos da entrada.

## Leitura honesta

- **H-SEL: rejeitada na exploratória.** Seletividade extrema não aumenta o acerto; a pontuação
  usada, composta de features causais existentes, não tem vantagem nem sem filtro (47% a 49%).
- **H-META: sem aprovação, mas é a única pista.** O meta-rotulador das situações no 15m deu ~55% nos
  dois ativos, com IC que toca o equilíbrio e p = 0,27. Isso é **uma observação exploratória**, a ser
  tratada como hipótese para uma nova versão do pré-registro, avaliada só em meses não vistos
  (2027). Não muda nada no produto: a Leitura segue descritiva e nenhum sinal é publicado.
- **Potência:** o IC pela regra de blocos de 3 dias é largo (± 4 p.p. com n ~ 600); mesmo uma
  vantagem real de ~55% precisaria de mais operações e/ou de meses com menos dependência para ser
  confirmada. "Sem aprovação" aqui é "não demonstrado", não "demonstrado que não há".
- Os números de base abaixo de 50% já aparecem na exploratória de pullback/MTF; o custo de entrada
  2..10 s depois da decisão e a recusa por tolerância de ATR são a hipótese a checar antes de
  qualquer nova versão.

## Reprodução

Tabela completa de 20 testes, base sem filtro e calibração: log do job "consolidar" da run
48486773943 (`relatorio.md` e `familia.csv` nos artefatos do workflow, retenção de 30 dias).
