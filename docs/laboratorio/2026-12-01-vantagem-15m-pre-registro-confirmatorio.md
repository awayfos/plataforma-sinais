# Pré-registro confirmatório — Fase 6d (meses novos), versão 2

- **Histórico:** a versão 1 foi registrada no commit `a7b76e2` (2026-12-01 05:08 UTC). Esta versão 2 a
  **substitui inteiramente** depois da revisão independente do PR #22. Ela foi escrita no mesmo dia,
  antes de existir qualquer dado dos meses avaliados. A hora exata é a do commit que a contém (ver
  `git log`).
- **Por que mudou:** (1) a versão 1 foi registrada depois do fim de 2026-11; (2) os limiares não eram
  reproduzíveis com outro início de carga; (3) o código não estava preso a uma versão; (4) a potência
  declarada não considerava a regra completa de aprovação. Nenhuma mudança usa dados novos.
- **Meses avaliados:** **2026-12 a 2027-11 (12 meses)**. A decisão sai depois da publicação de 2027-11
  (a partir de ~2027-12-16).
- **2026-11 não entra.** Declaração formal: nenhum preço, rótulo ou feature de 2026-11 foi carregado
  ou inspecionado nesta fase. Todas as rodadas carregaram até 2026-10. A única exceção foi a sonda de
  2026-11-29, que só pediu o código HTTP de três arquivos diários de 2026-11-27, sem ler o conteúdo. Os
  arquivos mensais de 2026-11 nem tinham sido publicados. 2026-11 serve só de mês de
  calibração do primeiro mês avaliado e de **mês-canário** de reprodução (§3).
- **Leituras intermediárias** (com `fim` anterior a 2027-11) são só descritivas. **Nenhuma delas pode
  mudar a configuração, os meses, os critérios nem a data da decisão.**

## 1. Família (BH q = 0,025 sobre 3 testes)

| Teste | Ativo | Exp. | Config. | Nível | Ops/dia (descoberta) | Taxa (descoberta: rodada 1 / rodada 2) | Taxa (holdout já visto: rodada 1 / 2) |
|---|---|---|---|---|---|---|---|
| T1 | ETHUSDT | 15m | B | 5% | ~10,7 | 57,3% / 58,6% | 54,6% / 58,5% |
| T2 | ETHUSDT | 15m | B | 10% | ~19,7 | 56,4% / 57,4% | 55,0% / 55,1% |
| T3 | ETHUSDT | 30m | B | 2% | ~3,5 | 58,8% / 57,3% | 54,3% / 54,7% |

Rodada 1 = run 46542642746. Rodada 2 = run 46669846088, com o atraso estrito de metrics (§2).

**Regra de escolha (exata):** na família de 15m, linhas que sobreviveram ao BH na rodada 1, na
configuração mais simples sem perda significativa (B: C, C2 e R não superaram B nos pareados), com
n ≥ 4.000 e ≥ 90% dos meses acima do equilíbrio (B ETH 20%, 10% e 5%). Dessas ficam as duas de maior
Wilson inferior (5% e 10%). No 30m, a sobrevivente de B com maior taxa (B ETH 2%). BTC não entra porque
nenhuma linha B/C/C2/R de BTC sobreviveu no 15m. I não entra porque a regra escolhida muda a cada mês.

**q = 0,025 (Bonferroni entre duas famílias):** a emenda A da Fase 6b também testa ETH (e BTC) 15m/30m
em meses novos (2026-11..2027-01), com outro modelo e outra execução. Para qualquer decisão de produto
sobre ETH 15m/30m vale esta regra: esta família só aprova com q = 0,025, e a emenda A, pelo próprio
registro, com q = 0,05. Um resultado positivo numa família não aprova a outra.

## 2. Configuração congelada

- **Código:** a tag git **`fase-06d-congelada`**, criada no commit de merge do PR #22 em `main` (o
  coordenador cria a tag no merge). O workflow **"Vantagem 15m — confirmatória"**
  (`.github/workflows/vantagem-confirmatoria.yml`) recebe `ref` e **recusa** qualquer valor diferente de
  `fase-06d-congelada`. Ele faz checkout de `refs/tags/fase-06d-congelada` e instala as versões exatas
  do `backend/uv.lock` (`uv sync --frozen`: numpy 2.5.5, pandas 3.1.2, scikit-learn 1.9.1,
  scipy 1.18.1).
- **Modelo B:** HGB com os hiperparâmetros da Fase 6. Features `fs-2` + `fs-3` + janela. No `fs-3`, os
  metrics entram com **5 min + 1 s** de atraso estrito. Rótulo: alta/baixa no vencimento do slot contra a
  entrada em decisão + 2..10 s. O treino usa metade das decisões de cada slot no 15m e um quarto no 30m.
- **Walk-forward mensal:** para o mês M, treino = M − 7 … M − 2 e calibração = M − 1. Purga pelo
  vencimento real, embargo de 1 h.
- **Pontuação e limiar:** pontuação = |p − 0,5|. Limiar = quantil da pontuação em todas as decisões do
  mês de calibração: 0,95 (5%), 0,90 (10%) ou 0,98 (2%).
- **P1:** em cada slot, o primeiro minuto da janela com pontuação ≥ limiar. A janela vai de E − 15 a
  E − 6 no 15m e de E − 30 a E − 11 no 30m. COMPRA se p > 0,5. Entrada em decisão + 2..10 s, recusada se
  o preço andou mais de 0,5 × ATR14(1m); nesse caso a regra continua olhando os minutos seguintes. Uma
  operação por slot.
- **Liquidação:** vencimento da Exnova (corte de 5 min no 15m; 10 min no 30m, hipótese), preço de 1 s
  da Binance, empate devolve, payout 0,86 (p* = 53,76%).

## 3. Reprodução (canário que para a rodada)

- **Início de carga fixo: `--inicio 2026-01`.** A revisão mediu que os limiares **dependem do início
  da carga**. Os indicadores recursivos (EMA/RMA) e os blocos do snapshot mudam na 6ª–8ª casa decimal,
  e o HGB amplifica isso. Limiar de B ETH 15m 5% no modelo de 2026-11:

  | Início da carga | Limiar |
  |---|---|
  | 2024-11 | 0,152580 |
  | 2025-10 | 0,151802 |
  | 2026-01 | 0,150629 |

  Logo, nenhum aquecimento "longo o bastante" dá igualdade a 10⁻⁶. O que a garante é **usar sempre o
  mesmo início**. Os dados posteriores não mudam as linhas anteriores (testes de causalidade de `fs-2`
  e `fs-3`), então a rodada com `--fim 2027-11` reproduz o canário.
- **Valores registrados** (`backend/src/sinais/vantagem/protocolo.py`, `LIMIARES_REGISTRADOS`), do
  modelo de 2026-11 (treino 2026-04..09, calibração 2026-10). São idênticos bit a bit em três rodadas
  (46669846088, e as duas repetições com o lock na run 46726563986):

  | Teste | Limiar registrado |
  |---|---|
  | T1 (ETH 15m, 5%) | 0,15062910043843114 |
  | T2 (ETH 15m, 10%) | 0,12467596911801172 |
  | T3 (ETH 30m, 2%) | 0,22954276644966662 |

  Os valores da versão 1 (0,151937 / 0,128089 / 0,236137) vinham do código antigo (atraso não estrito)
  com início 2024-11 e **ficam revogados**.
- A rodada confirmatória recalcula esse modelo (`--congelar 2026-11 --verificar-limiares`) e **termina
  com erro** se algum limiar diferir mais de 10⁻⁶ do registrado. Os testes começam em 2026-12
  (`--testes-desde 2026-12`), então 2026-11 nunca é avaliado.

## 4. Critérios (§13.3 do projeto, nos 12 meses somados)

Uma linha passa se: n ≥ 300; Wilson inferior > 54,76% (p* + 1 p.p.); ≥ 70% dos meses com ≥ 10 operações
acima de p*; e sobrevive ao BH (q = 0,025).

**Potência simulada sob a regra completa** (`vantagem/protocolo.py::poder`; meses com número fixo de
operações, testes independentes):

| Taxa real suposta | 6 meses: T1 / T2 / T3 | 12 meses: T1 / T2 / T3 | 12 meses: ≥ 1 passa |
|---|---|---|---|
| Descoberta (57,3 / 56,4 / 58,8%) | 61% / 49% / 53% | **88% / 78% / 82%** | 99,6% |
| Holdout visto (54,6 / 55,0 / 54,3%) | 1,4% / 4,2% / 1,3% | 1,2% / 5,7% / 1,1% | 7,7% |
| Realista (55,5 / 55,0 / 55,5%) | 9% / 4,5% / 4,7% | 15% / 6% / 7% | 26% |
| 56,5 / 56 / 56,5% | 33% / 32% / 13% | 60% / 56% / 23% | 86% |

**Decisão (tomada antes de qualquer dado novo):**

- **12 meses em vez de 6.** É o que mais aumenta a potência sem mudar o critério.
- **Os 3 testes continuam.** Juntar T1 e T2 num teste só não ajuda: no teste único, T2 dá 78%, menos que
  "≥ 1 passa".
- **A regra de aprovação do projeto não muda.** Isso tem uma consequência declarada: **uma vantagem
  real de ~55% é praticamente inconfirmável com esta regra** (potência ≤ 15%). Só uma taxa real ≥ ~56,5%
  tem chance razoável.

## 5. Leituras secundárias obrigatórias (sem poder de decisão)

- Taxa pessimista com a faixa incerta de 5 USD (BTC; equivalente no ETH).
- Mesma operação liquidada com o índice 1m da Binance (`indexPriceKlines`) e com entrada em
  +30/+60/+120 s. Na descoberta isso custou 0,8–1,8 p.p. (índice) e 0,5–2,6 p.p. (atraso, 15m); ver
  o resultado, §9.2.
- **Cotações reais da Exnova:** a partir de 2026-12 são gravadas ao lado das da Binance (o gravador é
  de outra frente). Antes de qualquer lançamento público, a fração de operações que muda de lado com o
  preço da Exnova é analisada sobre as operações da confirmatória. Se a vantagem não sobreviver ao preço
  da corretora, nada é lançado, mesmo com a confirmatória aprovada.

## 6. Execução

Depois de ~2027-12-16, workflow **"Vantagem 15m — confirmatória"** em `main`, com `ref` =
`fase-06d-congelada` e `fim` = `2027-11`. Ele executa:

```
python -m sinais.vantagem.executar ativo --ativo ETHUSDT --inicio 2026-01 --fim 2027-11 \
  --novos-desde 2026-12 --testes-desde 2026-12 --holdout-desde 2026-08 \
  --congelar 2026-11 --verificar-limiares --saida saida-ETHUSDT
python -m sinais.vantagem.executar consolidar --entrada entradas/vantagem-ETHUSDT \
  --inicio 2026-01 --fim 2027-11 --novos-desde 2026-12 --testes-desde 2026-12 \
  --holdout-desde 2026-08 --saida relatorio
```

O relatório imprime a seção "CONFIRMATÓRIA em meses novos" com as 3 linhas, o BH e os critérios. Se
qualquer item mudar, a rodada deixa de ser confirmatória e precisa de outros meses novos.
