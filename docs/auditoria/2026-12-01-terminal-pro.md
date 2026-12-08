# Auditoria do terminal (fase 1) — 2026-12-01

Objetivo do cliente: o terminal (`/terminal`) com a sensação de Binance/TradingView. Esta fase é só
diagnóstico: bugs reproduzíveis com causa e `arquivo:linha`, lacunas de produto e plano. Nenhuma
correção de produto entra aqui (o PR #21 mexe em `Terminal.tsx`/`Grafico.tsx`; a fase 2 começa depois
do merge dele).

Base: `main` em `b24af77`. Lightweight Charts 5.3.0 (travado no `package-lock.json`); o comportamento da
biblioteca foi conferido no código-fonte dela (`src/model/time-scale.ts`, `src/model/price-scale.ts`,
`src/formatters/price-formatter.ts`).

Reproduções (todas no CI, sem deixar o CI vermelho):

| Onde | Como |
|---|---|
| `frontend/tests/auditoria/grafico-auditoria.test.tsx` | Lightweight Charts falso que registra as chamadas. `it.fails` = bug aberto (passa enquanto o bug existir; ao corrigir, trocar por `it`). Um caso de controle (`it`) prova que o falso funciona. |
| `backend/tests/unit/auditoria/test_terminal_pro.py` | `xfail(strict=True)` para os bugs; testes normais para o que foi conferido e está certo. |

## 1. Evidência do cliente (demo, 15m, 7 dias de 1m)

1. Em 15m as velas ficam espremidas no terço direito, com uma área vazia grande à esquerda. Em 1m parecia normal.
2. Velas/pavios verticais longos e finos (≈ 61.500 → 58.750 por volta de 27/11 01:30) e um "degrau" vertical.
3. Eixo de preço com `60620.54` (sem milhar, ponto decimal); o cabeçalho mostra `60.620,54`.
4. Análise dizia "Mercado lateral" junto com BOS/tendência (já sendo corrigido em outro ramo; fora deste escopo).

## 2. Bugs

Prioridade: **P0** bug visível relatado / quebra a confiança; **P1** essencial; **P2** profissional; **P3** desejável.

### B1 (P0) — A faixa visível inicial nunca é aplicada (troca de tempo gráfico, troca de ativo, primeira carga)

- **Causa**: `frontend/src/components/terminal/Grafico.tsx:421-425`. O efeito do histórico grava
  `canalCarregado.current = canal` mesmo quando chegaram **0** barras. O `useDados`
  (`frontend/src/lib/useDados.ts:43-47`) devolve `dados: undefined` para toda chave nova, então o
  `Terminal` sempre renderiza primeiro com `SEM_CANDLES` (`Terminal.tsx:207`). Na segunda passada (REST
  chegou) `canalCarregado === canal` e o `setVisibleLogicalRange` da linha 423 é pulado — em **toda**
  carga. O que fica valendo é o `barSpacing`/`rightOffset` do tempo gráfico anterior (ou do zoom/"Ajustar"
  que o usuário usou lá), não um enquadramento pensado para o tempo atual.
- **Por que espreme em 15m**: o Lightweight Charts mantém `barSpacing` e `rightOffset` entre `setData`
  (`time-scale.ts:884-890`, `chart-model.ts:953-990`). Se o espaçamento herdado for pequeno (zoom afastado
  em 1m, "Ajustar" = `fitContent()` em 500 barras, botão "−"), as N barras de 15m ocupam N × espaçamento
  pixels encostadas à direita e o resto fica vazio. Agravantes: B6 (só 500 barras, nada carrega ao
  afastar) e B8 (o "−" deixa `from` negativo).
- **Reprodução**: `grafico-auditoria.test.tsx` › *B1: aplica a faixa inicial quando o REST chega depois
  da renderização vazia* (controle: *com o histórico já na primeira renderização, a faixa inicial é aplicada*).
- **Correção**: marcar o canal como enquadrado só quando `serie.candles.length > 0`; enquadrar por
  espaçamento, como a Binance (cada tempo abre com ~8 px por barra e a última barra a ~6 barras da
  borda): `timeScale().applyOptions({ barSpacing: 8, rightOffset: 6 })` + `scrollToRealTime()`, ou
  `setVisibleLogicalRange({ from: n - largura/8, to: n + 6 })`. Guardar o zoom por tempo gráfico no
  layout (opcional, P2).

### B2 (P0) — Eixo de preço fora do padrão pt-BR (`60620.54` × `60.620,54`)

- **Causa**: `Grafico.tsx:288` define só `localization.locale`. A série de velas (`Grafico.tsx:290-299`)
  usa o `priceFormat` padrão, e o formatador padrão da biblioteca tem separador decimal fixo `.` e
  nenhum separador de milhar (`price-formatter.ts`: `decimalSign: '.'`, `intPart.toFixed(0)`). O
  `locale` não afeta preços.
- **Reprodução**: `grafico-auditoria.test.tsx` › *B2: eixo de preço no formato pt-BR do cabeçalho*.
- **Correção**: `priceFormat: { type: "custom", formatter, minMove }` **por série** (velas, EMA, Bollinger,
  VWAP, linhas de desenho), com `Intl.NumberFormat("pt-BR", { minimumFractionDigits: p, maximumFractionDigits: p })`
  e `p` = precisão do ativo (B4). Não usar `localization.priceFormatter` global: ele formata **todas** as
  escalas (`price-scale.ts:1125-1135`), inclusive RSI (0–100) e volume. Volume: formato compacto pt-BR
  ("1,2 mil"). Contagem do rótulo e linha de preço continuam como estão.

### B3 (P0, investigar com dados) — "Degrau" vertical e velas longas em 15m

Não reproduzível só com código; duas causas possíveis, ambas com evidência:

- **(a) Lacunas de coleta viram degraus.** O REST agrega 15m "com os minutos disponíveis"
  (`backend/src/sinais/persistencia/consultas_mercado.py:155-169` memória, `:233-252` PostgreSQL
  `time_bucket`). Se faltam minutos (coleta parada, `lacuna_rest` do backfill — `dados/backfill.py:65-68`),
  o período some do eixo e o Lightweight Charts, que é por índice, cola as barras vizinhas: a diferença de
  preço entre elas vira um degrau vertical. A barra parcial ao lado da lacuna tem abertura/fechamento do
  primeiro/último minuto que existe, o que pode alongar o corpo. Nada marca isso para o usuário.
  Teste (conferência do comportamento atual): `test_terminal_pro.py` ›
  `test_rest_15m_com_lacuna_de_coleta_nao_cria_barra_nem_marca_o_buraco`.
- **(b) Volatilidade real.** Uma vela de 15m com ~4,5% de amplitude é possível em BTC. Conferir contra
  a Binance (o ambiente desta auditoria não acessa a Binance; rodar onde houver rede):

  ```sh
  # 27/11 01:00–02:30 em Brasília = 04:00–05:30 UTC
  curl -s 'https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=15m&startTime=1795752000000&limit=6'
  curl -s -b cookies "$API/api/candles?simbolo=BTCUSDT&tg=15m&ate=1795755600000&limite=6"
  # e os eventos de qualidade (lacunas) do período: GET /api/admin/... qualidade_recentes
  ```
- **O que foi descartado (código lido e testado)**: fusão REST + vela em formação (`lib/serieAoVivo.ts`,
  já coberta por `serie-ao-vivo.test.ts`); conversão de tempo (`lib/candles.ts:26-29`, deslocamento fixo de
  −3 h, igual para REST e WS); vela em formação do backend (`dados/vela_formacao.py:192-206` soma o
  oficial do período + minutos abertos corretamente); alinhamento de 4h/1d/1w (UTC e segunda-feira, igual à
  Binance — `test_4h_e_1d_alinham_em_utc_e_1w_na_segunda`; o `time_bucket('7 days')` do TimescaleDB usa
  origem 2000-01-03, uma segunda).
- **Correção**: (1) o REST informa quantos minutos compõem a barra (`n`) ou `parcial: true`; (2) o
  gráfico desenha a lacuna (linha vertical tracejada/sombreado via primitiva, como `session-highlighting`
  dos exemplos da biblioteca) e a barra parcial vazada; (3) painel admin de qualidade mostra as lacunas;
  (4) o coletor tenta re-preencher `lacuna_rest` depois (a Binance às vezes devolve o trecho mais tarde).

### B4 (P1) — `/api/ativos` não expõe precisão/tick do preço

- **Causa**: `backend/src/sinais/api/esquemas.py:79-83` (`Ativo` só tem `simbolo, nome, classe, aberto`),
  embora o domínio tenha `precisao_preco` (`core/dominio.py:98`, 2 para BTC/ETH). O gráfico fica com 2
  casas fixas (padrão da biblioteca); qualquer ativo novo com 4–5 casas sai errado.
- **Reprodução**: `test_terminal_pro.py` › `test_ativo_expoe_precisao_do_preco` (xfail).
- **Correção**: `precisao_preco` e `tick` (`minMove`) no `Ativo`; front usa em B2, no cabeçalho e no livro.

### B5 (P2) — REST e WS discordam sobre bloco incompleto; contrato desatualizado

- **Causa**: o REST agrega blocos incompletos (`consultas_mercado.py:186-191`); o `fechado: true` de 3m…1w
  que chega pelo WS vem do `AgregadorIncremental` do coletor (`processos/coletor_binance.py:147`,
  `api/ws_canais.py:159-165`), que **omite** blocos incompletos (`dados/agregacao.py:35-39, 60-69`). Ao vivo
  a barra fica com o último valor em formação; ao recarregar, aparece a versão parcial do REST. O
  `docs/api/contrato-v1.md:78` diz que `fechado: true` só sai em `candles:SIMB:1m` — não é mais verdade.
- **Reprodução**: `test_terminal_pro.py` › `test_rest_e_ws_concordam_sobre_bloco_15m_com_minuto_faltando` (xfail).
- **Correção**: uma regra só (recomendo: os dois emitem a barra parcial com `n`/`parcial`, como B3) e
  corrigir o contrato.

### B6 (P1) — Histórico raso e sem carga ao rolar

- **Causa**: `Terminal.tsx:21` pede 500 barras (1m = 8 h; 15m = 5 dias) e não há
  `subscribeVisibleLogicalRangeChange`. O backend já pagina (`ate`, `api/rotas/mercado.py:56`; até 1500
  por chamada, `:23`), mas ninguém usa. Ao afastar o zoom não aparece mais histórico, só espaço vazio.
- **Reprodução**: `grafico-auditoria.test.tsx` › *B6: carrega histórico mais antigo ao rolar*.
- **Correção**: padrão "infinite history" da biblioteca (`website/examples/data/infinite-history.js`): quando
  `range.from < 50`, pedir `ate = primeira.t`, `limite = 1000`; `SerieAoVivo.prefixar()`; `setData` de novo e
  `setVisibleLogicalRange` deslocado pelo número de barras inseridas (sem pulo); indicadores recalculados
  (aquecimento); parar quando a resposta vier vazia; uma requisição por vez (cancelável).

### B7 (P2) — 1d/1w mostram hora no cursor

- **Causa**: `Grafico.tsx:287` (`timeVisible: true` fixo). Em 1d/1w o rótulo do cursor mostra "00:00".
- **Reprodução**: `grafico-auditoria.test.tsx` › *B7: 1d e 1w sem hora no eixo de tempo*.
- **Correção**: `timeScale.applyOptions({ timeVisible: !diario })` no efeito do tempo gráfico.

### B8 (P1) — Zoom pelos botões sem limite e sem "voltar ao tempo real"

- **Causa**: `Grafico.tsx:462-469` aumenta a faixa lógica em torno do centro sem limitar: `from` fica
  negativo (área vazia à esquerda) e a última barra sai da tela. "Ajustar" (`:501-508`) = `fitContent()`
  das 500 barras (espaçamento minúsculo, que depois vaza para outro tempo — B1). Não há botão "ir para o
  tempo real" quando o usuário rola para trás.
- **Correção**: zoom por `barSpacing` mantendo a borda direita (como a roda do mouse da biblioteca);
  limite `minBarSpacing` ~2 px; botão "»" que aparece quando a última barra sai da tela
  (`scrollToRealTime()`); "Ajustar" vira "Redefinir" (B1).

### B9 (P2) — Volume encosta/sobrepõe as velas

- **Causa**: `Grafico.tsx:306` reserva os 18% de baixo para o volume, mas a escala das velas mantém a margem
  padrão (10% embaixo): as velas baixas desenham por cima das barras de volume.
- **Correção**: `v.priceScale().applyOptions({ scaleMargins: { top: 0.08, bottom: 0.22 } })` (ou volume em
  painel próprio, opção do usuário).

### B10 (P2) — Legenda/cursor: custo O(n) por movimento e informação pobre

- **Causa**: `Grafico.tsx:329-332` faz `serie.candles.find(...)` a cada movimento do mouse (com histórico
  infinito, dezenas de milhares de barras). A legenda (`:474-482`) mostra só A/M/m/F: sem variação %,
  amplitude, volume e valores dos indicadores; cursor em modo `Normal` (`:282`), sem ímã.
- **Correção**: `param.seriesData.get(velas)` (ou `Map` por tempo); legenda estilo TradingView
  (`A M m F  +1,23% (+745,20)  Vol 1,2 mil`, EMA 9 = …, EMA 21 = …), cores por barra; ímã opcional (`CrosshairMode.Magnet`).

### B11 (P2) — Fuso aplicado deslocando os timestamps

- **Causa**: `lib/candles.ts:16-29` / `Grafico.tsx:36` somam −3 h aos tempos dos dados (e 1d/1w não). Funciona
  na tela, mas qualquer marcação vinda do servidor (sinais, entradas do PR #21) precisa lembrar de deslocar,
  e trocar de fuso exige recarregar tudo. A documentação da biblioteca recomenda formatadores.
- **Correção**: dados em UTC; `timeScale.tickMarkFormatter` + `localization.timeFormatter` com
  `Intl.DateTimeFormat(..., { timeZone })`; seletor de fuso (padrão Brasília, opção UTC como a Binance).

### B12 (P2) — Troca de tempo/ativo apaga o gráfico e pisca

- **Causa**: `useDados.ts:45` zera os dados na chave nova; o gráfico recebe `[]` (`setData([])`) e mostra
  "Carregando candles…". A Binance mantém o gráfico anterior até o novo chegar.
- **Correção**: cache por chave (ativo:tempo) com os últimos N históricos; trocar só quando o novo chegar.

### B13 (P1, backend) — Agregação na hora e varredura grande

- **Causa**: PostgreSQL agrega `candles_1m` a cada requisição (`consultas_mercado.py:233-252`): 1w × 500 =
  ~5 milhões de linhas; 1d × 500 = ~720 mil. A memória lista desde o instante 0 (`:181`). Com histórico
  infinito (B6) o número de chamadas cresce.
- **Correção**: agregados contínuos do TimescaleDB (15m, 1h, 4h, 1d, 1w; com agregação em tempo real),
  ou tabela materializada pelo coletor (`AgregadorIncremental` já calcula); `Cache-Control` curto para
  páginas antigas (imutáveis).

## 3. Lacunas em relação a TradingView/Binance

Situação: **Sim** existe; **Parcial**; **Não**.

| # | Recurso | Situação hoje | Prioridade |
|---|---|---|---|
| 1 | Enquadramento automático por tempo gráfico | Parcial (quebrado, B1) | P0 |
| 2 | Eixo de preço pt-BR com precisão do ativo | Não (B2, B4) | P0 |
| 3 | Lacunas de dados visíveis / barras parciais marcadas | Não (B3) | P0 |
| 4 | Histórico infinito (carga ao rolar) | Não (B6) | P1 |
| 5 | Botão "ir para o tempo real" + zoom correto | Não / Parcial (B8) | P1 |
| 6 | Legenda OHLC + variação % + volume + valores de indicadores | Parcial (só OHLC) | P1 |
| 7 | Barra de estatísticas 24h (máx., mín., volume, variação) | Não | P1 |
| 8 | Busca de ativo e lista com variação 24h | Parcial (lista com preço, sem variação/busca) | P1 |
| 9 | Ferramentas de desenho: linha de tendência, raio, raio horizontal | Não (só linha horizontal e zona de preço) | P1 |
| 10 | Persistência de desenhos por ativo (com âncora de tempo) | Parcial (por ativo, só preço) | P1 |
| 11 | Mover/editar/apagar desenho no gráfico, desfazer/refazer | Não (remover só pela lista) | P1 |
| 12 | Configurações de indicador (períodos, cores) | Não (fixos) | P1 |
| 13 | Ímã do cursor | Não | P1 |
| 14 | Escala log e percentual; inverter; auto/fixa | Não | P2 |
| 15 | Tipos de gráfico: velas, Heikin Ashi, linha, área, barras | Não (só velas) | P2 |
| 16 | Fibonacci (retração), retângulo, texto, régua/medição, posição comprada/vendida | Não | P2 |
| 17 | Mais indicadores: ATR, Stoch RSI, OBV, SuperTrend, Ichimoku, Volume Profile | Não (EMA, BB, VWAP, RSI, MACD) | P2 |
| 18 | Atalhos de teclado (Alt+H linha, Esc, Del, setas, +/−, números para tempo) | Não | P2 |
| 19 | Livro de ofertas + negócios recentes | Não | P2 |
| 20 | Alertas de preço / em desenhos (com notificação) | Não (só som de sinal) | P2 |
| 21 | Tela cheia | Não | P2 |
| 22 | Captura de tela / exportar | Não (`takeScreenshot()` da biblioteca pronto) | P2 |
| 23 | Predefinições de intervalo (1D, 5D, 1M, 3M, YTD, 1A, Tudo) | Não | P2 |
| 24 | Seletor de fuso horário | Não (fixo UTC−3, B11) | P2 |
| 25 | Indicador de latência / estado do tempo real | Parcial (aviso de queda/reconexão; sem latência) | P2 |
| 26 | Persistência de configurações (tempo, indicadores, desenhos) | Sim (layout no servidor + local) | — |
| 27 | Vela em formação tick a tick + contagem no eixo | Sim (100 ms, rótulo com contagem) | — |
| 28 | Painéis RSI/MACD redimensionáveis | Sim (modo Avançado) | — |
| 29 | Volume em histograma | Sim (sobreposição, B9) | — |
| 30 | Gestos no celular (pinça, arrastar) | Parcial (padrão da biblioteca; barra de ferramentas não adaptada) | P2 |
| 31 | Acessibilidade (rótulo do gráfico, foco, leitura de preço) | Parcial (`role="img"` + rótulo; sem descrição dos dados) | P2 |
| 32 | Erro/reconexão com UX clara | Sim (avisos e recarga) | — |
| 33 | Comparar ativos (sobreposição %) | Não | P3 |
| 34 | Layouts com vários gráficos | Não | P3 |
| 35 | Replay (barra a barra) | Não | P3 |
| 36 | Gráfico de profundidade | Não | P3 |
| 37 | Tema claro | Não (só escuro) | P3 |
| 38 | Lista de favoritos com minigráficos | Não | P3 |

## 4. Plano por fases

Esforço em dias de uma pessoa (front e back somados), já com testes.

### Fase A — P0 + P1 (≈ 12–15 dias)

1. **B1 + B8 + B12** enquadramento, zoom, "tempo real", cache por chave — 1,5 d.
2. **B2 + B4** precisão no `/api/ativos` e `priceFormat` custom por série — 1 d.
3. **B3 + B5** `n`/`parcial` no REST e no WS, marcação de lacunas no gráfico, contrato corrigido — 2 d.
4. **B6 + B13** histórico infinito (front) + agregados contínuos (migração Timescale) — 3 d.
5. Legenda completa + ímã + B10 — 1 d.
6. Barra 24h (backend: `GET /api/ticker24h` e canal `ticker:SIMB` calculados dos 1m, ou repassados da Binance) + lista com variação e busca — 2 d.
7. Desenhos v2: modelo com âncoras `{t (ms UTC), preco}`; linha de tendência, raio, raio horizontal; selecionar/arrastar/apagar; desfazer/refazer; persistência por ativo (opcional por tempo) com limite de tamanho no `PATCH /api/eu/preferencias` — 3 d (base nos exemplos `trend-line`, `user-price-lines` da biblioteca).
8. Configurações de indicador (períodos e cores, salvas no layout) — 1 d.

### Fase B — P2 (≈ 12–16 dias)

Escala log/%; tipos de gráfico (Heikin Ashi calculado no front, linha, área, barras); Fibonacci, retângulo
(`rectangle-drawing-tool`), texto (`anchored-text`), régua, posição comprada/vendida; ATR, Stoch RSI, OBV,
SuperTrend, Ichimoku, Volume Profile (`volume-profile`); atalhos; livro de ofertas e negócios recentes
(novos canais `livro:SIMB` — `@depth20@100ms` da Binance repassado e coalescido — e `negocios:SIMB` a partir
dos aggTrade que o processo `ticks` já consome; cuidado com o limite de 20 canais por conexão); alertas de
preço e de desenho (motor no backend + notificação no navegador; base `user-price-alerts`); tela cheia;
captura; predefinições de intervalo; fuso (B11); latência (ping/pong com o servidor); B7, B9; celular e
acessibilidade.

### Fase C — P3 (≈ 10+ dias)

Comparar ativos, vários gráficos, replay, profundidade, tema claro, favoritos com minigráficos.

## 5. Mudanças de backend necessárias

| Mudança | Fase |
|---|---|
| `Ativo.precisao_preco` e `tick` em `/api/ativos` | A |
| `n` (minutos) / `parcial` em `CandleSaida` e no canal `candles:*`; regra única REST × WS; contrato corrigido | A |
| Agregados contínuos (15m, 1h, 4h, 1d, 1w) e cache de páginas antigas; o `ate` já existe | A |
| Estatísticas 24h (REST + canal `ticker:SIMB`) | A |
| Validação/limite de tamanho do layout com desenhos v2 | A |
| Canais `livro:SIMB` e `negocios:SIMB`; rever o limite de 20 canais | B |
| Motor de alertas de preço | B |

## 6. Fora do escopo desta auditoria

"Mercado lateral" junto com BOS/tendência na análise: corrigido em outro ramo. Marcações de sinais e
entradas no gráfico: PR #21 (a fase 2 parte dele — em especial B11 afeta essas marcações).
