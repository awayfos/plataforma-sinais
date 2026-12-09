# Pré-registro — pullback, hierarquia 4h/1D e consolidação (H1, H2, H3)

- **Status:** congelado no commit que contém este arquivo, **antes de qualquer resultado**. Nenhuma
  entrada, taxa de acerto ou simulação das regras abaixo foi calculada com dados reais até aqui; só
  existem testes com dados sintéticos (`backend/tests/unit/vantagem/test_pullback_mtf.py`). A hora
  exata do congelamento é a do commit (`git log` deste arquivo).
- **Código congelado:** `backend/src/sinais/analise/{pullback,consolidacao,mtf}.py` e
  `backend/src/sinais/vantagem/pullback_mtf.py`. A constante `HASH_PARAMETROS` (abaixo) é o SHA-256
  dos parâmetros; um teste falha se o código mudar sem este documento mudar junto. **Mudar qualquer
  parâmetro depois de olhar um resultado invalida a etapa seguinte e exige um novo pré-registro
  (versão 2) escrito antes de rodá-la.**
- **Hash dos parâmetros (vigente, após a Emenda 1):**
  `64c438d645f2edec095f1544fc8f338d7f9de8ad120c88c2e2fcf3ad6dc3cbc3`. A versão original (v1) era
  `6ed01bf6c831a9b3d8c0a658652e2d7b1350c6da1854a1a6b3e86249d66a3bbc`.
- **Fontes fixadas (vigente):** SHA256_FONTES: `6ca6be726c1fcf42facc3531f787c6d8851f42d50ee52befc2861e3478857a28`
  (SHA-256 de `analise/pullback.py`, `analise/consolidacao.py`, `analise/mtf.py`,
  `vantagem/pullback_mtf.py` e `vantagem/pullback_exec.py`, com fim de linha LF).
  COMMIT_CODIGO: `29c3a9fb8e489a22b6f3d3c2110fac958d860a7a`. Um teste falha, e a etapa
  confirmatória é recusada pelo código (`verificar_codigo_congelado`), se as fontes mudarem sem
  uma nova emenda datada que atualize estas duas linhas.
- **Cronologia honesta:** o pré-registro original foi commitado em 2026-12-08 22:22 (-03), cerca de
  **um minuto antes** da primeira rodada exploratória (run 48204417196, 22:23 -03, que saiu vazia por
  erro de rótulo) e antes de qualquer resultado válido. Ele **não** fixava o hash das fontes, só dos
  parâmetros; por isso a Emenda 1 abaixo fixa as fontes.
- **Escopo:** pesquisa. Nada aqui liga sinal, probabilidade ou texto de produto. A Leitura que mostra
  o alinhamento com o 4h/1D e o pullback é **descritiva** (`docs/api/contrato-v1.md`); só uma
  aprovação na etapa confirmatória, em decisão separada do cliente, poderia mudar isso.
- **Relação com a Fase 6c/6d:** a estratégia S4 ("reteste após BOS") ficou em 47–51%, sem vantagem.
  Estas hipóteses são **novas**, com outro detector e outra regra de entrada; não herdam nenhum
  resultado nem corrigem a S4. A Fase 6d tem a própria família (q = 0,025, ETH 15m/30m, 2026-12 a
  2027-11); **esta é uma família à parte** (q = 0,05, abaixo), e uma aprovação numa não aprova a
  outra.

## Emenda 1 — 2026-12-08 (antes da etapa confirmatória; o resultado exploratório já era conhecido)

Feita depois da revisão do PR #37, **depois de a etapa exploratória v1 já ter sido vista** (nenhuma
das 32 hipóteses passou; ver `resultado-exploratoria-pullback-mtf.md`). Por isso a exploratória
v1 não serve de confirmação de nada, e a emenda só pode ser julgada por meses que ainda não
existem (2027).

1. **Inferência por cluster (dia UTC), em todos os testes.** Eventos do mesmo dia compartilham o
   regime e não são amostras independentes (em H2, há um evento a cada candle de 15m com a mesma
   estrutura). O Wilson ingênuo supõe independência e **deixa de decidir** (continua no relatório,
   só como descrição). Passam a valer: IC percentil 95% e p-valor unilateral de **bootstrap que
   reamostra dias** (10.000 repetições, semente fixa 20261208 + índice do teste); `H2|dif`
   reamostra os **mesmos dias** nos dois lados.
2. **Critério de nível (substitui "Wilson inferior > equilíbrio"):** n ≥ 300, **dias com operação
   ≥ 30**, limite inferior do IC por dia > 53,76% e BH (q = 0,05) sobre os 32 testes. `H2|dif`: n ≥
   300 em cada lado, dias ≥ 30, diferença positiva e BH.
3. **Fontes fixadas** (acima). Não há outra mudança de regra: eventos, parâmetros dos detectores,
   execução, família de 32 testes e etapas são os da v1.
4. **Leitura:** a redução da pontuação "contra o 4h/1D" foi **removida** do produto (era um peso
   não validado; a exploratória não achou diferença entre a favor e contra). `alinhamento` e
   `contra_tendencia_maior` seguem como marcas descritivas.

## 1. O que é medido, sem espaço para interpretação

Todas as regras usam só candles **fechados** até a decisão (causais): os testes de causalidade
exigem que os eventos de um prefixo dos dados sejam idênticos aos da série completa.

### Detectores (parâmetros congelados)

| Detector | Parâmetro | Valor |
|---|---|---|
| Pullback (`analise/pullback.py`) | pivô confirmado (k, candles de cada lado) | 3 |
| | janela olhada para trás (candles): 1m / 5m / 15m | 90 / 72 / 48 |
| | tamanho mínimo da perna | 3,0 × ATR14 (no candle do extremo) |
| | recuo mínimo para existir gatilho | 23,6% da perna |
| | microestrutura do recuo (candles que terminam no vale) | 3 |
| | candles de estagnação entre o vale e o gatilho | ≥ 1 |
| Consolidação (`analise/consolidacao.py`) | candles mínimos / janela máxima | 12 / 48 |
| | altura máxima da caixa | 4,0 × ATR14 |
| | toques mínimos em cada lado / tolerância do toque | 2 / 15% da altura |
| | "comprimida" | ATR14 no fim ÷ ATR14 antes da caixa < 0,8 |
| | validade do rompimento | 3 candles |
| Contexto 4h/1D (`analise/mtf.py`) | EMA rápida / lenta / mínimo de candles — 4h | 20 / 50 / 60 |
| | EMA rápida / lenta / mínimo de candles — 1D | 8 / 21 / 25 |
| | voto de inclinação (EMA rápida em 5 candles ÷ ATR14) | ≥ 0,3 em módulo |
| | pesos 4h / 1D; limiar da direção | 0,6 / 0,4; ≥ 0,5 |
| | candles usados no viés (cauda) 4h / 1D | 120 / 90 |
| Execução (`situacoes/parametros.EXECUCAO`) | entrada | decisão + 2 a 10 s (hash do instante) |
| | recusa se o preço andou | > 0,5 × ATR14(1m) |

Definições:

- **Perna de impulso:** o extremo da janela (máxima, na perna de alta) é o fim; o início é o pivô
  confirmado oposto mais extremo antes do fim, refinado para o extremo real entre os dois. A perna
  vale se tem ≥ 3 ATR. **Recuo** = fração da perna devolvida; vale o pior ponto (vale) desde o fim.
  Recuo ≥ 100% invalida a perna. **Faixas (baldes) do recuo máximo no vale:** 23,6–38,2; 38,2–50;
  50–61,8; 61,8–78,6; 78,6–100 (%).
- **Gatilho de continuação (evento de H1):** o primeiro fechamento, ≥ 2 candles depois do vale, acima
  da máxima (perna de alta) ou abaixo da mínima (perna de baixa) dos 3 candles que terminam no vale.
  Um evento por pullback, no candle do gatilho.
- **Caixa e rompimento (evento de H3):** definidos em `analise/consolidacao.py`; o evento é o candle
  cujo fechamento rompe a caixa que terminou no candle anterior. Direção = lado do rompimento.
- **Viés 4h/1D:** `alta`, `baixa`, `neutro` ou `sem_dados`; **alinhamento** de uma entrada = `a_favor`
  se a direção coincide com o viés, `contra` se é oposta, `neutro` se o viés é neutro. Entradas com
  `sem_dados` entram em H1 e H3 como descritivas, e **não** entram em H2.

## 2. Hipóteses e regras de entrada (exatas)

Em todas: decisão = fechamento do candle (5m ou 15m) que dispara o evento; entrada em decisão + 2 a
10 s; **expiração primária 15 m** (vencimento da Exnova, corte de compra de 5 min); preço de 1 s da
Binance; empate devolve o valor; **payout 0,86, equilíbrio 1/1,86 = 53,76%**. Uma operação por
vencimento **dentro de cada grupo** (eventos com decisão antes do vencimento de uma operação aceita
viram `IGNORADO_ATIVO`; recusas por tolerância de ATR não ocupam o vencimento). Decisões de candles
de 5m só valem se o vencimento da grade de 15 m cair no prazo (restam 10 ou 15 min até o vencimento;
as que cairiam fora da janela viram `FORA_DA_JANELA` e saem da contagem).

- **H1 — continuação do pullback por faixa de recuo.** Evento: gatilho de continuação no 5m ou no
  15m. Direção: a do impulso (compra se a perna era de alta). Grupos: tempo (5m, 15m) × faixa do
  recuo (5 faixas) = 10 por ativo. Hipótese nula: taxa ≤ 53,76%.
- **H2 — resultado no 15m a favor × contra o 4h/1D.** Evento: **cada** candle de 15m com estrutura
  definida (`estrutura().tendencia ≠ 0`, pivô k = 3), na direção da estrutura. Grupos por
  alinhamento com o viés 4h/1D no instante da decisão: `H2|a_favor`, `H2|contra` e `H2|neutro`
  (este último só descritivo). Testes: (a) `H2|a_favor` acima do equilíbrio; (b) `H2|dif`: taxa a
  favor **maior** que a taxa contra (duas proporções, unilateral). Se (b) não for aprovada, "o
  alinhamento importa" **não** está demonstrado, mesmo que (a) seja.
- **H3 — direção do rompimento de consolidação.** Evento: rompimento fresco da caixa no 5m ou no
  15m; direção do rompimento (continuação). Grupos: tempo × (`comprimida`, `nao_comprimida`) = 4 por
  ativo.

**Secundário (sem poder de decisão):** a mesma simulação com expiração de 5 min (a grade e o corte de
5 min da Exnova são hipótese, não confirmados); cortes por alinhamento nos grupos de H1 e H3; taxas
por mês; `H2|neutro`. Aparecem no relatório como descrição.

## 3. Família de testes e critérios

- **Família: 32 testes** = 2 ativos (BTCUSDT, ETHUSDT) × 16 grupos, na ordem do código
  (`pullback_mtf.familia()`):
  - H1: `H1|5m|23.6-38.2`, `H1|5m|38.2-50`, `H1|5m|50-61.8`, `H1|5m|61.8-78.6`,
    `H1|5m|78.6-100`, `H1|15m|23.6-38.2`, `H1|15m|38.2-50`, `H1|15m|50-61.8`,
    `H1|15m|61.8-78.6`, `H1|15m|78.6-100`;
  - H2: `H2|a_favor`, `H2|dif`;
  - H3: `H3|5m|comprimida`, `H3|5m|nao_comprimida`, `H3|15m|comprimida`, `H3|15m|nao_comprimida`.
  O tamanho é fixo: teste sem operações conta com p = 1 (sem "sumir" da correção).
- **Um teste de nível é aprovado** se: n (WIN + LOSS) **≥ 300**; **dias ≥ 30**; **limite inferior
  do IC 95% por dia (bootstrap de dias) > 53,76%**; e sobrevive ao **Benjamini-Hochberg (q = 0,05)
  sobre os 32 testes** (v1 usava Wilson e binomial exato; ver Emenda 1). `H2|dif` é aprovado se os
  dois lados têm n ≥ 300, dias ≥ 30, a diferença é positiva e sobrevive ao BH.
- **Descritivo, sem poder de decisão:** fração de meses acima do equilíbrio, valor esperado por
  operação, faixa incerta de preço.
- **Potência, dita antes:** a regra exige Wilson inferior acima do equilíbrio, então uma vantagem real
  de ~55% é praticamente inconfirmável com poucas centenas de operações (como na Fase 6d). Muitos
  grupos de H1 podem nem chegar a n = 300 num ano; **n < 300 é relatado como "inconclusivo", não
  como "sem efeito" e não como "efeito"**.

## 4. Etapas, divisão temporal e "walk-forward"

As regras **não têm parâmetros ajustados nos dados**: não há treino a refazer. O walk-forward aqui é
a avaliação **em blocos de tempo sem sobreposição**, cada bloco usado uma vez e na ordem:

| Etapa | Meses (inclusive) | Uso |
|---|---|---|
| Exploratória | 2024-11 a 2026-04 (18 meses) | descrever, conferir contagens e a plausibilidade; **não aprova nada** |
| Validação (holdout) | 2026-05 a 2026-10 (6 meses) | uma leitura, depois da exploratória; só pode **reprovar** ou manter |
| Confirmatória | **2027-01 a 2027-12** (12 meses, meses novos) | **única etapa que decide**; recusada pelo código antes de 2028-01-15 |

- Cada etapa carrega 2 meses de aquecimento antes do início (indicadores, 4h/1D) e **só conta
  decisões dentro do período**.
- **Declaração:** os preços de 2024-11 a 2026-10 já foram carregados em fases anteriores (6a–6d) para
  outras perguntas; **nenhum teste destas hipóteses** foi rodado neles. Nenhum dado de 2027 foi
  carregado ou inspecionado.
- **Parâmetros fixos nas três etapas.** Se a exploratória sugerir outro valor, isso vira texto de
  nova versão do pré-registro, com sua própria confirmatória em meses ainda não vistos; os meses 2027
  só podem ser usados por **uma** versão.
- **Regra de decisão de produto:** nenhuma hipótese é aprovada para exibir como sinal ou
  probabilidade a menos que passe na confirmatória **e** o cliente decida. Resultado "sem vantagem"
  é um resultado válido e será publicado do mesmo jeito.

## 5. Como rodar

`python -m sinais.vantagem.pullback_exec --etapa exploratoria|validacao|confirmatoria` baixa os
históricos oficiais da Binance (1m e 1 s), gera os eventos, simula e imprime o relatório
(`pullback_mtf.relatorio_md`). O workflow `.github/workflows/pullback-mtf.yml` roda o mesmo comando.
