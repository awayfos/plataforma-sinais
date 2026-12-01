# Fase 6d — vantagem no 15m: resultado da descoberta

- **Data:** 2026-12-01. **Natureza: descoberta** (meses 2024-11..2026-10 já usados por fases anteriores).
  Nada aqui liga sinal; o resultado escolhe as configurações do pré-registro confirmatório em meses novos
  (`2026-12-01-vantagem-15m-pre-registro-confirmatorio.md`).
- **Pré-registro:** `2026-11-29-vantagem-15m-pre-registro.md` (commit `bf92c4e`) + emenda 1 (`0d7db33`,
  busca de indicadores, melhor célula, cartão) + emenda 2 (`68d2768`, faixa incerta de 5 USD), todos
  antes de qualquer rodada rotulada.
- **Rodadas:** fumaça sem taxas (run 46541394292, 9 meses); **rodada rotulada única** (workflow
  "Vantagem 15m", run 46542642746, commit `5c93d2d`; 39 min e 4,9–5,1 GB por ativo);
  reconsolidação só do relatório, sem treinar nada (run 46579365814, commit `791ac35`, ver §8).
- **Execução:** decisões nos fechamentos de minuto da janela do cliente (15m: E − 15 … E − 6 min;
  30m: E − 30 … E − 11), entrada em decisão + 2..10 s (hash), tolerância 0,5 × ATR(1m), vencimento da
  Exnova, preço de 1 s da Binance, **uma operação por slot e ativo**, payout 0,86 (equilíbrio 53,76%).
- **Testes:** 14 meses de descoberta (2025-06..2026-07, 426 dias) e 3 meses de holdout já visto
  (2026-08..10, reportados uma vez).

## 1. Resposta curta

1. **70% não existe nestes dados.** Nenhuma linha da família (nem dos diagnósticos) chega a 70%. O
   máximo no 15m é **61,4%** (P0, ETH, nível 1%, n = 443, Wilson 56,8%–65,8%, ~1 operação/dia), uma
   célula escolhida **depois** de ver o teste. No 30m, P0 BTC + ETH 1% dá 62,5% com n = 333 (0,8/dia) e
   P0 BTC 1% 65,6% com n = 160 (n pequeno demais para significar algo).
2. **Existe uma vantagem pequena e consistente no ETH 15m**, que sobrevive ao BH da família
   pré-registrada: ~55,5% com ~36 operações/dia, ~56,4% com ~20/dia, ~57,3% com ~11/dia e ~57,5% com
   ~5/dia (configuração B), com 86–100% dos meses acima do equilíbrio. **No holdout já visto ela cai para
   54,0–55,0%** (Wilson inferior abaixo do equilíbrio): o tamanho real provavelmente está entre 54% e 57%.
3. **BTC 15m não tem vantagem utilizável** (52–54,8% em toda a curva, nada sobrevive ao BH, exceto a busca
   de indicadores I com 56,3% e ~4/dia).
4. **Lucro depois do equilíbrio:** só no ETH. Valor esperado por operação de +3% a +7% na descoberta e de
   +0,4% a +2,2% no holdout já visto; com a **faixa incerta de 5 USD contada como perda**, a taxa do ETH
   cai ~1,3 p.p. (ex.: 57,28% → 55,97%) e o holdout fica em 51–53%, **abaixo do equilíbrio**.
5. **Derivativos (fs-3), meta-rotulagem, regime, recuo, radar e situações não acrescentaram nada
   mensurável** ao modelo de direção com `fs-2` (detalhes abaixo). A fonte da vantagem é a mesma das
   fases anteriores: **reversão de curto prazo no ETH** (a estratégia ingênua de momento acerta 47,4%;
   a busca de indicadores escolhe sempre RSI/Bollinger de reversão).

## 2. Curva acerto × cobertura (15m, configuração B, descoberta, P1)

"Nível" = fração das linhas de decisão do mês de calibração acima do limiar; ops/dia = realizadas no
teste (uma por slot). Wilson 95%. Faixa incerta = operações com |Δ preço| ≤ 5 USD (BTC) ou equivalente.

| Ativo | Nível | Ops/dia | n | Taxa | Wilson 95% | VE/op | Meses acima | BH | Taxa pessimista |
|---|---|---|---|---|---|---|---|---|---|
| ETH | 50% | 74,1 | 31.525 | 53,64% | 53,09–54,19% | −0,2% | 50% | diag. | 52,36% |
| ETH | 20% | 35,8 | 15.221 | 55,50% | 54,71–56,29% | +3,2% | 100% | **sim** | 54,12% |
| ETH | 10% | 19,7 | 8.393 | 56,38% | 55,32–57,44% | +4,9% | 93% | **sim** | 55,14% |
| ETH | 5% | 10,7 | 4.553 | 57,28% | 55,84–58,71% | +6,5% | 93% | **sim** | 55,97% |
| ETH | 2% | 4,7 | 2.019 | 57,50% | 55,34–59,64% | +7,0% | 86% | **sim** | 56,01% |
| ETH | 1% | 2,6 | 1.108 | 57,85% | 54,92–60,73% | +7,6% | 79% | diag. | 55,81% |
| BTC | 20% | 34,3 | 14.609 | 53,23% | 52,42–54,04% | −1,0% | 57% | não | 51,11% |
| BTC | 10% | 18,5 | 7.860 | 53,12% | 52,01–54,22% | −1,2% | 36% | não | 51,35% |
| BTC | 5% | 10,0 | 4.249 | 53,45% | 51,95–54,94% | −0,6% | 57% | não | 51,77% |
| BTC | 2% | 4,5 | 1.927 | 54,02% | 51,79–56,24% | +0,5% | 50% | não | 52,28% |
| BTC | 1% | 2,5 | 1.060 | 53,11% | 50,10–56,10% | −1,2% | 43% | diag. | 51,51% |
| BTC + ETH | 10% | 38,2 | 16.253 | 54,80% | 54,04–55,57% | +1,9% | 71% | diag. | 53,30% |
| BTC + ETH | 5% | 20,7 | 8.802 | 55,43% | 54,39–56,47% | +3,1% | 64% | diag. | 53,94% |

**Só o primeiro minuto da janela (P0, 15 min até o vencimento, diagnóstico):** ETH 20% 57,06%
(17,1/dia), 10% 57,67% (8,8/dia), 5% 58,69% (4,5/dia), 2% 59,09% (1,9/dia), 1% 61,40% (1,0/dia, n = 443);
BTC 54,4–55,9%. Para a mesma frequência, entrar no início da janela é melhor do que esperar: as decisões
mais tardias (5–14 min até o vencimento) acertam menos. Isso responde à pergunta de *quando* comprar:
**cedo** — mas P0 é diagnóstico e não passou por BH.

## 3. Família principal 15m (34 testes, BH q = 0,05)

Sobrevivem ao BH **todas as 16 linhas do ETH** (B, C, C2 e R nos níveis 20/10/5/2%) e as duas linhas de
I (BTC 56,27%, n = 1.706, 4,0/dia; ETH 55,77%, n = 2.668, 6,3/dia). Nenhuma linha de BTC em B, C, C2 ou R.
Pelo critério de candidata do pré-registro (§5) as três primeiras pela ordem do relatório são **B ETH 20%,
10% e 5%**. O critério do projeto para ligar (§13.3: Wilson inferior > 54,76%) é atendido na descoberta
por B ETH 20% (54,71% — por pouco não), 10% (55,32%), 5% (55,84%) e 2% (55,34%), mas **não** no holdout.

### Holdout já visto (2026-08..10, uma vez)

| Config | Nível | n | Taxa | Wilson 95% | Taxa pessimista |
|---|---|---|---|---|---|
| B ETH 15m | 20% | 3.614 | 53,96% | 52,33–55,58% | 51,42% |
| B ETH 15m | 10% | 2.156 | 54,96% | 52,86–57,05% | 52,27% |
| B ETH 15m | 5% | 1.254 | 54,55% | 51,78–57,28% | 52,23% |
| B ETH 15m | 1% | 301 | 59,80% | 54,17–65,18% | 56,81% |
| B BTC 15m | 5% | 872 | 56,42% | 53,11–59,68% | 53,03% |
| B ETH 30m | 5% | 781 | 54,55% | 51,04–58,01% | 53,14% |
| B ETH 30m | 2% | 385 | 54,29% | 49,29–59,19% | 53,25% |
| I BTC + ETH 30m | regra | 1.043 | 57,91% | 54,89–60,87% | 56,18% |

No holdout a faixa incerta sobe para 4–7% das operações (mercado mais calmo em 2026-08..10), e a taxa
pessimista fica abaixo do equilíbrio em quase todas as linhas.

## 4. 30m (secundário; família de 16, BH próprio)

Sobrevivem: **B ETH 5%** (56,38%, n = 3.388, 8,0/dia), **B ETH 2%** (58,82%, n = 1.576, 3,7/dia, 93% dos
meses) e **C BTC 2%** (57,50%, n = 1.586, 3,7/dia). Diagnósticos: I (busca de indicadores) ETH 58,93%
(n = 1.775, 4,2/dia) e BTC + ETH 57,16%; no holdout já visto I fica em 57,9% (n = 1.043). A faixa incerta
pesa menos no 30m (1–3%).

## 5. O que cada ideia acrescentou

| Ideia | Resultado |
|---|---|
| **Derivativos (fs-3):** funding, OI, long/short, taker do futuro, base, prêmio, livro ±1/2/5%, sessões | **Nada.** B × A pareado: diferenças de 0 a 0,6 p.p., p ≥ 0,06 em todos os níveis (15m e 30m). A taxa de A (só `fs-2`) é igual ou maior que a de B em vários níveis |
| **Meta-rotulagem (C)** com radar, situações e contexto | **Nada.** C × B pareado: igual ou pior (no 20% do 15m, C perde 0,9 p.p., p = 0,0006) |
| **Recuo na janela (C2)** k × ATR com prazo | **Nada.** Por candidato, a taxa é a mesma de C (ETH 10%: 55,89% × 55,76%) e o valor esperado por candidato é **menor** (pulos). O pareado C2 × C (+2 p.p., p ~ 10⁻⁴⁰) é um artefato: condiciona aos slots em que o recuo aconteceu, um fato posterior à entrada imediata. É o que a teoria prevê: num preço quase martingal, nenhuma regra de parada muda P(vencimento > entrada) |
| **Timing (minuto de entrada)** | O primeiro minuto da janela é o melhor (P0 > B na mesma frequência). Esperar dentro da janela custa acerto |
| **Regime (R)**, escolhido no treino | Igual a B (ETH 20%: 55,65% × 55,50%) com menos operações |
| **Busca de indicadores (I)**, aninhada | Taxa do procedimento (já com o custo da busca): 15m BTC 56,27% / ETH 55,77%; 30m ETH 58,93%. As regras escolhidas são **sempre de reversão** (RSI 7–21 em 1m/15m, Bollinger 20 no 15m), e mudam de mês a mês |
| **Radar (16 células, BH próprio)** | **Nenhuma** célula passa. R1–R7 ficam entre 47,4% e 53,3%; R6 (continuação) perde (47,4–49,0%); R8 não disparou nenhuma vez (amplitude de 60 min ≤ 3 ATR com rompimento é rara demais) |
| **Situações + meta (S1–S8, ativos e espelhos juntos)** | S7 56,1% (n = 817, 1,9/dia, p = 0,10); S1 52,8%; o resto ≤ 52,6%. A meta-rotulagem não melhora nenhuma |
| **Faixa incerta (5 USD)** | 2–4% das operações no 15m da descoberta, 4–7% no holdout; derruba a taxa em ~1,3–1,8 p.p. |

## 6. O que 70% exigiria

- Na curva, a taxa sobe ~1 p.p. a cada vez que a frequência cai à metade, e satura em 57–59% (ETH) abaixo
  de ~5 operações/dia. Extrapolar até 70% daria bem menos de uma operação por mês, com intervalo de
  confiança inútil.
- Para **mostrar** 70% contra o equilíbrio bastam ~60 operações; o problema não é a amostra, é que o
  fenômeno não aparece: das ~440 linhas do relatório (15m e 30m, descoberta e holdout, todas as ideias)
  a maior taxa é 65,6% (P0 BTC 30m 1%, n = 160 — n pequeno demais para significar algo); com n ≥ 300 o
  máximo é 62,5% (P0 BTC + ETH 30m 1%, n = 333). As linhas acima de 60% têm n < 500 e foram escolhidas
  depois de ver o teste.
- 70% em 15 min exigiria informação que o mercado ainda não tem no preço (fluxo privado, notícias
  antecipadas) ou uma diferença sistemática de preço entre a Binance e a Exnova. As fontes públicas
  testadas aqui (spot 1 s, futuros, funding, OI, long/short, livro) não trazem isso.

## 7. Recomendação

1. **Pré-registrar para meses novos** três configurações do ETH: B 15m 5%, B 15m 10% e B 30m 2%. O
   documento confirmatório v2 usa os meses 2026-12..2027-11. A potência sob a regra completa está no §4
   dele: 78–88% com as taxas da descoberta e ≤ 6% com as do holdout. É honesto esperar algo entre
   "confirma por pouco" e "não confirma".
2. Não vender sinais de BTC. Não prometer mais que ~55–57% em nenhum caso.
3. Se confirmar: o sinal deve sair **no primeiro minuto da janela** (E − 15 min) e o cartão mostra a
   faixa de preço e a taxa medida com n (exemplos abaixo, NÃO validados):
   - `COMPRAR · 15 min · faixa de preço de compra 1.868,27–1.869,13 · 57% de chance (n = 4553, IC 95% 55.8–58.7%) · vence 2026-07-31 18:45 UTC, compra até 2026-07-31 18:40 UTC`
   - `COMPRAR · 30 min · faixa de preço de compra 1.875,66–1.876,80 · 59% de chance (n = 1576, IC 95% 56.4–61.2%) · vence 2026-07-31 12:30 UTC, compra até 2026-07-31 12:20 UTC`

## 8. Desvios declarados

- **Reconsolidação do relatório** (run 46579365814): a soma de "não entrou" do recuo estava multiplicada
  (o valor por dobra era repetido em cada linha); o pareado B × P0 era degenerado (mesmo slot, mesma
  linha); e o pareado C2 × C é enviesado. O relatório foi refeito **a partir dos mesmos artefatos**, sem
  treinar nada e sem mudar nenhuma linha da família; acrescentou a tabela de valor esperado por candidato.
- **R8** não disparou; a família do radar tem 14 linhas com operação (as 2 de R8 contam como p = 1, sem
  efeito no BH, que não aprova nada).
- **Família 30m:** I é diagnóstico (o pré-registro declarou só B e C no 30m).
- **Candidatas do 15m:** o código pegou as três primeiras sobreviventes ao BH na ordem da tabela
  (B ETH 20/10/5%); o pré-registro confirmatório escolhe B ETH 5% e 10% (as de maior Wilson inferior) e
  B ETH 30m 2%, com a justificativa no próprio documento.
- O holdout já visto foi lido uma vez e não entrou em nenhuma escolha de configuração; ele **entra** na
  leitura de expectativa (seção 7), declaradamente.
- O livro de ofertas de 2026-10-08 está ausente na Binance (lacuna; as features ficam NaN nesse dia).
- Atrasos de publicação: arquivos mensais de futuros saem ~dia 15 do mês seguinte; metrics e bookDepth,
  no dia seguinte. Metrics usado com 5 min de atraso (o carimbo não diz se é início ou fim do período).

## 9. Revisão independente do PR #22 (2026-12-01)

A revisão não achou problema crítico nem vazamento. Veredito: a vantagem do ETH 15m existe na direção,
com preços da Binance, mas o tamanho provavelmente está exagerado (realista: ~54–56%). O maior risco é a
transferência para o preço da corretora. Mudanças e diagnósticos desta passada (**todos sem direito a
aprovação**):

### 9.1 Atraso estrito de metrics e sensibilidade entre rodadas

Os metrics passaram a entrar só depois de `create_time` + 5 min + 1 s (antes: ≤ 5 min, no limite). A
descoberta foi refeita com isso (run 46669846088). Mais nada mudou.

| Linha | Rodada 1 (46542642746) | Rodada 2 (46669846088) | Holdout visto: rodada 1 / 2 |
|---|---|---|---|
| B ETH 15m 20% | 55,50% (n = 15.221) | 55,42% (15.157) | 53,96% / 53,42% |
| B ETH 15m 10% | 56,38% (8.393) | 57,37% (8.396) | 54,96% / 55,10% |
| B ETH 15m 5% | 57,28% (4.553) | 58,57% (4.562) | 54,55% / 58,48% |
| B ETH 15m 2% | 57,50% (2.019) | 59,31% (2.020) | 55,94% / 58,06% |
| B ETH 30m 2% | 58,82% (1.576) | 57,29% (1.482) | 54,29% / 54,65% |
| C BTC 30m 2% (sobrevivia ao BH) | 57,50% | 54,98% (não sobrevive) | — |

**Leitura:** uma mudança mínima nas features move as taxas de 1 a 4 p.p. (no holdout, até 4 p.p. no
mesmo nível). Isso é ruído do próprio modelo (HGB retreinado, limiares por quantil), da mesma ordem da
vantagem. Os números de uma rodada só **não** medem o tamanho da vantagem com precisão de 1 p.p. A
direção é estável: ETH 15m B fica acima do equilíbrio nas duas rodadas, em todos os níveis de 2% a 20%,
na descoberta e no holdout visto, exceto o 20% do holdout. BTC continua sem vantagem; nada do radar
sobrevive ao BH.

### 9.2 Transferência para o preço da corretora (rodada 2, configuração B)

Mesmas operações, liquidadas de outros modos: spot 1m e índice 1m usam o fechamento de 1m na decisão e no
vencimento; nos atrasos, a entrada é no 1 s, sem tolerância.

| Linha | Conjunto | n | Oficial (1 s) | Spot 1m | **Índice 1m** | Lado muda (índice) | +30 s | +60 s | +120 s |
|---|---|---|---|---|---|---|---|---|---|
| ETH 15m 5% | descoberta | 4.562 | 58,57% | 58,42% | **57,62%** | 3,5% | 57,44% | 57,76% | 57,29% |
| ETH 15m 10% | descoberta | 8.396 | 57,37% | 57,52% | **56,58%** | 3,5% | 56,87% | 56,41% | 56,49% |
| ETH 30m 2% | descoberta | 1.482 | 57,29% | 57,22% | **56,52%** | 2,4% | 57,50% | 57,12% | 55,97% |
| ETH 15m 5% | holdout visto | 1.233 | 58,48% | 58,52% | **56,65%** | 4,3% | 57,79% | 56,52% | 55,86% |
| ETH 15m 10% | holdout visto | 2.129 | 55,10% | 55,31% | **53,75%** | 3,4% | 54,61% | 54,79% | 54,61% |
| ETH 30m 2% | holdout visto | 430 | 54,65% | 55,12% | 55,12% | 2,3% | 56,41% | 55,56% | 55,10% |
| BTC 15m 5% | descoberta | 4.449 | 54,26% | 54,22% | 53,93% | 3,4% | 53,35% | 53,51% | 53,24% |

- **Fonte de preço:** trocar o spot pelo índice da Binance (cesta de corretoras) custa **0,8 a 1,8 p.p.**
  no 15m (no 30m do holdout visto, nada),
  e 2–4% das operações mudam de lado. É um teto otimista do custo da Exnova, cuja cotação pode diferir
  mais. Por isso a confirmatória exige gravar a cotação real (§5 do pré-registro).
- **Atraso na entrada:** no 15m, +30 s custam 0,5–1,1 p.p. e +120 s custam 0,5–2,6 p.p. No 30m, +30 s
  não custam nada e +120 s custam 1,3 p.p. na descoberta. Um sinal de 15m que chega 1–2 min atrasado
  perde boa parte da margem sobre o equilíbrio.
- **Preço de reserva:** 0,00% das entradas e dos vencimentos usam o candle de reserva (o 1 s exato existe
  sempre nas operações avaliadas).

### 9.3 O que os p-valores significam

- O BH da §3 cobre **só os 34 testes desta fase**. O ETH 15m, o conjunto `fs-2` e os hiperparâmetros
  foram escolhidos nos **mesmos meses** em fases anteriores (6, 6b, 6c). Os p-valores são **condicionais
  a essas escolhas**, não uma descoberta independente. Só os meses novos dão evidência limpa.
- **Sobreposição com a emenda A da Fase 6b**, que testa ETH 15m/30m em 2026-11..2027-01 com outro
  modelo: a confirmatória desta fase usa BH a **q = 0,025** (Bonferroni entre as duas famílias). Nenhuma
  das duas aprova a outra.

### 9.4 Menores

- **Hora real dos registros:** pré-registro da descoberta `bf92c4e` em 2026-11-30 23:40 UTC; emendas
  `0d7db33` (23:42 UTC) e `68d2768` (23:45 UTC); rodada rotulada iniciada em 2026-12-01 00:08 UTC;
  pré-registro confirmatório v1 `a7b76e2` em 2026-12-01 05:08 UTC (substituído pela v2).
- **Arquivo das operações:** release
  [`fase-06d-dados`](https://github.com/awayfos/plataforma-sinais/releases/tag/fase-06d-dados), com as
  operações uma a uma, as tabelas de situações, `info.json` e o relatório da rodada 46542642746. As
  rodadas novas são acrescentadas pelo workflow de reconsolidação. Também contém o `uv.lock` usado.
- **Caminho de reconsolidação:** workflow "Vantagem 15m — reconsolidar e arquivar" (disparo manual com o
  id da rodada). Ele refaz só o relatório a partir dos artefatos e arquiva na release.
- **Regra de escolha das candidatas:** escrita por extenso no pré-registro confirmatório v2, §1.

## Apêndice — relatório completo (log da run 46579365814)

### Relatório gerado

#### Hipóteses e fonte

- **fonte:** data.binance.vision: spot 1m e 1 s; USD-M klines 1m, premiumIndexKlines 1m, fundingRate, metrics (5 min), bookDepth; 2024-11 a 2026-10
- **pré-registro:** docs/laboratorio/2026-11-29-vantagem-15m-pre-registro.md (+ emendas 1 e 2)
- **execução:** entrada decisão + 2..10 s (hash), tolerância 0,5 × ATR, vencimento da Exnova, preço de 1 s, uma operação por slot; payout 0.86
- **lacunas e cobertura:** [{"ativo": "BTCUSDT", "lacunas": ["BTCUSDT bookDepth 2026-10-08"], "colunas_fs2": 244, "colunas_fs3": 31, "cobertura_fs3": {"d_taxa_compra_fut_1": 1.0, "d_taxa_compra_fut_5": 1.0, "d_taxa_compra_fut_15": 1.0, "d_vol_fut_spot_15": 1.0, "d_base": 1.0, "d_base_var_15": 1.0, "d_base_z_60": 1.0, "d_ret_fut_menos_spot_5": 1.0, "d_premio": 0.999, "d_premio_med_60": 0.999, "d_premio_z_1440": 0.997, "d_premio_var_15": 0.999, "d_premio_var_60": 0.999, "d_funding_ultimo": 1.0, "d_min_ate_funding": 1.0, "d_oi_var_5": 1.0, "d_oi_var_15": 1.0, "d_oi_var_60": 1.0, "d_oi_z_1440": 0.999, "d_ls_top": 1.0, "d_ls_contas": 1.0, "d_taker_ls": 1.0, "d_ls_var_60": 1.0, "d_liq_5": 1.0, "d_livro_desb_1": 0.997, "d_livro_desb_2": 0.997, "d_livro_desb_5": 0.997, "d_livro_var_desb_1_15": 0.997, "cal_min_abertura_ny": 1.0, "cal_min_abertura_londres": 1.0, "cal_fim_de_semana": 1.0}, "eventos_situacoes": 80466}, {"ativo": "ETHUSDT", "lacunas": ["ETHUSDT bookDepth 2026-10-08"], "colunas_fs2": 244, "colunas_fs3": 31, "cobertura_fs3": {"d_taxa_compra_fut_1": 1.0, "d_taxa_compra_fut_5": 1.0, "d_taxa_compra_fut_15": 1.0, "d_vol_fut_spot_15": 1.0, "d_base": 1.0, "d_base_var_15": 1.0, "d_base_z_60": 1.0, "d_ret_fut_menos_spot_5": 1.0, "d_premio": 0.999, "d_premio_med_60": 0.999, "d_premio_z_1440": 0.997, "d_premio_var_15": 0.999, "d_premio_var_60": 0.999, "d_funding_ultimo": 1.0, "d_min_ate_funding": 1.0, "d_oi_var_5": 1.0, "d_oi_var_15": 1.0, "d_oi_var_60": 1.0, "d_oi_z_1440": 0.999, "d_ls_top": 1.0, "d_ls_contas": 1.0, "d_taker_ls": 1.0, "d_ls_var_60": 1.0, "d_liq_5": 1.0, "d_livro_desb_1": 0.997, "d_livro_desb_2": 0.997, "d_livro_desb_5": 0.997, "d_livro_var_desb_1_15": 0.997, "cal_min_abertura_ny": 1.0, "cal_min_abertura_londres": 1.0, "cal_fim_de_semana": 1.0}, "eventos_situacoes": 90195}]

#### 15m: família pré-registrada (descoberta, 426 dias de teste)

| Config | Ativo | Nível | Ops/dia | n | Taxa | Wilson 95% | VE/op | Meses acima | p | BH | Faixa incerta | Taxa pessimista |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B | BTCUSDT | 20% | 34.34 | 14609 | 53.23% | 52.42%–54.04% | -1.0% | 57.14% | 0.904 | não | 4.10% | 51.11% |
| B | ETHUSDT | 20% | 35.76 | 15221 | 55.50% | 54.71%–56.29% | 3.2% | 100.00% | 8.6e-06 | sim | 2.69% | 54.12% |
| B | BTCUSDT | 10% | 18.48 | 7860 | 53.12% | 52.01%–54.22% | -1.2% | 35.71% | 0.877 | não | 4.19% | 51.35% |
| B | ETHUSDT | 10% | 19.72 | 8393 | 56.38% | 55.32%–57.44% | 4.9% | 92.86% | 7.8e-07 | sim | 2.38% | 55.14% |
| B | BTCUSDT | 5% | 9.99 | 4249 | 53.45% | 51.95%–54.94% | -0.6% | 57.14% | 0.666 | não | 3.90% | 51.77% |
| B | ETHUSDT | 5% | 10.69 | 4553 | 57.28% | 55.84%–58.71% | 6.5% | 92.86% | 9.9e-07 | sim | 2.44% | 55.97% |
| B | BTCUSDT | 2% | 4.53 | 1927 | 54.02% | 51.79%–56.24% | 0.5% | 50.00% | 0.419 | não | 3.37% | 52.28% |
| B | ETHUSDT | 2% | 4.74 | 2019 | 57.50% | 55.34%–59.64% | 7.0% | 85.71% | 0.0004 | sim | 2.38% | 56.01% |
| C | BTCUSDT | 20% | 35.19 | 14979 | 52.46% | 51.66%–53.26% | -2.4% | 21.43% | 0.999 | não | 4.04% | 50.43% |
| C | ETHUSDT | 20% | 35.02 | 14906 | 54.96% | 54.16%–55.76% | 2.2% | 85.71% | 0.0018 | sim | 2.48% | 53.63% |
| C | BTCUSDT | 10% | 19.40 | 8260 | 53.29% | 52.22%–54.37% | -0.9% | 35.71% | 0.807 | não | 4.22% | 51.24% |
| C | ETHUSDT | 10% | 19.45 | 8280 | 55.76% | 54.69%–56.83% | 3.7% | 85.71% | 0.00014 | sim | 2.92% | 54.24% |
| C | BTCUSDT | 5% | 10.49 | 4464 | 54.82% | 53.35%–56.27% | 2.0% | 57.14% | 0.081 | não | 3.69% | 52.94% |
| C | ETHUSDT | 5% | 10.54 | 4487 | 56.23% | 54.77%–57.67% | 4.6% | 85.71% | 0.00048 | sim | 2.49% | 54.95% |
| C | BTCUSDT | 2% | 4.46 | 1901 | 53.81% | 51.57%–56.04% | 0.1% | 57.14% | 0.492 | não | 3.26% | 52.21% |
| C | ETHUSDT | 2% | 4.83 | 2054 | 57.55% | 55.40%–59.67% | 7.0% | 92.86% | 0.00031 | sim | 2.63% | 55.91% |
| C2 | BTCUSDT | 20% | 18.76 | 7986 | 51.65% | 50.56%–52.75% | -3.9% | 14.29% | 1.000 | não | 4.16% | 49.52% |
| C2 | ETHUSDT | 20% | 28.92 | 12307 | 54.85% | 53.97%–55.72% | 2.0% | 71.43% | 0.0081 | sim | 2.62% | 53.51% |
| C2 | BTCUSDT | 10% | 10.51 | 4475 | 53.32% | 51.85%–54.78% | -0.8% | 42.86% | 0.730 | não | 4.09% | 51.34% |
| C2 | ETHUSDT | 10% | 16.25 | 6917 | 55.89% | 54.72%–57.06% | 4.0% | 85.71% | 0.0002 | sim | 2.99% | 54.27% |
| C2 | BTCUSDT | 5% | 5.59 | 2382 | 54.20% | 52.19%–56.19% | 0.8% | 57.14% | 0.343 | não | 3.11% | 52.62% |
| C2 | ETHUSDT | 5% | 8.87 | 3774 | 56.31% | 54.72%–57.88% | 4.7% | 85.71% | 0.0009 | sim | 2.83% | 54.82% |
| C2 | BTCUSDT | 2% | 2.52 | 1073 | 53.12% | 50.13%–56.09% | -1.2% | 64.29% | 0.675 | não | 1.86% | 52.38% |
| C2 | ETHUSDT | 2% | 4.15 | 1767 | 57.61% | 55.29%–59.90% | 7.1% | 85.71% | 0.00062 | sim | 3.00% | 55.85% |
| I | BTCUSDT | regra | 4.01 | 1706 | 56.27% | 53.91%–58.61% | 4.7% | 64.29% | 0.020 | sim | 3.51% | 54.48% |
| I | ETHUSDT | regra | 6.27 | 2668 | 55.77% | 53.88%–57.65% | 3.7% | 64.29% | 0.020 | sim | 2.06% | 54.78% |
| R | BTCUSDT | 20% | 14.82 | 6303 | 52.99% | 51.76%–54.22% | -1.4% | 35.71% | 0.893 | não | 3.85% | 50.94% |
| R | ETHUSDT | 20% | 27.15 | 11555 | 55.65% | 54.74%–56.55% | 3.5% | 100.00% | 2.5e-05 | sim | 2.89% | 54.20% |
| R | BTCUSDT | 10% | 7.93 | 3375 | 52.95% | 51.26%–54.63% | -1.5% | 42.86% | 0.833 | não | 3.79% | 51.18% |
| R | ETHUSDT | 10% | 15.22 | 6481 | 56.69% | 55.48%–57.89% | 5.4% | 92.86% | 1.2e-06 | sim | 2.64% | 55.33% |
| R | BTCUSDT | 5% | 4.27 | 1818 | 53.74% | 51.44%–56.02% | -0.0% | 57.14% | 0.517 | não | 3.57% | 52.09% |
| R | ETHUSDT | 5% | 8.39 | 3571 | 57.04% | 55.41%–58.66% | 6.1% | 92.86% | 4.4e-05 | sim | 2.60% | 55.65% |
| R | BTCUSDT | 2% | 1.99 | 845 | 53.73% | 50.36%–57.07% | -0.1% | 42.86% | 0.522 | não | 2.96% | 52.25% |
| R | ETHUSDT | 2% | 3.76 | 1601 | 57.53% | 55.09%–59.93% | 7.0% | 78.57% | 0.0013 | sim | 2.74% | 55.71% |

**Candidatas (sobreviveram ao BH):** B ETHUSDT 20%, B ETHUSDT 10%, B ETHUSDT 5%

- Cartão (validado): `COMPRAR · 15 min · faixa de preço de compra 1.863,82–1.864,26 · 56% de chance (n = 15221, IC 95% 54.7–56.3%) · vence 2026-07-31 23:45 UTC, compra até 2026-07-31 23:40 UTC`
- Cartão (validado): `COMPRAR · 15 min · faixa de preço de compra 1.862,08–1.862,52 · 56% de chance (n = 8393, IC 95% 55.3–57.4%) · vence 2026-07-31 23:15 UTC, compra até 2026-07-31 23:10 UTC`
- Cartão (validado): `COMPRAR · 15 min · faixa de preço de compra 1.868,27–1.869,13 · 57% de chance (n = 4553, IC 95% 55.8–58.7%) · vence 2026-07-31 18:45 UTC, compra até 2026-07-31 18:40 UTC`

#### 15m: curva completa acerto × cobertura (inclui diagnósticos)

| Config | Ativo | Nível | Ops/dia | n | Taxa | Wilson 95% | VE/op | Meses acima | p | BH | Faixa incerta | Taxa pessimista |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | BTC+ETH | 50% | 143.76 | 61191 | 53.12% | 52.72%–53.52% | -1.2% | 28.57% | 0.999 | não | 3.18% | 51.55% |
| A | BTCUSDT | 50% | 71.28 | 30348 | 52.63% | 52.06%–53.19% | -2.1% | 21.43% | 1.000 | não | 3.85% | 50.71% |
| A | ETHUSDT | 50% | 72.48 | 30843 | 53.61% | 53.05%–54.16% | -0.3% | 35.71% | 0.711 | não | 2.52% | 52.38% |
| A | BTC+ETH | 20% | 67.90 | 28900 | 54.71% | 54.13%–55.28% | 1.8% | 78.57% | 0.00064 | não | 3.36% | 53.02% |
| A | BTCUSDT | 20% | 32.91 | 14005 | 53.45% | 52.62%–54.27% | -0.6% | 35.71% | 0.778 | não | 4.17% | 51.39% |
| A | ETHUSDT | 20% | 34.99 | 14895 | 55.90% | 55.10%–56.69% | 4.0% | 100.00% | 8.8e-08 | não | 2.60% | 54.54% |
| A | BTC+ETH | 10% | 37.04 | 15765 | 55.85% | 55.08%–56.63% | 3.9% | 92.86% | 7.3e-08 | não | 3.11% | 54.27% |
| A | BTCUSDT | 10% | 17.71 | 7537 | 54.25% | 53.13%–55.37% | 0.9% | 57.14% | 0.201 | não | 3.94% | 52.33% |
| A | ETHUSDT | 10% | 19.33 | 8228 | 57.32% | 56.24%–58.38% | 6.6% | 100.00% | 5e-11 | não | 2.34% | 56.05% |
| A | BTC+ETH | 5% | 19.82 | 8438 | 55.50% | 54.44%–56.56% | 3.2% | 85.71% | 0.00071 | não | 3.13% | 53.98% |
| A | BTCUSDT | 5% | 9.42 | 4010 | 54.51% | 52.97%–56.05% | 1.4% | 50.00% | 0.174 | não | 3.84% | 52.64% |
| A | ETHUSDT | 5% | 10.40 | 4428 | 56.39% | 54.93%–57.85% | 4.9% | 85.71% | 0.00024 | não | 2.48% | 55.19% |
| A | BTC+ETH | 2% | 8.60 | 3658 | 55.22% | 53.61%–56.83% | 2.7% | 64.29% | 0.040 | não | 2.98% | 53.74% |
| A | BTCUSDT | 2% | 3.90 | 1660 | 52.95% | 50.55%–55.34% | -1.5% | 35.71% | 0.754 | não | 3.49% | 51.54% |
| A | ETHUSDT | 2% | 4.70 | 1998 | 57.11% | 54.93%–59.26% | 6.2% | 78.57% | 0.0014 | não | 2.55% | 55.57% |
| A | BTC+ETH | 1% | 4.46 | 1899 | 56.82% | 54.58%–59.03% | 5.7% | 71.43% | 0.004 | não | 3.31% | 55.10% |
| A | BTCUSDT | 1% | 2.03 | 862 | 54.18% | 50.84%–57.48% | 0.8% | 64.29% | 0.418 | não | 4.05% | 52.08% |
| A | ETHUSDT | 1% | 2.44 | 1037 | 59.02% | 56.00%–61.97% | 9.8% | 78.57% | 0.00037 | não | 2.70% | 57.61% |
| B | BTC+ETH | 50% | 146.98 | 62567 | 52.91% | 52.52%–53.30% | -1.6% | 28.57% | 1.000 | não | 3.28% | 51.28% |
| B | BTCUSDT | 50% | 72.92 | 31042 | 52.17% | 51.61%–52.72% | -3.0% | 7.14% | 1.000 | não | 4.01% | 50.19% |
| B | ETHUSDT | 50% | 74.06 | 31525 | 53.64% | 53.09%–54.19% | -0.2% | 50.00% | 0.668 | não | 2.56% | 52.36% |
| B | BTC+ETH | 20% | 70.10 | 29830 | 54.39% | 53.82%–54.95% | 1.2% | 64.29% | 0.015 | não | 3.38% | 52.65% |
| B | BTCUSDT | 20% | 34.34 | 14609 | 53.23% | 52.42%–54.04% | -1.0% | 57.14% | 0.904 | não | 4.10% | 51.11% |
| B | ETHUSDT | 20% | 35.76 | 15221 | 55.50% | 54.71%–56.29% | 3.2% | 100.00% | 8.6e-06 | não | 2.69% | 54.12% |
| B | BTC+ETH | 10% | 38.20 | 16253 | 54.80% | 54.04%–55.57% | 1.9% | 71.43% | 0.004 | não | 3.26% | 53.30% |
| B | BTCUSDT | 10% | 18.48 | 7860 | 53.12% | 52.01%–54.22% | -1.2% | 35.71% | 0.877 | não | 4.19% | 51.35% |
| B | ETHUSDT | 10% | 19.72 | 8393 | 56.38% | 55.32%–57.44% | 4.9% | 92.86% | 7.8e-07 | não | 2.38% | 55.14% |
| B | BTC+ETH | 5% | 20.68 | 8802 | 55.43% | 54.39%–56.47% | 3.1% | 64.29% | 0.00088 | não | 3.14% | 53.94% |
| B | BTCUSDT | 5% | 9.99 | 4249 | 53.45% | 51.95%–54.94% | -0.6% | 57.14% | 0.666 | não | 3.90% | 51.77% |
| B | ETHUSDT | 5% | 10.69 | 4553 | 57.28% | 55.84%–58.71% | 6.5% | 92.86% | 9.9e-07 | não | 2.44% | 55.97% |
| B | BTC+ETH | 2% | 9.27 | 3946 | 55.80% | 54.25%–57.35% | 3.8% | 78.57% | 0.0053 | não | 2.86% | 54.19% |
| B | BTCUSDT | 2% | 4.53 | 1927 | 54.02% | 51.79%–56.24% | 0.5% | 50.00% | 0.419 | não | 3.37% | 52.28% |
| B | ETHUSDT | 2% | 4.74 | 2019 | 57.50% | 55.34%–59.64% | 7.0% | 85.71% | 0.0004 | não | 2.38% | 56.01% |
| B | BTC+ETH | 1% | 5.10 | 2168 | 55.54% | 53.44%–57.62% | 3.3% | 71.43% | 0.051 | não | 2.53% | 53.70% |
| B | BTCUSDT | 1% | 2.49 | 1060 | 53.11% | 50.10%–56.10% | -1.2% | 42.86% | 0.676 | não | 2.54% | 51.51% |
| B | ETHUSDT | 1% | 2.61 | 1108 | 57.85% | 54.92%–60.73% | 7.6% | 78.57% | 0.0034 | não | 2.52% | 55.81% |
| C | BTC+ETH | 50% | 137.64 | 58597 | 52.81% | 52.41%–53.22% | -1.8% | 28.57% | 1.000 | não | 3.14% | 51.17% |
| C | BTCUSDT | 50% | 68.21 | 29044 | 51.99% | 51.42%–52.56% | -3.3% | 7.14% | 1.000 | não | 3.70% | 50.09% |
| C | ETHUSDT | 50% | 69.43 | 29553 | 53.62% | 53.05%–54.19% | -0.3% | 50.00% | 0.689 | não | 2.60% | 52.23% |
| C | BTC+ETH | 20% | 70.21 | 29885 | 53.71% | 53.14%–54.27% | -0.1% | 42.86% | 0.581 | não | 3.26% | 52.03% |
| C | BTCUSDT | 20% | 35.19 | 14979 | 52.46% | 51.66%–53.26% | -2.4% | 21.43% | 0.999 | não | 4.04% | 50.43% |
| C | ETHUSDT | 20% | 35.02 | 14906 | 54.96% | 54.16%–55.76% | 2.2% | 85.71% | 0.0018 | não | 2.48% | 53.63% |
| C | BTC+ETH | 10% | 38.85 | 16540 | 54.53% | 53.77%–55.29% | 1.4% | 57.14% | 0.025 | não | 3.57% | 52.74% |
| C | BTCUSDT | 10% | 19.40 | 8260 | 53.29% | 52.22%–54.37% | -0.9% | 35.71% | 0.807 | não | 4.22% | 51.24% |
| C | ETHUSDT | 10% | 19.45 | 8280 | 55.76% | 54.69%–56.83% | 3.7% | 85.71% | 0.00014 | não | 2.92% | 54.24% |
| C | BTC+ETH | 5% | 21.03 | 8951 | 55.52% | 54.49%–56.55% | 3.3% | 71.43% | 0.00043 | não | 3.09% | 53.95% |
| C | BTCUSDT | 5% | 10.49 | 4464 | 54.82% | 53.35%–56.27% | 2.0% | 57.14% | 0.081 | não | 3.69% | 52.94% |
| C | ETHUSDT | 5% | 10.54 | 4487 | 56.23% | 54.77%–57.67% | 4.6% | 85.71% | 0.00048 | não | 2.49% | 54.95% |
| C | BTC+ETH | 2% | 9.29 | 3955 | 55.75% | 54.20%–57.29% | 3.7% | 71.43% | 0.0063 | não | 2.93% | 54.13% |
| C | BTCUSDT | 2% | 4.46 | 1901 | 53.81% | 51.57%–56.04% | 0.1% | 57.14% | 0.492 | não | 3.26% | 52.21% |
| C | ETHUSDT | 2% | 4.83 | 2054 | 57.55% | 55.40%–59.67% | 7.0% | 92.86% | 0.00031 | não | 2.63% | 55.91% |
| C | BTC+ETH | 1% | 4.86 | 2069 | 55.05% | 52.90%–57.18% | 2.4% | 71.43% | 0.125 | não | 3.19% | 53.43% |
| C | BTCUSDT | 1% | 2.34 | 997 | 53.36% | 50.26%–56.44% | -0.7% | 57.14% | 0.613 | não | 3.41% | 51.60% |
| C | ETHUSDT | 1% | 2.52 | 1072 | 56.62% | 53.64%–59.56% | 5.3% | 85.71% | 0.032 | não | 2.98% | 55.12% |
| C2 | BTC+ETH | 50% | 92.72 | 39463 | 52.73% | 52.23%–53.22% | -1.9% | 21.43% | 1.000 | não | 2.84% | 51.28% |
| C2 | BTCUSDT | 50% | 36.04 | 15346 | 51.14% | 50.35%–51.93% | -4.9% | 21.43% | 1.000 | não | 3.47% | 49.44% |
| C2 | ETHUSDT | 50% | 56.68 | 24117 | 53.73% | 53.10%–54.36% | -0.1% | 42.86% | 0.539 | não | 2.44% | 52.45% |
| C2 | BTC+ETH | 20% | 47.68 | 20293 | 53.59% | 52.90%–54.28% | -0.3% | 42.86% | 0.693 | não | 3.22% | 51.94% |
| C2 | BTCUSDT | 20% | 18.76 | 7986 | 51.65% | 50.56%–52.75% | -3.9% | 14.29% | 1.000 | não | 4.16% | 49.52% |
| C2 | ETHUSDT | 20% | 28.92 | 12307 | 54.85% | 53.97%–55.72% | 2.0% | 71.43% | 0.0081 | não | 2.62% | 53.51% |
| C2 | BTC+ETH | 10% | 26.76 | 11392 | 54.88% | 53.97%–55.79% | 2.1% | 71.43% | 0.0086 | não | 3.42% | 53.12% |
| C2 | BTCUSDT | 10% | 10.51 | 4475 | 53.32% | 51.85%–54.78% | -0.8% | 42.86% | 0.730 | não | 4.09% | 51.34% |
| C2 | ETHUSDT | 10% | 16.25 | 6917 | 55.89% | 54.72%–57.06% | 4.0% | 85.71% | 0.0002 | não | 2.99% | 54.27% |
| C2 | BTC+ETH | 5% | 14.46 | 6156 | 55.49% | 54.25%–56.73% | 3.2% | 78.57% | 0.0034 | não | 2.94% | 53.97% |
| C2 | BTCUSDT | 5% | 5.59 | 2382 | 54.20% | 52.19%–56.19% | 0.8% | 57.14% | 0.343 | não | 3.11% | 52.62% |
| C2 | ETHUSDT | 5% | 8.87 | 3774 | 56.31% | 54.72%–57.88% | 4.7% | 85.71% | 0.0009 | não | 2.83% | 54.82% |
| C2 | BTC+ETH | 2% | 6.67 | 2840 | 55.92% | 54.08%–57.73% | 4.0% | 64.29% | 0.011 | não | 2.57% | 54.54% |
| C2 | BTCUSDT | 2% | 2.52 | 1073 | 53.12% | 50.13%–56.09% | -1.2% | 64.29% | 0.675 | não | 1.86% | 52.38% |
| C2 | ETHUSDT | 2% | 4.15 | 1767 | 57.61% | 55.29%–59.90% | 7.1% | 85.71% | 0.00062 | não | 3.00% | 55.85% |
| C2 | BTC+ETH | 1% | 3.53 | 1501 | 55.03% | 52.50%–57.53% | 2.4% | 57.14% | 0.169 | não | 2.99% | 53.56% |
| C2 | BTCUSDT | 1% | 1.38 | 588 | 52.89% | 48.85%–56.89% | -1.6% | 57.14% | 0.680 | não | 2.55% | 51.70% |
| C2 | ETHUSDT | 1% | 2.15 | 913 | 56.41% | 53.17%–59.59% | 4.9% | 71.43% | 0.058 | não | 3.28% | 54.75% |
| I | BTC+ETH | regra | 10.27 | 4374 | 55.97% | 54.49%–57.43% | 4.1% | 71.43% | 0.0018 | não | 2.63% | 54.66% |
| I | BTCUSDT | regra | 4.01 | 1706 | 56.27% | 53.91%–58.61% | 4.7% | 64.29% | 0.020 | não | 3.51% | 54.48% |
| I | ETHUSDT | regra | 6.27 | 2668 | 55.77% | 53.88%–57.65% | 3.7% | 64.29% | 0.020 | não | 2.06% | 54.78% |
| P0 | BTC+ETH | 50% | 81.85 | 34843 | 54.08% | 53.56%–54.60% | 0.6% | 50.00% | 0.119 | não | 2.74% | 52.63% |
| P0 | BTCUSDT | 50% | 40.24 | 17131 | 53.34% | 52.59%–54.08% | -0.8% | 50.00% | 0.871 | não | 3.41% | 51.58% |
| P0 | ETHUSDT | 50% | 41.61 | 17712 | 54.80% | 54.07%–55.53% | 1.9% | 78.57% | 0.0029 | não | 2.10% | 53.64% |
| P0 | BTC+ETH | 20% | 33.59 | 14298 | 55.84% | 55.02%–56.65% | 3.9% | 78.57% | 3.2e-07 | não | 2.73% | 54.41% |
| P0 | BTCUSDT | 20% | 16.50 | 7018 | 54.57% | 53.41%–55.74% | 1.5% | 71.43% | 0.088 | não | 3.47% | 52.80% |
| P0 | ETHUSDT | 20% | 17.10 | 7280 | 57.06% | 55.92%–58.19% | 6.1% | 85.71% | 8.4e-09 | não | 2.00% | 55.97% |
| P0 | BTC+ETH | 10% | 17.34 | 7379 | 56.17% | 55.04%–57.30% | 4.5% | 85.71% | 1.7e-05 | não | 2.75% | 54.82% |
| P0 | BTCUSDT | 10% | 8.56 | 3642 | 54.64% | 53.02%–56.25% | 1.6% | 64.29% | 0.148 | não | 3.70% | 53.07% |
| P0 | ETHUSDT | 10% | 8.78 | 3737 | 57.67% | 56.08%–59.24% | 7.3% | 85.71% | 8.7e-07 | não | 1.82% | 56.52% |
| P0 | BTC+ETH | 5% | 8.97 | 3818 | 56.52% | 54.94%–58.09% | 5.1% | 78.57% | 0.00033 | não | 2.75% | 55.09% |
| P0 | BTCUSDT | 5% | 4.49 | 1908 | 54.35% | 52.11%–56.57% | 1.1% | 57.14% | 0.312 | não | 3.40% | 52.85% |
| P0 | ETHUSDT | 5% | 4.49 | 1910 | 58.69% | 56.47%–60.88% | 9.2% | 92.86% | 8.2e-06 | não | 2.09% | 57.32% |
| P0 | BTC+ETH | 2% | 3.93 | 1670 | 56.41% | 54.02%–58.77% | 4.9% | 92.86% | 0.016 | não | 2.57% | 54.99% |
| P0 | BTCUSDT | 2% | 2.01 | 856 | 53.86% | 50.51%–57.17% | 0.2% | 42.86% | 0.493 | não | 3.03% | 52.45% |
| P0 | ETHUSDT | 2% | 1.91 | 814 | 59.09% | 55.68%–62.42% | 9.9% | 85.71% | 0.0013 | não | 2.09% | 57.67% |
| P0 | BTC+ETH | 1% | 2.11 | 896 | 58.59% | 55.34%–61.78% | 9.0% | 92.86% | 0.002 | não | 1.89% | 57.24% |
| P0 | BTCUSDT | 1% | 1.07 | 453 | 55.85% | 51.25%–60.35% | 3.9% | 69.23% | 0.200 | não | 1.98% | 54.63% |
| P0 | ETHUSDT | 1% | 1.04 | 443 | 61.40% | 56.79%–65.82% | 14.2% | 85.71% | 0.00071 | não | 1.80% | 59.91% |
| R | BTC+ETH | 50% | 86.51 | 36822 | 53.19% | 52.68%–53.69% | -1.1% | 42.86% | 0.987 | não | 3.15% | 51.60% |
| R | BTCUSDT | 50% | 31.79 | 13531 | 51.86% | 51.02%–52.70% | -3.5% | 14.29% | 1.000 | não | 4.11% | 49.78% |
| R | ETHUSDT | 50% | 54.72 | 23291 | 53.96% | 53.32%–54.60% | 0.4% | 50.00% | 0.280 | não | 2.60% | 52.65% |
| R | BTC+ETH | 20% | 41.97 | 17858 | 54.71% | 53.98%–55.44% | 1.8% | 57.14% | 0.0057 | não | 3.23% | 53.05% |
| R | BTCUSDT | 20% | 14.82 | 6303 | 52.99% | 51.76%–54.22% | -1.4% | 35.71% | 0.893 | não | 3.85% | 50.94% |
| R | ETHUSDT | 20% | 27.15 | 11555 | 55.65% | 54.74%–56.55% | 3.5% | 100.00% | 2.5e-05 | não | 2.89% | 54.20% |
| R | BTC+ETH | 10% | 23.16 | 9856 | 55.41% | 54.42%–56.39% | 3.1% | 78.57% | 0.00054 | não | 3.03% | 53.91% |
| R | BTCUSDT | 10% | 7.93 | 3375 | 52.95% | 51.26%–54.63% | -1.5% | 42.86% | 0.833 | não | 3.79% | 51.18% |
| R | ETHUSDT | 10% | 15.22 | 6481 | 56.69% | 55.48%–57.89% | 5.4% | 92.86% | 1.2e-06 | não | 2.64% | 55.33% |
| R | BTC+ETH | 5% | 12.66 | 5389 | 55.93% | 54.60%–57.25% | 4.0% | 71.43% | 0.00074 | não | 2.93% | 54.45% |
| R | BTCUSDT | 5% | 4.27 | 1818 | 53.74% | 51.44%–56.02% | -0.0% | 57.14% | 0.517 | não | 3.57% | 52.09% |
| R | ETHUSDT | 5% | 8.39 | 3571 | 57.04% | 55.41%–58.66% | 6.1% | 92.86% | 4.4e-05 | não | 2.60% | 55.65% |
| R | BTC+ETH | 2% | 5.75 | 2446 | 56.21% | 54.24%–58.17% | 4.6% | 85.71% | 0.0079 | não | 2.82% | 54.51% |
| R | BTCUSDT | 2% | 1.99 | 845 | 53.73% | 50.36%–57.07% | -0.1% | 42.86% | 0.522 | não | 2.96% | 52.25% |
| R | ETHUSDT | 2% | 3.76 | 1601 | 57.53% | 55.09%–59.93% | 7.0% | 78.57% | 0.0013 | não | 2.74% | 55.71% |
| R | BTC+ETH | 1% | 3.16 | 1344 | 55.65% | 52.99%–58.29% | 3.5% | 78.57% | 0.086 | não | 2.82% | 53.49% |
| R | BTCUSDT | 1% | 1.08 | 457 | 53.61% | 49.03%–58.13% | -0.3% | 57.14% | 0.545 | não | 2.40% | 51.97% |
| R | ETHUSDT | 1% | 2.09 | 887 | 56.71% | 53.43%–59.93% | 5.5% | 64.29% | 0.042 | não | 3.03% | 54.27% |
| momento | BTC+ETH | todos | 162.35 | 69109 | 47.35% | 46.98%–47.72% | -11.9% | 0.00% | 1.000 | não | 2.75% | 45.96% |
| momento | BTCUSDT | todos | 79.63 | 33904 | 47.93% | 47.39%–48.46% | -10.9% | 0.00% | 1.000 | não | 3.32% | 46.23% |
| momento | ETHUSDT | todos | 82.72 | 35205 | 46.80% | 46.28%–47.32% | -12.9% | 0.00% | 1.000 | não | 2.20% | 45.69% |

#### 15m: comparações pareadas (mesmo ativo e slot; McNemar exato)

| Comparação | Nível | Slots comuns | Taxa 1 | Taxa 2 | Só 1 ganhou | Só 2 ganhou | p |
|---|---|---|---|---|---|---|---|
| recuo (C2) vs imediata (C) | 50% | 39257 | 52.66% | 50.77% | 974 | 231 | 7.6e-109 |
| recuo (C2) vs imediata (C) | 20% | 20068 | 53.58% | 51.44% | 528 | 98 | 3.6e-72 |
| recuo (C2) vs imediata (C) | 10% | 11231 | 54.91% | 52.59% | 320 | 59 | 1.7e-44 |
| recuo (C2) vs imediata (C) | 5% | 6066 | 55.44% | 53.30% | 168 | 38 | 1.1e-20 |
| C vs B | 50% | 47364 | 52.54% | 52.58% | 2606 | 2626 | 0.793 |
| C vs B | 20% | 16452 | 52.71% | 53.57% | 775 | 917 | 0.0006 |
| C vs B | 10% | 7495 | 53.05% | 53.73% | 341 | 392 | 0.065 |
| C vs B | 5% | 3407 | 53.45% | 53.36% | 192 | 189 | 0.918 |
| B vs A (fs-3) | 50% | 50541 | 52.67% | 52.85% | 4020 | 4110 | 0.324 |
| B vs A (fs-3) | 20% | 18171 | 53.39% | 53.70% | 851 | 907 | 0.190 |
| B vs A (fs-3) | 10% | 8786 | 53.56% | 54.15% | 330 | 382 | 0.056 |
| B vs A (fs-3) | 5% | 4227 | 53.21% | 53.21% | 174 | 174 | 1.000 |

Atenção: o pareado C2 × C condiciona aos slots em que o recuo aconteceu (um fato posterior à entrada imediata) e favorece C2 por construção. A comparação justa é a de valor esperado por candidato, abaixo.

| Ativo | Nível | C: operações | C: taxa | C: VE/op | C2: operações | C2: não entrou | C2: taxa | C2: VE por candidato |
|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 50% | 29056 | 51.99% | -3.3% | 15353 | 14091 | 51.14% | -2.5% |
| BTCUSDT | 20% | 14991 | 52.46% | -2.4% | 7990 | 7415 | 51.65% | -2.0% |
| BTCUSDT | 10% | 8265 | 53.29% | -0.9% | 4478 | 4079 | 53.32% | -0.4% |
| BTCUSDT | 5% | 4467 | 54.82% | 2.0% | 2383 | 2237 | 54.20% | 0.4% |
| BTCUSDT | 2% | 1902 | 53.81% | 0.1% | 1073 | 910 | 53.12% | -0.6% |
| BTCUSDT | 1% | 998 | 53.36% | -0.7% | 588 | 458 | 52.89% | -0.9% |
| ETHUSDT | 50% | 29579 | 53.62% | -0.3% | 24146 | 5782 | 53.73% | -0.0% |
| ETHUSDT | 20% | 14920 | 54.96% | 2.2% | 12322 | 3003 | 54.85% | 1.6% |
| ETHUSDT | 10% | 8285 | 55.76% | 3.7% | 6923 | 1637 | 55.89% | 3.2% |
| ETHUSDT | 5% | 4491 | 56.23% | 4.6% | 3778 | 871 | 56.31% | 3.8% |
| ETHUSDT | 2% | 2057 | 57.55% | 7.0% | 1769 | 404 | 57.61% | 5.8% |
| ETHUSDT | 1% | 1074 | 56.62% | 5.3% | 915 | 232 | 56.41% | 3.9% |

#### Radar dos últimos 15 minutos — tabela condicional (BH sobre 16)

| Config | Ativo | Nível | Ops/dia | n | Taxa | Wilson 95% | VE/op | Meses acima | p | BH | Faixa incerta | Taxa pessimista |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| radar_R1 | BTCUSDT | celula | 81.30 | 34607 | 51.09% | 50.56%–51.61% | -5.0% | 0.00% | 1.000 | não | 4.36% | 48.99% |
| radar_R1 | ETHUSDT | celula | 76.17 | 32415 | 52.29% | 51.75%–52.83% | -2.7% | 0.00% | 1.000 | não | 2.89% | 50.90% |
| radar_R2 | BTCUSDT | celula | 30.47 | 12963 | 51.52% | 50.66%–52.38% | -4.2% | 14.29% | 1.000 | não | 4.67% | 49.28% |
| radar_R2 | ETHUSDT | celula | 28.48 | 12124 | 51.60% | 50.71%–52.49% | -4.0% | 14.29% | 1.000 | não | 3.11% | 50.21% |
| radar_R3 | BTCUSDT | celula | 60.89 | 25919 | 50.59% | 49.98%–51.20% | -5.9% | 0.00% | 1.000 | não | 3.81% | 48.75% |
| radar_R3 | ETHUSDT | celula | 63.86 | 27180 | 50.97% | 50.38%–51.57% | -5.2% | 7.14% | 1.000 | não | 2.73% | 49.70% |
| radar_R4 | BTCUSDT | celula | 6.08 | 2589 | 52.30% | 50.37%–54.22% | -2.7% | 28.57% | 0.935 | não | 4.17% | 50.42% |
| radar_R4 | ETHUSDT | celula | 6.19 | 2636 | 53.26% | 51.35%–55.16% | -0.9% | 50.00% | 0.704 | não | 2.69% | 51.91% |
| radar_R5 | BTCUSDT | celula | 44.74 | 19041 | 50.26% | 49.55%–50.97% | -6.5% | 0.00% | 1.000 | não | 3.79% | 48.45% |
| radar_R5 | ETHUSDT | celula | 44.58 | 18973 | 50.61% | 49.90%–51.33% | -5.9% | 7.14% | 1.000 | não | 2.54% | 49.30% |
| radar_R6 | BTCUSDT | celula | 60.16 | 25606 | 49.02% | 48.40%–49.63% | -8.8% | 0.00% | 1.000 | não | 4.81% | 46.54% |
| radar_R6 | ETHUSDT | celula | 50.64 | 21544 | 47.44% | 46.77%–48.10% | -11.8% | 0.00% | 1.000 | não | 3.23% | 45.83% |
| radar_R7 | BTCUSDT | celula | 21.43 | 9108 | 50.04% | 49.02%–51.07% | -6.9% | 0.00% | 1.000 | não | 5.74% | 47.34% |
| radar_R7 | ETHUSDT | celula | 17.83 | 7589 | 51.32% | 50.20%–52.45% | -4.5% | 7.14% | 1.000 | não | 3.24% | 49.79% |

BTC + ETH somados (diagnóstico):

| Config | Ativo | Nível | Ops/dia | n | Taxa | Wilson 95% | VE/op | Meses acima | p | BH | Faixa incerta | Taxa pessimista |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| radar_R1 | BTC+ETH | celula | 157.46 | 67022 | 51.67% | 51.29%–52.05% | -3.9% | 0.00% | 1.000 | não | 3.65% | 49.91% |
| radar_R2 | BTC+ETH | celula | 58.95 | 25087 | 51.56% | 50.94%–52.17% | -4.1% | 14.29% | 1.000 | não | 3.91% | 49.73% |
| radar_R3 | BTC+ETH | celula | 124.75 | 53099 | 50.78% | 50.36%–51.21% | -5.5% | 0.00% | 1.000 | não | 3.26% | 49.23% |
| radar_R4 | BTC+ETH | celula | 12.27 | 5225 | 52.78% | 51.43%–54.14% | -1.8% | 28.57% | 0.924 | não | 3.42% | 51.18% |
| radar_R5 | BTC+ETH | celula | 89.32 | 38014 | 50.44% | 49.93%–50.94% | -6.2% | 0.00% | 1.000 | não | 3.16% | 48.88% |
| radar_R6 | BTC+ETH | celula | 110.80 | 47150 | 48.29% | 47.84%–48.75% | -10.2% | 0.00% | 1.000 | não | 4.09% | 46.21% |
| radar_R7 | BTC+ETH | celula | 39.26 | 16697 | 50.63% | 49.87%–51.38% | -5.8% | 0.00% | 1.000 | não | 4.60% | 48.45% |

#### Situações + meta-rotulagem (ativos e espelhos juntos; diagnóstico)

| Config | Ativo | Nível | Ops/dia | n | Taxa | Wilson 95% | VE/op | Meses acima | p | BH | Faixa incerta | Taxa pessimista |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sit_S1 | BTC+ETH | todos | 9.46 | 4024 | 52.83% | 51.29%–54.37% | -1.7% | 28.57% | 0.885 | não | 3.40% | 51.03% |
| sit_S1 | BTC+ETH | meta 50% | 4.78 | 2034 | 51.92% | 49.74%–54.08% | -3.4% | 35.71% | 0.955 | não | 3.09% | 50.37% |
| sit_S2 | BTC+ETH | todos | 80.16 | 34116 | 50.06% | 49.53%–50.59% | -6.9% | 0.00% | 1.000 | não | 3.86% | 48.03% |
| sit_S2 | BTC+ETH | meta 50% | 53.14 | 22609 | 50.27% | 49.62%–50.92% | -6.5% | 0.00% | 1.000 | não | 3.90% | 48.21% |
| sit_S3 | BTC+ETH | todos | 11.67 | 4965 | 48.98% | 47.59%–50.37% | -8.9% | 0.00% | 1.000 | não | 4.16% | 46.89% |
| sit_S3 | BTC+ETH | meta 50% | 5.84 | 2484 | 49.60% | 47.63%–51.56% | -7.7% | 14.29% | 1.000 | não | 4.14% | 47.35% |
| sit_S4 | BTC+ETH | todos | 2.89 | 1228 | 47.80% | 45.02%–50.60% | -11.1% | 28.57% | 1.000 | não | 3.41% | 46.59% |
| sit_S4 | BTC+ETH | meta 50% | 1.43 | 606 | 49.17% | 45.21%–53.15% | -8.5% | 35.71% | 0.989 | não | 3.77% | 47.21% |
| sit_S5 | BTC+ETH | todos | 0.74 | 315 | 43.81% | 38.44%–49.33% | -18.5% | 14.29% | 1.000 | não | 3.17% | 41.90% |
| sit_S6 | BTC+ETH | todos | 2.91 | 1240 | 51.13% | 48.35%–53.90% | -4.9% | 28.57% | 0.970 | não | 4.03% | 49.11% |
| sit_S6 | BTC+ETH | meta 50% | 1.54 | 654 | 50.61% | 46.79%–54.43% | -5.9% | 35.71% | 0.951 | não | 3.67% | 48.93% |
| sit_S7 | BTC+ETH | todos | 1.92 | 817 | 56.06% | 52.63%–59.43% | 4.3% | 64.29% | 0.100 | não | 3.79% | 54.28% |
| sit_S7 | BTC+ETH | meta 50% | 0.95 | 402 | 54.73% | 49.84%–59.52% | 1.8% | 50.00% | 0.368 | não | 3.47% | 53.10% |
| sit_S8 | BTC+ETH | todos | 9.83 | 4177 | 51.76% | 50.24%–53.27% | -3.7% | 35.71% | 0.995 | não | 4.70% | 49.64% |
| sit_S8 | BTC+ETH | meta 50% | 4.79 | 2035 | 52.58% | 50.41%–54.74% | -2.2% | 42.86% | 0.863 | não | 4.26% | 50.29% |

#### 15m: holdout JÁ VISTO 2026-08..10 (reportado uma vez; sem uso em escolhas)

| Config | Ativo | Nível | Ops/dia | n | Taxa | Wilson 95% | VE/op | Meses acima | p | BH | Faixa incerta | Taxa pessimista |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B | BTC+ETH | 20% | 73.80 | 6780 | 53.97% | 52.78%–55.15% | 0.4% | 66.67% | 0.373 | não | 5.55% | 51.10% |
| B | BTCUSDT | 20% | 34.45 | 3166 | 53.98% | 52.24%–55.71% | 0.4% | 33.33% | 0.411 | não | 6.18% | 50.74% |
| B | ETHUSDT | 20% | 39.36 | 3614 | 53.96% | 52.33%–55.58% | 0.4% | 33.33% | 0.414 | não | 5.00% | 51.42% |
| B | BTC+ETH | 10% | 41.57 | 3814 | 54.59% | 53.00%–56.16% | 1.5% | 66.67% | 0.157 | não | 5.96% | 51.41% |
| B | BTCUSDT | 10% | 18.07 | 1658 | 54.10% | 51.70%–56.49% | 0.6% | 33.33% | 0.401 | não | 7.46% | 50.30% |
| B | ETHUSDT | 10% | 23.50 | 2156 | 54.96% | 52.86%–57.05% | 2.2% | 66.67% | 0.137 | não | 4.81% | 52.27% |
| B | BTC+ETH | 5% | 23.16 | 2126 | 55.32% | 53.19%–57.42% | 2.9% | 33.33% | 0.079 | não | 5.26% | 52.56% |
| B | BTCUSDT | 5% | 9.51 | 872 | 56.42% | 53.11%–59.68% | 4.9% | 66.67% | 0.062 | não | 6.29% | 53.03% |
| B | ETHUSDT | 5% | 13.65 | 1254 | 54.55% | 51.78%–57.28% | 1.5% | 66.67% | 0.299 | não | 4.54% | 52.23% |
| B | BTC+ETH | 2% | 9.75 | 895 | 55.31% | 52.03%–58.53% | 2.9% | 66.67% | 0.186 | não | 3.90% | 53.62% |
| B | BTCUSDT | 2% | 3.79 | 348 | 54.31% | 49.06%–59.47% | 1.0% | 66.67% | 0.441 | não | 4.30% | 52.15% |
| B | ETHUSDT | 2% | 5.96 | 547 | 55.94% | 51.75%–60.05% | 4.0% | 66.67% | 0.164 | não | 3.65% | 54.56% |
| B | BTC+ETH | 1% | 5.36 | 493 | 58.01% | 53.61%–62.29% | 7.9% | 100.00% | 0.032 | não | 6.90% | 54.77% |
| B | BTCUSDT | 1% | 2.09 | 192 ⚠ | 55.21% | 48.14%–62.07% | 2.7% | 66.67% | 0.372 | não | 6.77% | 51.56% |
| B | ETHUSDT | 1% | 3.27 | 301 | 59.80% | 54.17%–65.18% | 11.2% | 100.00% | 0.020 | não | 6.98% | 56.81% |
| C | BTC+ETH | 20% | 76.23 | 6992 | 53.43% | 52.26%–54.60% | -0.6% | 33.33% | 0.715 | não | 5.49% | 50.58% |
| C | BTCUSDT | 20% | 36.65 | 3360 | 52.35% | 50.66%–54.04% | -2.6% | 33.33% | 0.951 | não | 6.85% | 48.96% |
| C | ETHUSDT | 20% | 39.58 | 3632 | 54.43% | 52.81%–56.05% | 1.2% | 66.67% | 0.214 | não | 4.23% | 52.07% |
| C | BTC+ETH | 10% | 42.58 | 3904 | 54.94% | 53.38%–56.50% | 2.2% | 66.67% | 0.072 | não | 6.03% | 51.83% |
| C | BTCUSDT | 10% | 19.75 | 1806 | 54.10% | 51.79%–56.38% | 0.6% | 33.33% | 0.397 | não | 7.76% | 50.36% |
| C | ETHUSDT | 10% | 22.83 | 2098 | 55.67% | 53.54%–57.79% | 3.5% | 66.67% | 0.042 | não | 4.52% | 53.10% |
| C | BTC+ETH | 5% | 23.54 | 2162 | 55.27% | 53.17%–57.36% | 2.8% | 33.33% | 0.083 | não | 5.26% | 52.49% |
| C | BTCUSDT | 5% | 10.41 | 955 | 53.82% | 50.65%–56.96% | 0.1% | 33.33% | 0.499 | não | 5.64% | 51.04% |
| C | ETHUSDT | 5% | 13.13 | 1207 | 56.42% | 53.61%–59.19% | 4.9% | 33.33% | 0.034 | não | 4.97% | 53.64% |
| C | BTC+ETH | 2% | 9.93 | 914 | 56.56% | 53.33%–59.74% | 5.2% | 33.33% | 0.048 | não | 4.05% | 54.60% |
| C | BTCUSDT | 2% | 4.39 | 404 | 54.95% | 50.07%–59.73% | 2.2% | 66.67% | 0.334 | não | 4.70% | 52.23% |
| C | ETHUSDT | 2% | 5.54 | 510 | 57.84% | 53.51%–62.05% | 7.6% | 66.67% | 0.035 | não | 3.53% | 56.47% |
| C | BTC+ETH | 1% | 5.30 | 488 | 56.15% | 51.71%–60.49% | 4.4% | 66.67% | 0.156 | não | 2.87% | 55.12% |
| C | BTCUSDT | 1% | 2.25 | 207 ⚠ | 56.52% | 49.71%–63.10% | 5.1% | 66.67% | 0.234 | não | 3.38% | 55.07% |
| C | ETHUSDT | 1% | 3.05 | 281 ⚠ | 55.87% | 50.03%–61.56% | 3.9% | 33.33% | 0.258 | não | 2.49% | 55.16% |
| C2 | BTC+ETH | 20% | 60.59 | 5558 | 53.69% | 52.38%–55.00% | -0.1% | 33.33% | 0.550 | não | 5.53% | 50.86% |
| C2 | BTCUSDT | 20% | 27.15 | 2487 | 53.40% | 51.43%–55.35% | -0.7% | 33.33% | 0.650 | não | 7.45% | 49.32% |
| C2 | ETHUSDT | 20% | 33.43 | 3071 | 53.92% | 52.16%–55.68% | 0.3% | 66.67% | 0.437 | não | 3.97% | 52.11% |
| C2 | BTC+ETH | 10% | 34.12 | 3126 | 55.47% | 53.72%–57.20% | 3.2% | 66.67% | 0.029 | não | 5.83% | 52.41% |
| C2 | BTCUSDT | 10% | 14.76 | 1347 | 55.23% | 52.57%–57.87% | 2.7% | 33.33% | 0.146 | não | 7.66% | 50.88% |
| C2 | ETHUSDT | 10% | 19.36 | 1779 | 55.65% | 53.33%–57.94% | 3.5% | 66.67% | 0.058 | não | 4.44% | 53.57% |
| C2 | BTC+ETH | 5% | 18.89 | 1734 | 55.54% | 53.19%–57.86% | 3.3% | 66.67% | 0.073 | não | 4.55% | 53.22% |
| C2 | BTCUSDT | 5% | 7.91 | 725 | 54.62% | 50.98%–58.21% | 1.6% | 66.67% | 0.335 | não | 5.77% | 51.79% |
| C2 | ETHUSDT | 5% | 10.98 | 1009 | 56.19% | 53.12%–59.23% | 4.5% | 33.33% | 0.064 | não | 3.66% | 54.26% |
| C2 | BTC+ETH | 2% | 8.15 | 750 | 55.73% | 52.16%–59.25% | 3.7% | 33.33% | 0.148 | não | 3.73% | 54.00% |
| C2 | BTCUSDT | 2% | 3.41 | 314 | 54.78% | 49.25%–60.19% | 1.9% | 66.67% | 0.381 | não | 4.78% | 51.91% |
| C2 | ETHUSDT | 2% | 4.74 | 436 | 56.42% | 51.73%–61.00% | 4.9% | 66.67% | 0.143 | não | 2.98% | 55.50% |
| C2 | BTC+ETH | 1% | 4.55 | 418 | 56.22% | 51.43%–60.90% | 4.6% | 33.33% | 0.169 | não | 2.39% | 55.13% |
| C2 | BTCUSDT | 1% | 1.85 | 170 ⚠ | 56.47% | 48.96%–63.70% | 5.0% | 66.67% | 0.264 | não | 3.53% | 54.71% |
| C2 | ETHUSDT | 1% | 2.71 | 248 ⚠ | 56.05% | 49.83%–62.09% | 4.2% | 66.67% | 0.256 | não | 1.61% | 55.42% |
| I | BTC+ETH | regra | 8.41 | 773 | 55.24% | 51.72%–58.71% | 2.7% | 100.00% | 0.216 | não | 4.52% | 52.71% |
| I | BTCUSDT | regra | 5.50 | 505 | 54.26% | 49.90%–58.55% | 0.9% | 33.33% | 0.430 | não | 4.74% | 51.98% |
| I | ETHUSDT | regra | 2.91 | 268 ⚠ | 57.09% | 51.10%–62.87% | 6.2% | 100.00% | 0.151 | não | 4.10% | 54.10% |
| R | BTC+ETH | 20% | 44.16 | 4059 | 54.59% | 53.06%–56.12% | 1.5% | 100.00% | 0.148 | não | 5.17% | 51.93% |
| R | BTCUSDT | 20% | 16.66 | 1532 | 55.16% | 52.66%–57.63% | 2.6% | 100.00% | 0.143 | não | 6.20% | 51.86% |
| R | ETHUSDT | 20% | 27.50 | 2527 | 54.25% | 52.31%–56.19% | 0.9% | 100.00% | 0.318 | não | 4.55% | 51.98% |
| R | BTC+ETH | 10% | 26.04 | 2392 | 55.35% | 53.35%–57.33% | 2.9% | 66.67% | 0.062 | não | 5.47% | 52.46% |
| R | BTCUSDT | 10% | 8.97 | 825 | 55.88% | 52.47%–59.23% | 3.9% | 33.33% | 0.118 | não | 7.15% | 52.24% |
| R | ETHUSDT | 10% | 17.08 | 1567 | 55.07% | 52.60%–57.52% | 2.4% | 66.67% | 0.155 | não | 4.58% | 52.58% |
| R | BTC+ETH | 5% | 14.67 | 1348 | 56.53% | 53.87%–59.15% | 5.1% | 66.67% | 0.022 | não | 5.19% | 53.78% |
| R | BTCUSDT | 5% | 4.50 | 413 | 60.05% | 55.25%–64.66% | 11.7% | 66.67% | 0.0058 | não | 6.04% | 56.52% |
| R | ETHUSDT | 5% | 10.17 | 935 | 54.97% | 51.77%–58.14% | 2.2% | 33.33% | 0.239 | não | 4.81% | 52.56% |
| R | BTC+ETH | 2% | 6.22 | 572 | 56.99% | 52.90%–60.99% | 6.0% | 66.67% | 0.066 | não | 2.80% | 55.77% |
| R | BTCUSDT | 2% | 1.71 | 157 ⚠ | 59.24% | 51.42%–66.61% | 10.2% | 100.00% | 0.097 | não | 1.91% | 57.32% |
| R | ETHUSDT | 2% | 4.51 | 415 | 56.14% | 51.34%–60.84% | 4.4% | 66.67% | 0.178 | não | 3.13% | 55.18% |
| R | BTC+ETH | 1% | 3.42 | 315 | 60.00% | 54.50%–65.26% | 11.6% | 100.00% | 0.015 | não | 7.30% | 56.51% |
| R | BTCUSDT | 1% | 0.85 | 78 ⚠ | 56.41% | 45.36%–66.86% | 4.9% | 66.67% | 0.362 | não | 8.97% | 51.28% |
| R | ETHUSDT | 1% | 2.58 | 237 ⚠ | 61.18% | 54.85%–67.16% | 13.8% | 100.00% | 0.013 | não | 6.75% | 58.23% |
#### 30m: família pré-registrada (descoberta, 426 dias de teste)

| Config | Ativo | Nível | Ops/dia | n | Taxa | Wilson 95% | VE/op | Meses acima | p | BH | Faixa incerta | Taxa pessimista |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B | BTCUSDT | 20% | 25.08 | 10678 | 53.17% | 52.22%–54.11% | -1.1% | 21.43% | 0.894 | não | 2.78% | 51.86% |
| B | ETHUSDT | 20% | 24.46 | 10412 | 54.70% | 53.74%–55.65% | 1.7% | 71.43% | 0.029 | não | 1.94% | 53.61% |
| B | BTCUSDT | 10% | 14.40 | 6133 | 54.30% | 53.05%–55.54% | 1.0% | 28.57% | 0.205 | não | 2.82% | 53.02% |
| B | ETHUSDT | 10% | 14.11 | 6009 | 55.20% | 53.94%–56.45% | 2.7% | 64.29% | 0.013 | não | 1.90% | 54.23% |
| B | BTCUSDT | 5% | 7.79 | 3318 | 55.06% | 53.37%–56.75% | 2.4% | 42.86% | 0.069 | não | 2.68% | 53.86% |
| B | ETHUSDT | 5% | 7.96 | 3388 | 56.38% | 54.70%–58.04% | 4.9% | 78.57% | 0.0012 | sim | 1.62% | 55.56% |
| B | BTCUSDT | 2% | 3.33 | 1419 | 55.88% | 53.29%–58.45% | 3.9% | 71.43% | 0.057 | não | 2.75% | 54.33% |
| B | ETHUSDT | 2% | 3.70 | 1576 | 58.82% | 56.37%–61.23% | 9.4% | 92.86% | 3e-05 | sim | 1.33% | 58.06% |
| C | BTCUSDT | 20% | 25.06 | 10672 | 52.52% | 51.57%–53.47% | -2.3% | 21.43% | 0.995 | não | 2.86% | 51.12% |
| C | ETHUSDT | 20% | 26.86 | 11438 | 53.87% | 52.96%–54.79% | 0.2% | 42.86% | 0.411 | não | 2.17% | 52.77% |
| C | BTCUSDT | 10% | 14.71 | 6265 | 54.01% | 52.78%–55.25% | 0.5% | 64.29% | 0.350 | não | 2.62% | 52.50% |
| C | ETHUSDT | 10% | 16.81 | 7154 | 55.00% | 53.85%–56.15% | 2.3% | 85.71% | 0.018 | não | 2.14% | 53.95% |
| C | BTCUSDT | 5% | 8.42 | 3585 | 54.87% | 53.23%–56.49% | 2.1% | 50.00% | 0.095 | não | 2.40% | 53.74% |
| C | ETHUSDT | 5% | 9.69 | 4126 | 55.24% | 53.71%–56.75% | 2.7% | 71.43% | 0.030 | não | 1.99% | 54.31% |
| C | BTCUSDT | 2% | 3.72 | 1586 | 57.50% | 55.06%–59.92% | 7.0% | 57.14% | 0.0015 | sim | 2.33% | 56.43% |
| C | ETHUSDT | 2% | 4.73 | 2013 | 55.99% | 53.81%–58.14% | 4.1% | 71.43% | 0.024 | não | 1.79% | 55.14% |

**Candidatas (sobreviveram ao BH):** B ETHUSDT 5%, B ETHUSDT 2%, C BTCUSDT 2%

- Cartão (validado): `COMPRAR · 30 min · faixa de preço de compra 1.875,25–1.877,51 · 56% de chance (n = 3388, IC 95% 54.7–58.0%) · vence 2026-07-31 14:00 UTC, compra até 2026-07-31 13:50 UTC`
- Cartão (validado): `COMPRAR · 30 min · faixa de preço de compra 1.875,66–1.876,80 · 59% de chance (n = 1576, IC 95% 56.4–61.2%) · vence 2026-07-31 12:30 UTC, compra até 2026-07-31 12:20 UTC`
- Cartão (validado): `VENDER · 30 min · faixa de preço de venda 63.232,62–63.258,26 · 58% de chance (n = 1586, IC 95% 55.1–59.9%) · vence 2026-07-31 18:30 UTC, compra até 2026-07-31 18:20 UTC · prob. calibrada deste sinal 62.1%`

#### 30m: curva completa acerto × cobertura (inclui diagnósticos)

| Config | Ativo | Nível | Ops/dia | n | Taxa | Wilson 95% | VE/op | Meses acima | p | BH | Faixa incerta | Taxa pessimista |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | BTC+ETH | 50% | 87.32 | 37176 | 52.48% | 51.97%–52.98% | -2.4% | 7.14% | 1.000 | não | 2.38% | 51.25% |
| A | BTCUSDT | 50% | 43.32 | 18444 | 52.39% | 51.67%–53.11% | -2.6% | 14.29% | 1.000 | não | 2.67% | 51.00% |
| A | ETHUSDT | 50% | 44.00 | 18732 | 52.56% | 51.85%–53.28% | -2.2% | 21.43% | 1.000 | não | 2.09% | 51.49% |
| A | BTC+ETH | 20% | 49.43 | 21041 | 53.81% | 53.13%–54.48% | 0.1% | 64.29% | 0.450 | não | 2.46% | 52.56% |
| A | BTCUSDT | 20% | 24.19 | 10301 | 53.68% | 52.72%–54.65% | -0.1% | 50.00% | 0.568 | não | 2.90% | 52.10% |
| A | ETHUSDT | 20% | 25.23 | 10740 | 53.93% | 52.99%–54.87% | 0.3% | 57.14% | 0.369 | não | 2.04% | 53.01% |
| A | BTC+ETH | 10% | 28.35 | 12069 | 55.01% | 54.12%–55.89% | 2.3% | 78.57% | 0.0031 | não | 2.60% | 53.66% |
| A | BTCUSDT | 10% | 13.90 | 5920 | 54.90% | 53.63%–56.16% | 2.1% | 57.14% | 0.041 | não | 2.95% | 53.40% |
| A | ETHUSDT | 10% | 14.45 | 6149 | 55.11% | 53.87%–56.35% | 2.5% | 71.43% | 0.017 | não | 2.26% | 53.90% |
| A | BTC+ETH | 5% | 15.96 | 6793 | 55.78% | 54.59%–56.96% | 3.7% | 85.71% | 0.00045 | não | 2.71% | 54.51% |
| A | BTCUSDT | 5% | 7.91 | 3367 | 55.33% | 53.65%–57.00% | 2.9% | 71.43% | 0.035 | não | 3.09% | 53.99% |
| A | ETHUSDT | 5% | 8.05 | 3426 | 56.22% | 54.55%–57.87% | 4.6% | 92.86% | 0.0021 | não | 2.33% | 55.02% |
| A | BTC+ETH | 2% | 7.26 | 3092 | 56.18% | 54.42%–57.92% | 4.5% | 85.71% | 0.0037 | não | 2.52% | 54.87% |
| A | BTCUSDT | 2% | 3.62 | 1543 | 55.93% | 53.44%–58.39% | 4.0% | 64.29% | 0.046 | não | 2.53% | 54.60% |
| A | ETHUSDT | 2% | 3.64 | 1549 | 56.42% | 53.94%–58.87% | 4.9% | 64.29% | 0.019 | não | 2.52% | 55.13% |
| A | BTC+ETH | 1% | 3.85 | 1639 | 56.01% | 53.60%–58.40% | 4.2% | 64.29% | 0.036 | não | 2.44% | 54.66% |
| A | BTCUSDT | 1% | 1.93 | 820 | 56.34% | 52.93%–59.70% | 4.8% | 57.14% | 0.074 | não | 2.80% | 54.69% |
| A | ETHUSDT | 1% | 1.92 | 819 | 55.68% | 52.26%–59.05% | 3.6% | 57.14% | 0.144 | não | 2.07% | 54.63% |
| B | BTC+ETH | 50% | 87.87 | 37411 | 52.79% | 52.28%–53.29% | -1.8% | 28.57% | 1.000 | não | 2.21% | 51.65% |
| B | BTCUSDT | 50% | 43.97 | 18726 | 52.23% | 51.52%–52.95% | -2.8% | 14.29% | 1.000 | não | 2.50% | 50.94% |
| B | ETHUSDT | 50% | 43.90 | 18685 | 53.35% | 52.63%–54.06% | -0.8% | 42.86% | 0.874 | não | 1.93% | 52.36% |
| B | BTC+ETH | 20% | 49.53 | 21090 | 53.92% | 53.25%–54.59% | 0.3% | 57.14% | 0.325 | não | 2.36% | 52.73% |
| B | BTCUSDT | 20% | 25.08 | 10678 | 53.17% | 52.22%–54.11% | -1.1% | 21.43% | 0.894 | não | 2.78% | 51.86% |
| B | ETHUSDT | 20% | 24.46 | 10412 | 54.70% | 53.74%–55.65% | 1.7% | 71.43% | 0.029 | não | 1.94% | 53.61% |
| B | BTC+ETH | 10% | 28.51 | 12142 | 54.74% | 53.86%–55.63% | 1.8% | 71.43% | 0.015 | não | 2.36% | 53.61% |
| B | BTCUSDT | 10% | 14.40 | 6133 | 54.30% | 53.05%–55.54% | 1.0% | 28.57% | 0.205 | não | 2.82% | 53.02% |
| B | ETHUSDT | 10% | 14.11 | 6009 | 55.20% | 53.94%–56.45% | 2.7% | 64.29% | 0.013 | não | 1.90% | 54.23% |
| B | BTC+ETH | 5% | 15.75 | 6706 | 55.73% | 54.53%–56.91% | 3.6% | 78.57% | 0.00065 | não | 2.15% | 54.72% |
| B | BTCUSDT | 5% | 7.79 | 3318 | 55.06% | 53.37%–56.75% | 2.4% | 42.86% | 0.069 | não | 2.68% | 53.86% |
| B | ETHUSDT | 5% | 7.96 | 3388 | 56.38% | 54.70%–58.04% | 4.9% | 78.57% | 0.0012 | não | 1.62% | 55.56% |
| B | BTC+ETH | 2% | 7.03 | 2995 | 57.43% | 55.65%–59.19% | 6.8% | 78.57% | 3e-05 | não | 2.00% | 56.29% |
| B | BTCUSDT | 2% | 3.33 | 1419 | 55.88% | 53.29%–58.45% | 3.9% | 71.43% | 0.057 | não | 2.75% | 54.33% |
| B | ETHUSDT | 2% | 3.70 | 1576 | 58.82% | 56.37%–61.23% | 9.4% | 92.86% | 3e-05 | não | 1.33% | 58.06% |
| B | BTC+ETH | 1% | 3.72 | 1584 | 57.77% | 55.32%–60.18% | 7.4% | 85.71% | 0.00075 | não | 2.02% | 56.44% |
| B | BTCUSDT | 1% | 1.68 | 717 | 58.02% | 54.37%–61.58% | 7.9% | 71.43% | 0.012 | não | 3.07% | 55.79% |
| B | ETHUSDT | 1% | 2.04 | 867 | 57.55% | 54.24%–60.80% | 7.1% | 85.71% | 0.014 | não | 1.15% | 56.98% |
| C | BTC+ETH | 50% | 82.38 | 35075 | 52.63% | 52.11%–53.15% | -2.1% | 14.29% | 1.000 | não | 2.29% | 51.50% |
| C | BTCUSDT | 50% | 41.06 | 17483 | 52.20% | 51.46%–52.94% | -2.9% | 14.29% | 1.000 | não | 2.58% | 50.87% |
| C | ETHUSDT | 50% | 41.33 | 17592 | 53.06% | 52.32%–53.79% | -1.3% | 28.57% | 0.970 | não | 1.99% | 52.12% |
| C | BTC+ETH | 20% | 51.92 | 22110 | 53.22% | 52.56%–53.88% | -1.0% | 28.57% | 0.948 | não | 2.50% | 51.98% |
| C | BTCUSDT | 20% | 25.06 | 10672 | 52.52% | 51.57%–53.47% | -2.3% | 21.43% | 0.995 | não | 2.86% | 51.12% |
| C | ETHUSDT | 20% | 26.86 | 11438 | 53.87% | 52.96%–54.79% | 0.2% | 42.86% | 0.411 | não | 2.17% | 52.77% |
| C | BTC+ETH | 10% | 31.52 | 13419 | 54.54% | 53.70%–55.38% | 1.4% | 78.57% | 0.036 | não | 2.36% | 53.27% |
| C | BTCUSDT | 10% | 14.71 | 6265 | 54.01% | 52.78%–55.25% | 0.5% | 64.29% | 0.350 | não | 2.62% | 52.50% |
| C | ETHUSDT | 10% | 16.81 | 7154 | 55.00% | 53.85%–56.15% | 2.3% | 85.71% | 0.018 | não | 2.14% | 53.95% |
| C | BTC+ETH | 5% | 18.11 | 7711 | 55.06% | 53.95%–56.17% | 2.4% | 71.43% | 0.011 | não | 2.18% | 54.04% |
| C | BTCUSDT | 5% | 8.42 | 3585 | 54.87% | 53.23%–56.49% | 2.1% | 50.00% | 0.095 | não | 2.40% | 53.74% |
| C | ETHUSDT | 5% | 9.69 | 4126 | 55.24% | 53.71%–56.75% | 2.7% | 71.43% | 0.030 | não | 1.99% | 54.31% |
| C | BTC+ETH | 2% | 8.45 | 3599 | 56.65% | 55.03%–58.27% | 5.4% | 78.57% | 0.00026 | não | 2.03% | 55.71% |
| C | BTCUSDT | 2% | 3.72 | 1586 | 57.50% | 55.06%–59.92% | 7.0% | 57.14% | 0.0015 | não | 2.33% | 56.43% |
| C | ETHUSDT | 2% | 4.73 | 2013 | 55.99% | 53.81%–58.14% | 4.1% | 71.43% | 0.024 | não | 1.79% | 55.14% |
| C | BTC+ETH | 1% | 4.54 | 1933 | 57.42% | 55.21%–59.61% | 6.8% | 71.43% | 0.00066 | não | 1.76% | 56.54% |
| C | BTCUSDT | 1% | 1.93 | 823 | 57.96% | 54.56%–61.29% | 7.8% | 64.29% | 0.0086 | não | 1.70% | 57.11% |
| C | ETHUSDT | 1% | 2.61 | 1110 | 57.03% | 54.10%–59.91% | 6.1% | 71.43% | 0.016 | não | 1.80% | 56.13% |
| C2 | BTC+ETH | 50% | 52.97 | 22553 | 52.17% | 51.52%–52.83% | -3.0% | 14.29% | 1.000 | não | 2.18% | 51.08% |
| C2 | BTCUSDT | 50% | 23.07 | 9823 | 51.18% | 50.19%–52.16% | -4.8% | 14.29% | 1.000 | não | 2.42% | 50.01% |
| C2 | ETHUSDT | 50% | 29.90 | 12730 | 52.95% | 52.08%–53.81% | -1.5% | 14.29% | 0.968 | não | 1.99% | 51.90% |
| C2 | BTC+ETH | 20% | 34.01 | 14486 | 53.01% | 52.20%–53.82% | -1.4% | 21.43% | 0.966 | não | 2.42% | 51.71% |
| C2 | BTCUSDT | 20% | 14.41 | 6136 | 51.12% | 49.87%–52.37% | -4.9% | 21.43% | 1.000 | não | 2.74% | 49.78% |
| C2 | ETHUSDT | 20% | 19.61 | 8350 | 54.40% | 53.33%–55.46% | 1.2% | 57.14% | 0.126 | não | 2.19% | 53.13% |
| C2 | BTC+ETH | 10% | 21.17 | 9013 | 54.28% | 53.25%–55.30% | 1.0% | 64.29% | 0.167 | não | 2.52% | 52.96% |
| C2 | BTCUSDT | 10% | 8.84 | 3766 | 52.81% | 51.22%–54.41% | -1.8% | 28.57% | 0.882 | não | 2.50% | 51.49% |
| C2 | ETHUSDT | 10% | 12.33 | 5247 | 55.33% | 53.98%–56.67% | 2.9% | 78.57% | 0.012 | não | 2.53% | 54.02% |
| C2 | BTC+ETH | 5% | 12.02 | 5118 | 55.31% | 53.95%–56.67% | 2.9% | 42.86% | 0.013 | não | 2.19% | 54.21% |
| C2 | BTCUSDT | 5% | 5.00 | 2127 | 54.87% | 52.74%–56.97% | 2.0% | 50.00% | 0.159 | não | 2.54% | 53.67% |
| C2 | ETHUSDT | 5% | 7.03 | 2991 | 55.63% | 53.85%–57.41% | 3.5% | 64.29% | 0.021 | não | 1.94% | 54.59% |
| C2 | BTC+ETH | 2% | 5.69 | 2422 | 56.98% | 55.00%–58.94% | 6.0% | 71.43% | 0.00079 | não | 2.60% | 55.84% |
| C2 | BTCUSDT | 2% | 2.31 | 982 | 56.21% | 53.09%–59.28% | 4.6% | 57.14% | 0.066 | não | 3.26% | 54.79% |
| C2 | ETHUSDT | 2% | 3.38 | 1440 | 57.50% | 54.93%–60.03% | 6.9% | 64.29% | 0.0024 | não | 2.15% | 56.56% |
| C2 | BTC+ETH | 1% | 3.18 | 1355 | 57.71% | 55.06%–60.32% | 7.3% | 64.29% | 0.0019 | não | 2.21% | 56.38% |
| C2 | BTCUSDT | 1% | 1.27 | 541 | 56.38% | 52.17%–60.50% | 4.9% | 64.29% | 0.120 | não | 1.85% | 55.27% |
| C2 | ETHUSDT | 1% | 1.91 | 814 | 58.60% | 55.18%–61.94% | 9.0% | 76.92% | 0.0031 | não | 2.46% | 57.13% |
| I | BTC+ETH | regra | 7.84 | 3340 | 57.16% | 55.47%–58.82% | 6.3% | 64.29% | 4.4e-05 | não | 2.10% | 55.88% |
| I | BTCUSDT | regra | 3.68 | 1565 | 55.14% | 52.67%–57.59% | 2.6% | 57.14% | 0.142 | não | 2.23% | 53.90% |
| I | ETHUSDT | regra | 4.17 | 1775 | 58.93% | 56.62%–61.20% | 9.6% | 78.57% | 6.6e-06 | não | 1.97% | 57.63% |
| P0 | BTC+ETH | 50% | 39.21 | 16694 | 53.78% | 53.02%–54.54% | 0.0% | 50.00% | 0.486 | não | 2.02% | 52.73% |
| P0 | BTCUSDT | 50% | 19.65 | 8370 | 53.33% | 52.26%–54.40% | -0.8% | 50.00% | 0.788 | não | 2.21% | 52.14% |
| P0 | ETHUSDT | 50% | 19.55 | 8324 | 54.23% | 53.16%–55.30% | 0.9% | 57.14% | 0.200 | não | 1.82% | 53.32% |
| P0 | BTC+ETH | 20% | 15.71 | 6690 | 55.52% | 54.32%–56.70% | 3.3% | 71.43% | 0.0021 | não | 1.99% | 54.43% |
| P0 | BTCUSDT | 20% | 8.03 | 3417 | 54.99% | 53.32%–56.65% | 2.3% | 64.29% | 0.078 | não | 2.34% | 53.85% |
| P0 | ETHUSDT | 20% | 7.69 | 3273 | 56.06% | 54.36%–57.76% | 4.3% | 71.43% | 0.0043 | não | 1.62% | 55.04% |
| P0 | BTC+ETH | 10% | 8.00 | 3406 | 56.02% | 54.35%–57.68% | 4.2% | 78.57% | 0.0043 | não | 1.79% | 55.00% |
| P0 | BTCUSDT | 10% | 4.13 | 1761 | 55.99% | 53.66%–58.29% | 4.1% | 71.43% | 0.032 | não | 1.87% | 55.14% |
| P0 | ETHUSDT | 10% | 3.86 | 1645 | 56.05% | 53.64%–58.43% | 4.2% | 78.57% | 0.033 | não | 1.70% | 54.86% |
| P0 | BTC+ETH | 5% | 3.98 | 1695 | 56.17% | 53.79%–58.51% | 4.5% | 78.57% | 0.025 | não | 1.42% | 55.46% |
| P0 | BTCUSDT | 5% | 2.01 | 856 | 56.19% | 52.85%–59.48% | 4.5% | 57.14% | 0.082 | não | 1.87% | 55.49% |
| P0 | ETHUSDT | 5% | 1.97 | 839 | 56.14% | 52.76%–59.46% | 4.4% | 64.29% | 0.089 | não | 0.95% | 55.42% |
| P0 | BTC+ETH | 2% | 1.59 | 679 | 59.94% | 56.21%–63.56% | 11.5% | 85.71% | 0.00068 | não | 0.74% | 59.35% |
| P0 | BTCUSDT | 2% | 0.77 | 326 | 58.28% | 52.86%–63.51% | 8.4% | 64.29% | 0.057 | não | 0.61% | 57.98% |
| P0 | ETHUSDT | 2% | 0.83 | 353 | 61.47% | 56.30%–66.40% | 14.3% | 78.57% | 0.0021 | não | 0.85% | 60.62% |
| P0 | BTC+ETH | 1% | 0.78 | 333 | 62.46% | 57.15%–67.49% | 16.2% | 78.57% | 0.00082 | não | 0.30% | 62.46% |
| P0 | BTCUSDT | 1% | 0.38 | 160 ⚠ | 65.62% | 57.98%–72.54% | 22.1% | 87.50% | 0.0016 | não | 0.62% | 65.62% |
| P0 | ETHUSDT | 1% | 0.41 | 173 ⚠ | 59.54% | 52.09%–66.57% | 10.7% | 75.00% | 0.074 | não | 0.00% | 59.54% |
| R | BTC+ETH | 50% | 49.95 | 21264 | 52.89% | 52.22%–53.56% | -1.6% | 28.57% | 0.995 | não | 2.46% | 51.63% |
| R | BTCUSDT | 50% | 23.00 | 9793 | 52.26% | 51.27%–53.25% | -2.8% | 28.57% | 0.999 | não | 2.81% | 50.84% |
| R | ETHUSDT | 50% | 26.95 | 11471 | 53.43% | 52.52%–54.34% | -0.6% | 42.86% | 0.766 | não | 2.17% | 52.30% |
| R | BTC+ETH | 20% | 27.17 | 11569 | 54.33% | 53.43%–55.24% | 1.1% | 57.14% | 0.111 | não | 2.34% | 53.09% |
| R | BTCUSDT | 20% | 12.67 | 5396 | 53.34% | 52.00%–54.66% | -0.8% | 57.14% | 0.740 | não | 2.72% | 52.07% |
| R | ETHUSDT | 20% | 14.50 | 6173 | 55.21% | 53.96%–56.45% | 2.7% | 78.57% | 0.012 | não | 2.01% | 53.98% |
| R | BTC+ETH | 10% | 15.76 | 6710 | 54.86% | 53.67%–56.05% | 2.0% | 64.29% | 0.037 | não | 2.21% | 53.62% |
| R | BTCUSDT | 10% | 7.38 | 3141 | 54.41% | 52.66%–56.14% | 1.2% | 57.14% | 0.239 | não | 2.61% | 53.06% |
| R | ETHUSDT | 10% | 8.38 | 3569 | 55.25% | 53.62%–56.88% | 2.8% | 57.14% | 0.038 | não | 1.85% | 54.12% |
| R | BTC+ETH | 5% | 8.88 | 3780 | 56.08% | 54.50%–57.66% | 4.3% | 57.14% | 0.0022 | não | 2.35% | 55.00% |
| R | BTCUSDT | 5% | 4.08 | 1736 | 55.18% | 52.84%–57.51% | 2.6% | 57.14% | 0.122 | não | 3.05% | 53.92% |
| R | ETHUSDT | 5% | 4.80 | 2044 | 56.85% | 54.69%–58.98% | 5.7% | 71.43% | 0.0027 | não | 1.76% | 55.91% |
| R | BTC+ETH | 2% | 4.00 | 1703 | 57.55% | 55.18%–59.87% | 7.0% | 71.43% | 0.00093 | não | 1.94% | 56.43% |
| R | BTCUSDT | 2% | 1.75 | 744 | 56.45% | 52.86%–59.97% | 5.0% | 71.43% | 0.076 | não | 2.82% | 54.84% |
| R | ETHUSDT | 2% | 2.25 | 959 | 58.39% | 55.25%–61.47% | 8.6% | 71.43% | 0.0022 | não | 1.25% | 57.66% |
| R | BTC+ETH | 1% | 2.19 | 933 | 57.66% | 54.47%–60.80% | 7.3% | 85.71% | 0.0091 | não | 1.82% | 56.70% |
| R | BTCUSDT | 1% | 0.93 | 396 | 57.32% | 52.40%–62.10% | 6.6% | 64.29% | 0.085 | não | 3.03% | 55.56% |
| R | ETHUSDT | 1% | 1.26 | 537 | 57.91% | 53.70%–62.02% | 7.7% | 78.57% | 0.029 | não | 0.93% | 57.54% |
| momento | BTC+ETH | todos | 77.96 | 33196 | 47.67% | 47.13%–48.21% | -11.3% | 0.00% | 1.000 | não | 1.97% | 46.72% |
| momento | BTCUSDT | todos | 38.01 | 16183 | 47.88% | 47.11%–48.65% | -10.9% | 0.00% | 1.000 | não | 2.17% | 46.90% |
| momento | ETHUSDT | todos | 39.96 | 17013 | 47.46% | 46.71%–48.21% | -11.7% | 0.00% | 1.000 | não | 1.77% | 46.54% |

#### 30m: comparações pareadas (mesmo ativo e slot; McNemar exato)

| Comparação | Nível | Slots comuns | Taxa 1 | Taxa 2 | Só 1 ganhou | Só 2 ganhou | p |
|---|---|---|---|---|---|---|---|
| recuo (C2) vs imediata (C) | 50% | 22446 | 52.16% | 49.75% | 708 | 169 | 4.2e-79 |
| recuo (C2) vs imediata (C) | 20% | 14292 | 52.95% | 50.06% | 520 | 107 | 5e-66 |
| recuo (C2) vs imediata (C) | 10% | 8847 | 54.17% | 51.63% | 296 | 72 | 2.3e-33 |
| recuo (C2) vs imediata (C) | 5% | 5004 | 55.08% | 52.46% | 168 | 37 | 3.9e-21 |
| C vs B | 50% | 32419 | 52.29% | 52.35% | 2718 | 2737 | 0.807 |
| C vs B | 20% | 13533 | 51.30% | 52.71% | 1041 | 1231 | 7.3e-05 |
| C vs B | 10% | 6219 | 52.81% | 53.29% | 455 | 485 | 0.344 |
| C vs B | 5% | 2815 | 51.69% | 52.86% | 192 | 225 | 0.117 |
| B vs A (fs-3) | 50% | 34494 | 52.59% | 52.17% | 3791 | 3644 | 0.090 |
| B vs A (fs-3) | 20% | 14482 | 52.20% | 52.10% | 1044 | 1030 | 0.775 |
| B vs A (fs-3) | 10% | 6950 | 52.29% | 52.66% | 412 | 438 | 0.391 |
| B vs A (fs-3) | 5% | 3393 | 53.23% | 53.61% | 192 | 205 | 0.547 |

Atenção: o pareado C2 × C condiciona aos slots em que o recuo aconteceu (um fato posterior à entrada imediata) e favorece C2 por construção. A comparação justa é a de valor esperado por candidato, abaixo.

| Ativo | Nível | C: operações | C: taxa | C: VE/op | C2: operações | C2: não entrou | C2: taxa | C2: VE por candidato |
|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 50% | 17490 | 52.20% | -2.9% | 9826 | 7837 | 51.18% | -2.7% |
| BTCUSDT | 20% | 10675 | 52.52% | -2.3% | 6137 | 4851 | 51.12% | -2.7% |
| BTCUSDT | 10% | 6268 | 54.01% | 0.5% | 3766 | 2742 | 52.81% | -1.0% |
| BTCUSDT | 5% | 3586 | 54.87% | 2.1% | 2128 | 1611 | 54.87% | 1.2% |
| BTCUSDT | 2% | 1586 | 57.50% | 7.0% | 982 | 698 | 56.21% | 2.7% |
| BTCUSDT | 1% | 823 | 57.96% | 7.8% | 541 | 342 | 56.38% | 3.0% |
| ETHUSDT | 50% | 17606 | 53.06% | -1.3% | 12739 | 5003 | 52.95% | -1.1% |
| ETHUSDT | 20% | 11443 | 53.87% | 0.2% | 8353 | 3316 | 54.40% | 0.8% |
| ETHUSDT | 10% | 7159 | 55.00% | 2.3% | 5252 | 2142 | 55.33% | 2.1% |
| ETHUSDT | 5% | 4128 | 55.24% | 2.7% | 2993 | 1302 | 55.63% | 2.4% |
| ETHUSDT | 2% | 2013 | 55.99% | 4.1% | 1441 | 681 | 57.50% | 4.7% |
| ETHUSDT | 1% | 1110 | 57.03% | 6.1% | 814 | 372 | 58.60% | 6.2% |

#### 30m: holdout JÁ VISTO 2026-08..10 (reportado uma vez; sem uso em escolhas)

| Config | Ativo | Nível | Ops/dia | n | Taxa | Wilson 95% | VE/op | Meses acima | p | BH | Faixa incerta | Taxa pessimista |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B | BTC+ETH | 20% | 48.67 | 4474 | 52.48% | 51.02%–53.94% | -2.4% | 0.00% | 0.959 | não | 4.22% | 50.78% |
| B | BTCUSDT | 20% | 23.27 | 2139 | 49.60% | 47.49%–51.72% | -7.7% | 0.00% | 1.000 | não | 5.04% | 47.97% |
| B | ETHUSDT | 20% | 25.40 | 2335 | 55.12% | 53.09%–57.13% | 2.5% | 100.00% | 0.098 | não | 3.47% | 53.36% |
| B | BTC+ETH | 10% | 28.01 | 2574 | 53.73% | 51.80%–55.65% | -0.1% | 33.33% | 0.522 | não | 4.11% | 51.77% |
| B | BTCUSDT | 10% | 13.45 | 1235 | 52.23% | 49.44%–55.00% | -2.9% | 0.00% | 0.867 | não | 5.42% | 50.20% |
| B | ETHUSDT | 10% | 14.57 | 1339 | 55.12% | 52.44%–57.76% | 2.5% | 33.33% | 0.167 | não | 2.91% | 53.21% |
| B | BTC+ETH | 5% | 15.98 | 1468 | 53.54% | 50.98%–56.08% | -0.4% | 33.33% | 0.578 | não | 3.88% | 51.90% |
| B | BTCUSDT | 5% | 7.49 | 687 | 52.40% | 48.66%–56.11% | -2.5% | 0.00% | 0.775 | não | 4.50% | 50.51% |
| B | ETHUSDT | 5% | 8.49 | 781 | 54.55% | 51.04%–58.01% | 1.5% | 33.33% | 0.344 | não | 3.33% | 53.14% |
| B | BTC+ETH | 2% | 8.10 | 745 | 53.69% | 50.10%–57.24% | -0.1% | 66.67% | 0.531 | não | 4.30% | 51.95% |
| B | BTCUSDT | 2% | 3.91 | 360 | 53.06% | 47.90%–58.15% | -1.3% | 33.33% | 0.627 | não | 5.83% | 50.56% |
| B | ETHUSDT | 2% | 4.18 | 385 | 54.29% | 49.29%–59.19% | 1.0% | 66.67% | 0.439 | não | 2.86% | 53.25% |
| B | BTC+ETH | 1% | 4.34 | 399 | 52.63% | 47.73%–57.48% | -2.1% | 33.33% | 0.693 | não | 4.76% | 51.63% |
| B | BTCUSDT | 1% | 2.05 | 189 ⚠ | 49.21% | 42.17%–56.28% | -8.5% | 0.00% | 0.908 | não | 7.41% | 47.62% |
| B | ETHUSDT | 1% | 2.28 | 210 ⚠ | 55.71% | 48.95%–62.27% | 3.6% | 66.67% | 0.310 | não | 2.38% | 55.24% |
| C | BTC+ETH | 20% | 46.82 | 4304 | 54.21% | 52.71%–55.69% | 0.8% | 100.00% | 0.286 | não | 3.99% | 52.45% |
| C | BTCUSDT | 20% | 22.39 | 2059 | 53.86% | 51.70%–56.01% | 0.2% | 66.67% | 0.474 | não | 4.47% | 51.89% |
| C | ETHUSDT | 20% | 24.42 | 2245 | 54.52% | 52.46%–56.57% | 1.4% | 100.00% | 0.242 | não | 3.56% | 52.96% |
| C | BTC+ETH | 10% | 28.23 | 2590 | 55.14% | 53.21%–57.04% | 2.5% | 100.00% | 0.084 | não | 4.62% | 53.25% |
| C | BTCUSDT | 10% | 13.24 | 1213 | 53.92% | 51.10%–56.70% | 0.3% | 33.33% | 0.469 | não | 5.75% | 51.81% |
| C | ETHUSDT | 10% | 14.99 | 1377 | 56.21% | 53.58%–58.81% | 4.5% | 100.00% | 0.036 | não | 3.63% | 54.53% |
| C | BTC+ETH | 5% | 16.70 | 1534 | 55.87% | 53.37%–58.33% | 3.9% | 66.67% | 0.052 | não | 4.17% | 53.78% |
| C | BTCUSDT | 5% | 8.20 | 753 | 56.04% | 52.48%–59.55% | 4.2% | 66.67% | 0.112 | não | 4.91% | 53.71% |
| C | ETHUSDT | 5% | 8.50 | 781 | 55.70% | 52.19%–59.15% | 3.6% | 33.33% | 0.147 | não | 3.45% | 53.84% |
| C | BTC+ETH | 2% | 8.80 | 809 | 53.28% | 49.83%–56.69% | -0.9% | 33.33% | 0.623 | não | 4.32% | 51.23% |
| C | BTCUSDT | 2% | 4.40 | 404 | 56.68% | 51.81%–61.43% | 5.4% | 100.00% | 0.130 | não | 4.94% | 54.32% |
| C | ETHUSDT | 2% | 4.40 | 405 | 49.88% | 45.03%–54.72% | -7.2% | 33.33% | 0.947 | não | 3.70% | 48.15% |
| C | BTC+ETH | 1% | 5.16 | 474 | 56.12% | 51.62%–60.52% | 4.4% | 33.33% | 0.163 | não | 3.79% | 54.74% |
| C | BTCUSDT | 1% | 2.86 | 262 ⚠ | 60.31% | 54.27%–66.04% | 12.1% | 100.00% | 0.019 | não | 4.94% | 58.56% |
| C | ETHUSDT | 1% | 2.30 | 212 ⚠ | 50.94% | 44.26%–57.60% | -5.2% | 33.33% | 0.814 | não | 2.36% | 50.00% |
| C2 | BTC+ETH | 20% | 36.08 | 3316 | 54.43% | 52.73%–56.12% | 1.2% | 66.67% | 0.225 | não | 3.40% | 52.91% |
| C2 | BTCUSDT | 20% | 15.80 | 1453 | 53.41% | 50.84%–55.96% | -0.7% | 0.00% | 0.618 | não | 3.85% | 51.65% |
| C2 | ETHUSDT | 20% | 20.27 | 1863 | 55.23% | 52.97%–57.48% | 2.7% | 100.00% | 0.106 | não | 3.06% | 53.89% |
| C2 | BTC+ETH | 10% | 22.01 | 2020 | 56.24% | 54.06%–58.39% | 4.6% | 100.00% | 0.014 | não | 3.80% | 54.67% |
| C2 | BTCUSDT | 10% | 9.57 | 877 | 54.50% | 51.20%–57.77% | 1.4% | 66.67% | 0.343 | não | 4.89% | 52.84% |
| C2 | ETHUSDT | 10% | 12.45 | 1143 | 57.57% | 54.68%–60.40% | 7.1% | 100.00% | 0.0053 | não | 2.97% | 56.07% |
| C2 | BTC+ETH | 5% | 13.07 | 1200 | 56.25% | 53.43%–59.03% | 4.6% | 66.67% | 0.045 | não | 3.99% | 54.16% |
| C2 | BTCUSDT | 5% | 6.04 | 555 | 56.04% | 51.88%–60.11% | 4.2% | 66.67% | 0.151 | não | 5.22% | 53.42% |
| C2 | ETHUSDT | 5% | 7.02 | 645 | 56.43% | 52.58%–60.21% | 5.0% | 66.67% | 0.093 | não | 2.94% | 54.80% |
| C2 | BTC+ETH | 2% | 6.85 | 630 | 53.65% | 49.75%–57.51% | -0.2% | 33.33% | 0.539 | não | 4.29% | 51.43% |
| C2 | BTCUSDT | 2% | 3.18 | 293 ⚠ | 57.68% | 51.96%–63.20% | 7.3% | 100.00% | 0.099 | não | 5.46% | 54.95% |
| C2 | ETHUSDT | 2% | 3.66 | 337 | 50.15% | 44.84%–55.45% | -6.7% | 33.33% | 0.917 | não | 3.26% | 48.37% |
| C2 | BTC+ETH | 1% | 4.02 | 370 | 57.30% | 52.21%–62.24% | 6.6% | 66.67% | 0.095 | não | 3.78% | 55.68% |
| C2 | BTCUSDT | 1% | 2.12 | 195 ⚠ | 61.03% | 54.03%–67.59% | 13.5% | 100.00% | 0.024 | não | 5.13% | 59.49% |
| C2 | ETHUSDT | 1% | 1.90 | 175 ⚠ | 53.14% | 45.76%–60.39% | -1.2% | 33.33% | 0.596 | não | 2.29% | 51.43% |
| I | BTC+ETH | regra | 11.34 | 1043 | 57.91% | 54.89%–60.87% | 7.7% | 100.00% | 0.0039 | não | 3.26% | 56.18% |
| I | BTCUSDT | regra | 6.68 | 615 | 58.21% | 54.27%–62.05% | 8.3% | 100.00% | 0.015 | não | 3.90% | 56.26% |
| I | ETHUSDT | regra | 4.65 | 428 | 57.48% | 52.75%–62.07% | 6.9% | 100.00% | 0.068 | não | 2.34% | 56.07% |
| R | BTC+ETH | 20% | 32.47 | 2983 | 53.40% | 51.61%–55.19% | -0.7% | 33.33% | 0.661 | não | 3.95% | 51.69% |
| R | BTCUSDT | 20% | 14.18 | 1304 | 50.38% | 47.67%–53.09% | -6.3% | 0.00% | 0.993 | não | 5.13% | 48.66% |
| R | ETHUSDT | 20% | 18.28 | 1679 | 55.75% | 53.36%–58.11% | 3.7% | 100.00% | 0.054 | não | 3.03% | 54.04% |
| R | BTC+ETH | 10% | 18.91 | 1737 | 53.08% | 50.73%–55.42% | -1.3% | 33.33% | 0.724 | não | 3.74% | 51.21% |
| R | BTCUSDT | 10% | 8.40 | 771 | 52.53% | 49.00%–56.03% | -2.3% | 0.00% | 0.765 | não | 5.30% | 50.19% |
| R | ETHUSDT | 10% | 10.51 | 966 | 53.52% | 50.37%–56.64% | -0.5% | 33.33% | 0.573 | não | 2.48% | 52.02% |
| R | BTC+ETH | 5% | 11.12 | 1021 | 54.06% | 51.00%–57.10% | 0.6% | 100.00% | 0.436 | não | 4.20% | 52.10% |
| R | BTCUSDT | 5% | 4.90 | 449 | 55.90% | 51.28%–60.43% | 4.0% | 100.00% | 0.195 | não | 4.88% | 53.44% |
| R | ETHUSDT | 5% | 6.22 | 572 | 52.62% | 48.53%–56.68% | -2.1% | 0.00% | 0.722 | não | 3.67% | 51.05% |
| R | BTC+ETH | 2% | 5.71 | 525 | 55.43% | 51.15%–59.63% | 3.1% | 66.67% | 0.235 | não | 3.81% | 53.90% |
| R | BTCUSDT | 2% | 2.55 | 235 ⚠ | 57.87% | 51.48%–64.01% | 7.6% | 66.67% | 0.115 | não | 5.96% | 55.32% |
| R | ETHUSDT | 2% | 3.15 | 290 ⚠ | 53.45% | 47.70%–59.11% | -0.6% | 33.33% | 0.567 | não | 2.07% | 52.76% |
| R | BTC+ETH | 1% | 3.01 | 277 ⚠ | 53.43% | 47.55%–59.22% | -0.6% | 33.33% | 0.569 | não | 3.61% | 53.07% |
| R | BTCUSDT | 1% | 1.25 | 115 ⚠ | 50.43% | 41.43%–59.41% | -6.2% | 33.33% | 0.791 | não | 6.96% | 49.57% |
| R | ETHUSDT | 1% | 1.76 | 162 ⚠ | 55.56% | 47.86%–62.99% | 3.3% | 100.00% | 0.353 | não | 1.23% | 55.56% |

#### Melhor célula fora da amostra (escolhida DEPOIS de ver o teste: viés de seleção)

- 15m no nível de 1%: P0 ETHUSDT 1%: 61.40% (n = 443, Wilson 56.79%–65.82%)
- 15m em toda a curva: P0 ETHUSDT 1%: 61.40% (n = 443, Wilson 56.79%–65.82%)
- Linhas da família com taxa ≥ 70%: 0

#### Escolhas por dobra (só treino/calibração)

| Ativo | Exp. | Mês de teste | Recuo escolhido | Células de regime | Regra I | Finalistas I |
|---|---|---|---|---|---|---|
| BTCUSDT | 15m | 2025-06 | imediata | 6 | boll20_2.5_15m|adx_ge25 | boll20_2.5_15m|adx_ge25, boll20_2.0_15m|adx_ge25, boll20_2.5_15m|todos, boll20_2.0_15m|todos, rsi7_25_75_15m|adx_lt20 |
| BTCUSDT | 15m | 2025-07 | recuo k=0.5 espera=60s pular | 15 | rsi7_25_75_15m|adx_lt20 | boll20_2.5_15m|adx_ge25, boll20_2.0_15m|todos, boll20_2.5_15m|todos, rsi7_25_75_15m|adx_lt20, boll20_2.0_15m|adx_ge25 |
| BTCUSDT | 15m | 2025-08 | recuo k=0.5 espera=60s pular | 16 | boll20_2.5_15m|adx_ge25 | boll20_2.5_15m|adx_ge25, boll20_2.5_15m|todos, rsi7_25_75_15m|adx_lt20, rsi21_30_70_1m|todos, rsi7_30_70_15m|adx_lt20 |
| BTCUSDT | 15m | 2025-09 | recuo k=0.5 espera=60s pular | 11 | rsi7_30_70_15m|adx_lt20 | boll20_2.5_15m|adx_ge25, boll20_2.5_15m|todos, rsi7_30_70_15m|todos, rsi7_30_70_15m|adx_lt20, boll20_2.0_15m|todos |
| BTCUSDT | 15m | 2025-10 | recuo k=0.5 espera=60s pular | 8 | boll20_2.5_15m|todos | rsi7_30_70_15m|adx_lt20, rsi7_25_75_15m|todos, boll20_2.5_15m|todos, boll20_2.5_15m|adx_ge25, boll50_2.0_15m|adx_lt20 |
| BTCUSDT | 15m | 2025-11 | imediata | 11 | boll20_2.0_15m|adx_lt20 | rsi7_30_70_15m|adx_lt20, boll20_2.0_15m|adx_lt20, rsi7_25_75_15m|adx_lt20, boll20_2.0_15m|todos, rsi7_30_70_15m|todos |
| BTCUSDT | 15m | 2025-12 | recuo k=0.5 espera=60s pular | 13 | boll20_2.0_15m|adx_lt20 | boll20_2.0_15m|adx_lt20, rsi7_30_70_15m|adx_lt20, rsi7_30_70_15m|todos, boll50_2.0_15m|todos, boll20_2.0_15m|todos |
| BTCUSDT | 15m | 2026-01 | recuo k=0.5 espera=60s pular | 13 | rsi7_30_70_15m|adx_lt20 | boll20_2.0_15m|adx_lt20, rsi7_30_70_15m|adx_lt20, rsi7_30_70_15m|todos, rsi14_30_70_1m|adx_ge25, boll20_2.0_15m|todos |
| BTCUSDT | 15m | 2026-02 | recuo k=0.5 espera=60s pular | 7 | boll20_2.0_15m|todos | boll20_2.0_15m|adx_lt20, rsi7_30_70_15m|adx_lt20, boll20_2.5_15m|todos, rsi7_30_70_15m|todos, boll20_2.0_15m|todos |
| BTCUSDT | 15m | 2026-03 | recuo k=0.5 espera=60s pular | 13 | rsi7_25_75_15m|adx_lt20 | rsi7_30_70_15m|adx_lt20, rsi7_25_75_15m|adx_lt20, boll20_2.0_15m|adx_lt20, boll20_2.0_15m|todos, rsi7_30_70_15m|todos |
| BTCUSDT | 15m | 2026-04 | recuo k=0.5 espera=60s pular | 9 | boll20_2.5_15m|todos | rsi7_25_75_15m|adx_lt20, boll20_2.5_15m|todos, rsi7_30_70_15m|adx_lt20, boll20_2.0_15m|adx_lt20, boll20_2.0_15m|todos |
| BTCUSDT | 15m | 2026-05 | recuo k=0.5 espera=60s pular | 12 | boll20_2.5_15m|todos | boll20_2.5_15m|todos, rsi7_25_75_15m|adx_lt20, boll20_2.0_15m|todos, boll20_2.0_15m|adx_lt20, rsi7_30_70_15m|adx_lt20 |
| BTCUSDT | 15m | 2026-06 | imediata | 21 | boll20_2.5_15m|todos | boll20_2.5_15m|todos, boll20_2.0_15m|todos, rsi7_30_70_15m|todos, rsi7_25_75_15m|todos, rsi7_25_75_15m|adx_lt20 |
| BTCUSDT | 15m | 2026-07 | imediata | 14 | boll20_2.5_15m|todos | boll20_2.5_15m|todos, boll20_2.0_15m|todos, rsi7_20_80_15m|todos, rsi7_25_75_15m|todos, rsi7_30_70_15m|todos |
| BTCUSDT | 15m | 2026-08 | imediata | 20 | rsi7_20_80_15m|todos | boll20_2.5_15m|todos, boll20_2.5_15m|adx_ge25, boll20_2.0_15m|todos, rsi7_20_80_15m|todos, boll20_2.0_15m|adx_ge25 |
| BTCUSDT | 15m | 2026-09 | imediata | 18 | rsi21_30_70_1m|adx_ge25 | boll20_2.5_15m|adx_ge25, rsi21_30_70_1m|adx_ge25, rsi21_25_75_1m|adx_ge25, boll20_2.5_15m|todos, boll20_2.0_15m|todos |
| BTCUSDT | 15m | 2026-10 | recuo k=0.5 espera=60s pular | 6 | rsi14_25_75_1m|adx_ge25 | rsi21_25_75_1m|adx_ge25, rsi21_30_70_1m|adx_ge25, boll20_2.5_15m|adx_ge25, rsi21_25_75_1m|todos, rsi14_25_75_1m|adx_ge25 |
| BTCUSDT | 30m | 2025-06 | imediata | 7 | boll20_2.5_15m|adx_ge25 | rsi21_30_70_1m|todos, boll20_2.5_15m|adx_ge25, boll20_2.0_15m|adx_ge25, boll20_2.5_15m|todos, rsi14_20_80_1m|adx_ge25 |
| BTCUSDT | 30m | 2025-07 | recuo k=0.5 espera=60s pular | 14 | rsi14_20_80_1m|adx_ge25 | boll20_2.5_15m|adx_ge25, rsi21_30_70_1m|todos, rsi14_20_80_1m|adx_ge25, rsi21_30_70_1m|adx_ge25, rsi7_30_70_15m|todos |
| BTCUSDT | 30m | 2025-08 | recuo k=0.5 espera=60s pular | 12 | boll20_2.5_15m|adx_ge25 | rsi14_20_80_1m|adx_ge25, rsi21_25_75_1m|adx_ge25, rsi21_30_70_1m|todos, rsi21_30_70_1m|adx_ge25, boll20_2.5_15m|adx_ge25 |
| BTCUSDT | 30m | 2025-09 | recuo k=0.5 espera=60s pular | 9 | rsi21_30_70_1m|todos | boll20_2.5_15m|adx_ge25, rsi21_30_70_1m|todos, boll50_2.0_15m|todos, rsi21_25_75_1m|adx_ge25, rsi7_30_70_15m|adx_lt20 |
| BTCUSDT | 30m | 2025-10 | recuo k=0.5 espera=60s pular | 13 | rsi21_30_70_1m|todos | boll50_2.0_15m|todos, rsi21_30_70_1m|todos, boll50_2.0_15m|adx_lt20, rsi14_25_75_1m|adx_ge25, rsi7_25_75_15m|todos |
| BTCUSDT | 30m | 2025-11 | recuo k=0.5 espera=60s pular | 13 | rsi21_30_70_1m|adx_lt20 | rsi14_25_75_1m|adx_ge25, rsi21_30_70_1m|todos, boll50_2.0_15m|todos, rsi7_25_75_15m|todos, rsi21_30_70_1m|adx_lt20 |
| BTCUSDT | 30m | 2025-12 | imediata | 15 | boll20_2.0_15m|adx_lt20 | rsi21_30_70_1m|todos, boll20_2.0_15m|adx_lt20, rsi7_30_70_15m|adx_lt20, rsi14_25_75_1m|adx_ge25, rsi21_30_70_1m|adx_lt20 |
| BTCUSDT | 30m | 2026-01 | recuo k=0.5 espera=60s pular | 13 | boll20_2.0_15m|adx_lt20 | boll20_2.0_15m|adx_lt20, boll20_2.0_15m|todos, rsi21_30_70_1m|adx_lt20, rsi7_30_70_15m|adx_lt20, rsi21_30_70_1m|todos |
| BTCUSDT | 30m | 2026-02 | recuo k=0.5 espera=180s pular | 9 | rsi21_30_70_1m|adx_lt20 | boll20_2.0_15m|adx_lt20, boll20_2.0_15m|todos, rsi21_30_70_1m|adx_lt20, rsi7_30_70_15m|adx_lt20, rsi21_30_70_1m|todos |
| BTCUSDT | 30m | 2026-03 | imediata | 12 | rsi7_30_70_15m|adx_lt20 | boll20_2.0_15m|adx_lt20, rsi7_30_70_15m|adx_lt20, boll20_2.0_15m|todos, rsi21_30_70_1m|adx_lt20, rsi21_30_70_1m|todos |
| BTCUSDT | 30m | 2026-04 | recuo k=0.5 espera=60s pular | 9 | rsi7_25_75_15m|adx_lt20 | rsi7_30_70_15m|adx_lt20, boll20_2.5_15m|todos, boll20_2.0_15m|adx_lt20, rsi7_25_75_15m|adx_lt20, boll20_2.0_15m|todos |
| BTCUSDT | 30m | 2026-05 | recuo k=0.5 espera=60s pular | 8 | boll20_2.5_15m|todos | rsi7_30_70_15m|adx_lt20, boll20_2.0_15m|adx_lt20, boll20_2.5_15m|todos, boll20_2.0_15m|todos, rsi7_30_70_15m|todos |
| BTCUSDT | 30m | 2026-06 | recuo k=0.5 espera=180s pular | 15 | boll20_2.5_15m|todos | boll20_2.5_15m|todos, rsi14_20_80_1m|todos, boll20_2.0_15m|todos, rsi7_30_70_15m|todos, rsi21_25_75_1m|todos |
| BTCUSDT | 30m | 2026-07 | imediata | 20 | rsi7_20_80_15m|todos | boll20_2.5_15m|todos, rsi7_20_80_15m|todos, rsi7_25_75_15m|adx_lt20, boll20_2.5_15m|adx_ge25, boll20_2.0_15m|todos |
| BTCUSDT | 30m | 2026-08 | imediata | 17 | rsi7_25_75_15m|todos | boll20_2.5_15m|adx_ge25, rsi7_20_80_15m|todos, boll20_2.5_15m|todos, rsi7_25_75_15m|adx_lt20, rsi7_25_75_15m|todos |
| BTCUSDT | 30m | 2026-09 | imediata | 16 | rsi7_25_75_15m|todos | boll20_2.5_15m|adx_ge25, rsi7_20_80_15m|todos, rsi7_25_75_15m|todos, rsi21_30_70_1m|adx_ge25, boll20_2.0_15m|todos |
| BTCUSDT | 30m | 2026-10 | recuo k=0.5 espera=60s pular | 11 | rsi21_30_70_1m|adx_ge25 | rsi7_25_75_15m|todos, rsi21_30_70_1m|adx_ge25, boll20_2.0_15m|todos, rsi7_20_80_15m|todos, rsi7_25_75_15m|adx_lt20 |
| ETHUSDT | 15m | 2025-06 | recuo k=0.25 espera=60s pular | 4 | rsi21_30_70_1m|adx_ge25 | rsi21_30_70_1m|todos, rsi14_25_75_1m|todos, rsi14_25_75_1m|adx_ge25, rsi21_30_70_1m|adx_ge25, boll20_2.5_15m|adx_ge25 |
| ETHUSDT | 15m | 2025-07 | imediata | 19 | boll20_2.5_15m|todos | rsi21_30_70_1m|todos, rsi21_30_70_1m|adx_ge25, boll20_2.5_15m|todos, boll20_2.5_15m|adx_ge25, rsi14_25_75_1m|todos |
| ETHUSDT | 15m | 2025-08 | imediata | 21 | rsi14_20_80_1m|adx_ge25 | rsi14_20_80_1m|todos, rsi14_20_80_1m|adx_ge25, rsi21_30_70_1m|todos, rsi14_30_70_1m|adx_ge25, rsi21_25_75_1m|todos |
| ETHUSDT | 15m | 2025-09 | imediata | 22 | rsi21_30_70_1m|todos | rsi14_20_80_1m|adx_ge25, rsi14_20_80_1m|todos, rsi21_25_75_1m|todos, rsi14_30_70_1m|adx_ge25, rsi21_30_70_1m|todos |
| ETHUSDT | 15m | 2025-10 | imediata | 19 | rsi14_20_80_1m|todos | rsi14_20_80_1m|adx_ge25, rsi21_30_70_1m|todos, rsi14_20_80_1m|todos, rsi14_30_70_1m|adx_ge25, boll20_2.0_15m|adx_lt20 |
| ETHUSDT | 15m | 2025-11 | recuo k=0.5 espera=60s pular | 14 | rsi14_30_70_1m|todos | rsi21_30_70_1m|adx_lt20, rsi21_30_70_1m|todos, rsi14_20_80_1m|todos, boll20_2.5_15m|todos, rsi14_30_70_1m|todos |
| ETHUSDT | 15m | 2025-12 | imediata | 22 | rsi21_30_70_1m|adx_lt20 | rsi21_30_70_1m|todos, rsi14_30_70_1m|adx_ge25, rsi14_25_75_1m|todos, rsi14_30_70_1m|todos, rsi21_30_70_1m|adx_lt20 |
| ETHUSDT | 15m | 2026-01 | imediata | 18 | rsi14_30_70_1m|adx_ge25 | rsi21_30_70_1m|todos, rsi14_30_70_1m|todos, rsi14_30_70_1m|adx_ge25, rsi14_25_75_1m|todos, boll20_2.0_15m|todos |
| ETHUSDT | 15m | 2026-02 | imediata | 19 | rsi21_30_70_1m|todos | rsi21_30_70_1m|todos, rsi14_30_70_1m|adx_ge25, rsi14_30_70_1m|todos, boll20_2.0_15m|todos, boll20_2.0_15m|adx_lt20 |
| ETHUSDT | 15m | 2026-03 | imediata | 19 | rsi21_30_70_1m|adx_ge25 | rsi21_30_70_1m|todos, rsi21_30_70_1m|adx_ge25, boll20_2.5_15m|todos, rsi14_30_70_1m|todos, rsi14_30_70_1m|adx_ge25 |
| ETHUSDT | 15m | 2026-04 | recuo k=0.5 espera=180s entrar | 23 | boll20_2.5_15m|todos | boll20_2.0_15m|todos, rsi7_30_70_15m|adx_lt20, rsi21_30_70_1m|todos, boll20_2.5_15m|todos, rsi21_30_70_1m|adx_ge25 |
| ETHUSDT | 15m | 2026-05 | recuo k=0.5 espera=180s entrar | 19 | rsi7_30_70_15m|adx_lt20 | rsi7_30_70_15m|adx_lt20, rsi7_25_75_15m|adx_lt20, boll20_2.5_15m|todos, boll20_2.0_15m|todos, boll20_2.5_15m|adx_ge25 |
| ETHUSDT | 15m | 2026-06 | imediata | 22 | rsi7_25_75_15m|adx_lt20 | rsi7_25_75_15m|adx_lt20, rsi7_30_70_15m|adx_lt20, boll20_2.0_15m|todos, boll20_2.0_15m|adx_lt20, boll20_2.5_15m|todos |
| ETHUSDT | 15m | 2026-07 | imediata | 22 | boll20_2.0_15m|adx_lt20 | rsi7_25_75_15m|adx_lt20, rsi7_30_70_15m|adx_lt20, boll20_2.0_15m|adx_lt20, boll20_2.0_15m|todos, boll20_2.5_15m|todos |
| ETHUSDT | 15m | 2026-08 | recuo k=0.5 espera=180s entrar | 16 | boll20_2.5_15m|adx_ge25 | rsi7_25_75_15m|adx_lt20, boll20_2.0_15m|adx_lt20, rsi7_30_70_15m|adx_lt20, boll20_2.5_15m|adx_ge25, boll20_2.0_15m|todos |
| ETHUSDT | 15m | 2026-09 | imediata | 21 | rsi7_25_75_15m|adx_lt20 | rsi7_25_75_15m|adx_lt20, boll20_2.0_15m|adx_lt20, rsi7_30_70_15m|adx_lt20, boll20_2.0_15m|todos, rsi7_25_75_15m|todos |
| ETHUSDT | 15m | 2026-10 | imediata | 18 | rsi7_30_70_15m|adx_lt20 | rsi7_25_75_15m|adx_lt20, rsi7_30_70_15m|adx_lt20, boll20_2.0_15m|adx_lt20, boll20_2.0_15m|todos, rsi7_25_75_15m|todos |
| ETHUSDT | 30m | 2025-06 | recuo k=0.5 espera=60s pular | 3 | rsi7_25_75_15m|adx_lt20 | boll20_2.5_15m|adx_ge25, rsi21_30_70_1m|todos, rsi14_25_75_1m|todos, boll20_2.0_15m|todos, rsi7_25_75_15m|adx_lt20 |
| ETHUSDT | 30m | 2025-07 | imediata | 15 | boll20_2.5_15m|adx_ge25 | boll20_2.0_15m|todos, rsi14_25_75_1m|todos, boll20_2.5_15m|todos, boll20_2.5_15m|adx_ge25, rsi7_30_70_15m|todos |
| ETHUSDT | 30m | 2025-08 | recuo k=0.5 espera=60s pular | 13 | rsi21_25_75_1m|todos | rsi14_25_75_1m|todos, rsi21_25_75_1m|todos, boll20_2.0_15m|todos, rsi14_25_75_1m|adx_lt20, rsi21_30_70_1m|adx_lt20 |
| ETHUSDT | 30m | 2025-09 | recuo k=0.5 espera=180s pular | 10 | boll20_2.0_15m|todos | rsi21_25_75_1m|todos, boll20_2.5_15m|adx_ge25, boll20_2.0_15m|todos, rsi14_25_75_1m|todos, boll50_2.0_15m|todos |
| ETHUSDT | 30m | 2025-10 | recuo k=0.5 espera=180s pular | 11 | rsi21_30_70_1m|adx_lt20 | boll20_2.0_15m|todos, rsi14_25_75_1m|adx_lt20, rsi21_30_70_1m|adx_lt20, boll20_2.0_15m|adx_ge25, boll20_2.5_15m|adx_ge25 |
| ETHUSDT | 30m | 2025-11 | imediata | 17 | boll20_2.5_15m|adx_ge25 | rsi21_30_70_1m|adx_lt20, boll20_2.0_15m|todos, rsi14_25_75_1m|adx_lt20, rsi7_20_80_15m|todos, boll20_2.5_15m|adx_ge25 |
| ETHUSDT | 30m | 2025-12 | recuo k=0.5 espera=180s pular | 16 | boll20_2.0_15m|todos | rsi21_30_70_1m|adx_lt20, rsi14_25_75_1m|adx_lt20, boll20_2.0_15m|todos, rsi21_25_75_1m|todos, rsi21_30_70_1m|todos |
| ETHUSDT | 30m | 2026-01 | recuo k=0.5 espera=180s pular | 16 | rsi21_30_70_1m|adx_lt20 | rsi21_30_70_1m|adx_lt20, boll20_2.0_15m|todos, boll20_2.5_15m|todos, rsi14_25_75_1m|adx_lt20, rsi7_30_70_15m|todos |
| ETHUSDT | 30m | 2026-02 | imediata | 14 | boll20_2.5_15m|todos | boll20_2.0_15m|todos, rsi21_30_70_1m|adx_lt20, boll20_2.5_15m|todos, rsi21_30_70_1m|todos, rsi7_30_70_15m|adx_lt20 |
| ETHUSDT | 30m | 2026-03 | recuo k=0.5 espera=180s entrar | 13 | rsi21_30_70_1m|adx_lt20 | rsi21_30_70_1m|adx_lt20, boll20_2.5_15m|todos, rsi21_30_70_1m|todos, boll20_2.0_15m|todos, rsi7_30_70_15m|adx_lt20 |
| ETHUSDT | 30m | 2026-04 | imediata | 13 | boll20_2.5_15m|todos | rsi14_20_80_1m|adx_lt20, rsi21_30_70_1m|adx_lt20, boll20_2.5_15m|todos, rsi14_20_80_1m|todos, rsi21_30_70_1m|todos |
| ETHUSDT | 30m | 2026-05 | imediata | 15 | boll20_2.0_15m|todos | boll20_2.5_15m|todos, boll20_2.0_15m|todos, boll20_2.5_15m|adx_ge25, rsi21_30_70_1m|todos, rsi21_30_70_1m|adx_lt20 |
| ETHUSDT | 30m | 2026-06 | recuo k=0.25 espera=180s entrar | 14 | boll20_2.0_15m|todos | boll20_2.5_15m|todos, boll20_2.0_15m|todos, rsi14_20_80_1m|adx_lt20, rsi21_20_80_1m|todos, rsi14_20_80_1m|todos |
| ETHUSDT | 30m | 2026-07 | imediata | 15 | boll20_2.5_15m|adx_ge25 | boll20_2.0_15m|todos, boll20_2.5_15m|todos, rsi21_20_80_1m|todos, boll20_2.5_15m|adx_ge25, rsi21_25_75_1m|todos |
| ETHUSDT | 30m | 2026-08 | imediata | 16 | rsi21_25_75_1m|todos | boll20_2.0_15m|todos, rsi21_25_75_1m|todos, boll20_2.0_15m|adx_lt20, rsi7_25_75_15m|todos, boll20_2.5_15m|adx_ge25 |
| ETHUSDT | 30m | 2026-09 | imediata | 17 | boll20_2.0_15m|todos | rsi21_25_75_1m|adx_lt20, rsi21_25_75_1m|todos, boll20_2.0_15m|todos, rsi14_20_80_1m|adx_lt20, boll20_2.0_15m|adx_ge25 |
| ETHUSDT | 30m | 2026-10 | recuo k=0.5 espera=180s entrar | 17 | rsi7_25_75_15m|adx_lt20 | boll20_2.0_15m|todos, rsi7_25_75_15m|adx_lt20, rsi7_25_75_15m|todos, boll20_2.0_15m|adx_ge25, rsi7_30_70_15m|todos |

#### Modelos congelados para o primeiro mês novo (limiares numéricos)

- BTCUSDT 15m (2026-11): recuo = recuo k=0.5 espera=60s pular; regra I = rsi21_30_70_1m|adx_ge25; limiares = {"A": {"50%": 0.04049364891387988, "20%": 0.07804650944803429, "10%": 0.10184539462787935, "5%": 0.12262684087621023, "2%": 0.1538495191337945, "1%": 0.17633447255004464}, "B": {"50%": 0.03916459360552521, "20%": 0.07560074030548487, "10%": 0.10148474648874829, "5%": 0.12382480748930952, "2%": 0.14993233490852242, "1%": 0.17257689829836767}, "C": {"50%": 0.5092155552902805, "20%": 0.546962196357512, "10%": 0.571759930746612, "5%": 0.5960653250103128, "2%": 0.6284294661244021, "1%": 0.6506551951145826}}
- BTCUSDT 30m (2026-11): recuo = recuo k=0.5 espera=60s pular; regra I = rsi7_20_80_15m|todos; limiares = {"A": {"50%": 0.05249880756311262, "20%": 0.10652187807662862, "10%": 0.14179993384174958, "5%": 0.1733423879336168, "2%": 0.20837273390433148, "1%": 0.23004328993858258}, "B": {"50%": 0.05512873781717592, "20%": 0.10711857542317973, "10%": 0.1393888061840382, "5%": 0.1690104151917865, "2%": 0.2013173079132743, "1%": 0.22345725512919154}, "C": {"50%": 0.5197150372798662, "20%": 0.5660342205418132, "10%": 0.5935988382742662, "5%": 0.6186868939579563, "2%": 0.6470331739565921, "1%": 0.6671562784320305}}
- ETHUSDT 15m (2026-11): recuo = recuo k=0.25 espera=60s pular; regra I = rsi7_25_75_15m|adx_lt20; limiares = {"A": {"50%": 0.04746203731217799, "20%": 0.09241951557387322, "10%": 0.12141150371463462, "5%": 0.1480307768983258, "2%": 0.17925090341008876, "1%": 0.20239804504156136}, "B": {"50%": 0.05034156161274078, "20%": 0.09875776459352684, "10%": 0.1280888133233884, "5%": 0.15193710911595543, "2%": 0.18323169970079856, "1%": 0.20383343737853452}, "C": {"50%": 0.5147409135847688, "20%": 0.5590490729947507, "10%": 0.5876581384455101, "5%": 0.6158286594285863, "2%": 0.6487746432151321, "1%": 0.6698951289555493}}
- ETHUSDT 30m (2026-11): recuo = recuo k=0.5 espera=180s pular; regra I = rsi7_25_75_15m|adx_lt20; limiares = {"A": {"50%": 0.0633445379070984, "20%": 0.12360839786736769, "10%": 0.16138724818435987, "5%": 0.19690754291014562, "2%": 0.23616312045265023, "1%": 0.25987547076210277}, "B": {"50%": 0.06412024098890998, "20%": 0.12396349676705336, "10%": 0.16025413772347463, "5%": 0.19294526134836135, "2%": 0.23613711308945928, "1%": 0.2660941552975464}, "C": {"50%": 0.519065957446586, "20%": 0.5745169776164478, "10%": 0.6105715906386323, "5%": 0.645062601162132, "2%": 0.6867770273607323, "1%": 0.7140791976538631}}

