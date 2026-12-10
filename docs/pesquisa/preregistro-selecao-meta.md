# Pré-registro — seletividade extrema (H-SEL) e meta-rotulagem (H-META)

- **Status:** congelado no commit que contém este arquivo, **antes de qualquer resultado**. Nenhuma
  pontuação, entrada, taxa de acerto ou simulação destas regras foi calculada com dados reais até
  aqui; só existem testes com dados sintéticos (`backend/tests/unit/vantagem/test_selecao_meta.py`).
  A hora exata do congelamento é a do commit (`git log` deste arquivo).
- **Hash dos parâmetros:** HASH_PARAMETROS: `f8cd27f712110384de17a9d1ed67842531d04c0641a5884004d51046c868dbc7`
  (SHA-256 de `selecao_meta.parametros_congelados()`; um teste falha se o código mudar sem este
  documento mudar junto).
- **Fontes fixadas:** SHA256_FONTES: `92ad7d0e473ed5b00b6a5bf42460f26601c8e6057d374b32e39212896405f5d7`
  (SHA-256 de `vantagem/selecao_meta.py` — sem a linha do hash dos parâmetros —, `vantagem/selecao_exec.py`,
  `vantagem/pullback_mtf.py`, `analise/{pullback,consolidacao,mtf}.py`, `features/snapshot.py`,
  `situacoes/{motor,detectores,eventos,base,parametros,simulacao}.py` e `backtest/walk_forward.py`,
  com fim de linha LF).
  COMMIT_CODIGO: `0000000000000000000000000000000000000000`
  (commit que contém o código e os testes congelados; este documento é atualizado em commit
  posterior só para registrar o SHA, o que não altera as fontes fixadas). A etapa confirmatória é
  recusada pelo código (`verificar_codigo_congelado`) se as fontes mudarem sem uma emenda datada.
- **Escopo:** pesquisa. Nada aqui liga sinal, probabilidade ou texto de produto; nenhum sinal
  público. O código da Fase 6d (`vantagem/{avaliacao,executar,politicas,...}.py`) **não foi
  tocado**.
- **Dados:** só Binance (histórico oficial `data.binance.vision`: klines de 1m e de 1 s, pelos
  carregadores já usados nas fases 6–6d, em GitHub Actions). Nenhum dado de corretora.
- **Divulgação do que já se sabia (para o leitor julgar o grau de "olhar os dados"):** (1) a Fase 6d
  encontrou, na descoberta, vantagem pequena no ETH 15m com seleção por score (55% a 57%) que caiu
  no holdout visto; meta-rotulagem por situações e por recuo "não acrescentou nada" ali. (2) A
  exploratória de pullback/MTF/consolidação (H1–H3) deu taxas abaixo do equilíbrio. Estas hipóteses
  são **novas** (outra pontuação, outra janela de treino, outra família de testes e BH próprio); não
  herdam aprovação nem corrigem resultado anterior. Os preços de 2024-11 a 2026-10 já foram
  carregados em fases anteriores, mas **nenhum teste destas hipóteses foi rodado neles**.

## 1. O que é medido, sem espaço para interpretação

### 1.1 Pontuação de confluência (`selecao_meta.pontuacao`)

Calculada em cada fechamento de candle de 5m e de 15m (a **decisão**), só com candles **fechados**
até a decisão (testes de causalidade: o prefixo dos dados dá o mesmo resultado que a série inteira
e alterar o futuro não muda o passado). Features já existentes: `features.snapshot.features_de`
(sobre os quadros de 5m, 15m e 1h, cada um tomado no último candle fechado até a decisão), o viés
4h/1D (`pullback_mtf.serie_vies_maior`) e os eventos de pullback (H1) e rompimento de consolidação
(H3) de `pullback_mtf.todos_eventos`.

`S = (0,30·T + 0,20·E + 0,20·M + 0,15·F + 0,15·P) · g`, com cada componente em [−1, +1]
(+ = comprador). Pesos **fixos, não ajustados**.

| Componente | Definição |
|---|---|
| T alinhamento multi-tempo | média de `tanh(distância em ATR à EMA20)` e à EMA50 em 5m, 15m e 1h (6 termos) e do viés 4h/1D (alta +1, baixa −1, neutro ou sem dados 0) |
| E estrutura | média da `est_tendencia` (pivôs k = 3) do 5m, 15m e 1h |
| M momento | média de `tanh(hist. MACD)` e de `clip((RSI − 50) / 25)` no 5m e 15m |
| F volume e fluxo | média de `tanh(5 · pressão agressora acumulada)` no 5m e 15m e de `tanh(distância ao VWAP em ATR)` do 15m |
| P pullback / consolidação | direção do último gatilho de pullback de continuação (H1) ou rompimento de consolidação (H3) do mesmo tempo gráfico em até 3 candles; 0 se não houver |
| g regime | `0,5 + 0,5 · clip(ADX15 / 40, 0, 1)` (tendência forte pesa mais) |

NaN em termos de momento/fluxo/estrutura valem 0; sem EMA50 do 5m e 1h ou sem ADX do 15m, `S` é
NaN e não há chamada. A direção da chamada é o sinal de `S`; o escore é `|S|`.

### 1.2 H-SEL — seletividade extrema

Por ativo e por expiração (5m: decisões nos fechamentos de 5m; 15m: nos de 15m), em cada dobra do
walk-forward o **limiar** é o quantil `1 − q%` (q ∈ {2, 5, 10}) do escore nas decisões da janela de
treino+calibração (7 meses terminando 60 min antes do teste). No mês de teste, opera quando
`|S| ≥ limiar`, na direção de `S`. O escore não usa rótulo; o embargo é mantido por rigor.
Hipótese: a taxa de acerto cresce com a seletividade. Testes: 2 ativos × 3 q × 2 expirações = 12.

### 1.3 H-META — meta-rotulagem

- **Primário (duas fontes):** `sit` = chamadas das situações S1–S8 do motor da Fase 6c (código
  intacto; eventos com direções opostas no mesmo minuto são descartados; uma chamada por decisão e
  direção); `leit` = proxy offline da Leitura: a direção de `S` em cada fechamento de 15m com
  `|S| ≥ 0,15` (o `LIMIAR_NEUTRO` da Leitura). *Decisão registrada:* a `Leitura` de produção
  (`analise.leitura.ler`) é montada a partir do objeto `Analise` da API; reproduzi-la linha a linha
  offline exigiria reimplementá-la, o que seria outra regra não revisada. O proxy usa os mesmos
  ingredientes que a Leitura (alinhamento multi-tempo, estrutura, pressão, contexto) com os pesos
  fixos acima, e **não** é a Leitura de produção; isso é uma limitação declarada.
- **Rótulo:** a chamada ganhou (WIN) ou perdeu (LOSS) na simulação da Exnova (entrada em decisão +
  2 a 10 s, vencimento do relógio, preço de 1 s da Binance, empate devolve), por expiração (5m, 15m).
  Rótulos em empate, fora da janela, fora da tolerância ou sem dado não entram no treino.
- **Secundário:** logística L2 (C = 0,05, imputação por mediana, padronização z) sobre variáveis
  **relativas à direção da chamada** (componentes T, E, M, F, P, |S|, S, RSI, ATR relativo, ADX,
  volume relativo, idade da pontuação, tipo de situação S1–S8, confluências, distância a S/R, queda
  de pressão — lista em `VARIAVEIS_META`). Um modelo por ativo × fonte × expiração × dobra.
- **Calibração:** Platt (regressão logística sobre o logit) ajustada **na calibração da dobra**
  (≥ 200 amostras com os dois rótulos; senão probabilidade bruta). Reportam-se Brier, Brier da
  taxa-base e tabela de confiabilidade fora da amostra.
- **Limiar:** escolhido **dentro da dobra, na calibração**, na grade {0,53; 0,55; 0,57; 0,60}: o de
  maior valor esperado (payout 0,86) com ≥ 30 operações e valor esperado > 0; se nenhum, a dobra
  não opera. No teste: opera a chamada se `p calibrado ≥ limiar`. O mês de teste nunca é usado para
  treinar, calibrar nem escolher limiar.
- **Purga e embargo:** o treino só contém amostras cujo vencimento termina até 60 min antes do início
  da calibração; a calibração, até 60 min antes do início do teste
  (`mascaras_treino_calibracao`; teste dedicado). Testes: alterar os preços (logo os rótulos) do mês
  de teste não muda nenhuma previsão. Testes: 2 ativos × 2 fontes × 2 expirações = 8.

### 1.4 Walk-forward

Treino de 6 meses, calibração de 1 mês, teste de 1 mês, avançando 1 mês por dobra (módulo
`backtest.walk_forward`, sem holdout interno). As **etapas** são meses de teste (o treino usa os 7
meses anteriores):

| Etapa | Meses de teste (inclusive) | Uso |
|---|---|---|
| Exploratória | 2025-06 a 2026-04 (11 dobras) | descrever; **não aprova nada** |
| Validação (holdout) | 2026-05 a 2026-10 (6 dobras) | uma leitura depois da exploratória; só pode reprovar ou manter |
| Confirmatória | **2027-01 a 2027-06** (6 meses novos) | **única etapa que decide**; bloqueada no código |

**Bloqueio da confirmatória:** `etapa_permitida` recusa a etapa `confirmatoria` antes de
**2027-07-15** (depois da publicação de 2027-06 na Binance) e se as fontes diferirem das fixadas
aqui. Os meses 2027-01 a 2027-06 só podem ser usados por **uma** versão deste pré-registro.
Parâmetros fixos nas três etapas; se a exploratória sugerir outro valor, isso vira texto de uma
nova versão, com confirmatória própria em meses ainda não vistos.

## 2. Robustez a desvio da corretora (acréscimo do cliente, antes de qualquer rodada)

O preço da Exnova acompanha a Binance quase exatamente, com desvio de cerca de US$ 1–5 em momentos
muito voláteis. Para **cada operação avaliada** grava-se `|fechamento − entrada|` (preços de 1 s da
Binance no vencimento e na entrada). Uma operação é **quase-empate** se essa diferença é
≤ **US$ 5,00 no BTC** ou ≤ **US$ 0,50 no ETH**, pois um desvio da corretora poderia inverter o
resultado. *Escolha documentada:* o cliente deu o US$ 5 para o BTC e US$ 0,50 para o ETH ("escale
para o ETH"); a escala pura pela razão de preços ETH/BTC (~1/30) daria ~US$ 0,17, de modo que
US$ 0,50 é a escolha **mais conservadora** (marca mais operações como quase-empate).

Reportam-se: a fração de operações que são quase-empate e a taxa **pessimista**, em que todo
quase-empate (inclusive o empate exato) conta como **derrota**. **Uma configuração só é aprovada se
passar também pela regra pessimista** (n, dias, IC inferior e BH, recalculados com os resultados
pessimistas), além da regra normal.

## 3. Família de testes e critérios

- **Família: 20 testes** = 2 ativos × (6 de H-SEL + 4 de H-META), na ordem do código
  (`selecao_meta.familia()`): `SEL|q{2,5,10}|{5m,15m}` e `META|{sit,leit}|{5m,15m}`.
  Tamanho fixo: teste sem operações conta com p = 1.
- **Inferência (cluster por dia, bootstrap por blocos):** operações do mesmo dia partilham o regime.
  Para cada teste, vitórias e operações decididas (WIN + LOSS) por **dia corrido** da etapa (dias
  sem operação entram com zero); **bootstrap de blocos circulares de 3 dias**, 10.000 repetições,
  semente `20261210` + índice do teste (+ 0 normal, 1 pessimista); taxa = Σ vitórias / Σ operações;
  IC percentil 95%; p unilateral (H0: taxa ≤ 53,76%) com a distribuição centrada no equilíbrio. O
  Wilson (ingênuo) aparece só na tabela de apoio.
- **Um teste é aprovado** se, **na regra normal e na pessimista**: n ≥ 300, dias com operação ≥ 30,
  limite inferior do IC > **53,76%** (payout 0,86; equilíbrio 1/1,86) e sobrevive ao **Benjamini-
  Hochberg (q = 0,05) sobre os 20 testes** (BH calculado separadamente nas duas regras; precisa
  passar nas duas).
- **Frequência (descritivo, dito antes):** operações por semana de cada teste. Seletividade só é
  utilizável com frequência suficiente; abaixo de 5 operações por semana o relatório marca o teste
  como de baixa frequência. Isso não decide aprovação (n ≥ 300 e dias ≥ 30 já exigem frequência
  mínima), mas é divulgado.
- **Descritivo, sem poder de decisão:** taxa sem filtro de cada fonte (BASE), calibração do
  secundário, valor esperado.
- **Potência, dita antes:** exigir IC inferior acima de 53,76% torna uma vantagem real de ~55%
  praticamente inconfirmável com poucas centenas de operações; com q = 2% a exploratória terá
  algumas centenas de operações por teste. **n < 300 é "inconclusivo", não "sem efeito".**
  "Sem vantagem" é um resultado válido e será publicado do mesmo jeito.

## 4. Como rodar

`python -m sinais.vantagem.selecao_exec ativo --ativo BTCUSDT --etapa exploratoria` e
`... consolidar ...`; o workflow manual `.github/workflows/selecao-meta.yml` roda os dois. A
confirmatória é recusada pelo código antes de 2027-07-15.
