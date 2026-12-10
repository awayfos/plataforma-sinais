# Pré-registro B — lead-lag (H-LL), fluxo de ordens (H-FLUXO) e sessões/regime (H-SESSAO)

- **Status:** congelado no commit que contém este arquivo, **antes de qualquer resultado**. Nenhuma
  taxa de acerto das regras abaixo foi calculada com dados reais até aqui; só existem testes com
  dados sintéticos (`backend/tests/unit/vantagem/test_leadlag_fluxo.py`,
  `backend/tests/unit/dados/test_aggtrades.py`). A hora do congelamento é a do commit deste arquivo.
- **Hash dos parâmetros:** `e520132640774d609dfff8858d54b1fc7f68390a2a723ef7207e3011b15fbea5` (`HASH_PARAMETROS` em `vantagem/leadlag_fluxo.py`; um teste falha
  se o código mudar sem este documento mudar junto).
- **Fontes fixadas:** SHA256_FONTES: `57088d1c86aaeda0d941e37f318aa4e280468a5e6d224589829a4821754c8227`
  (SHA-256 de `dados/aggtrades.py`, `vantagem/leadlag_fluxo.py` e `vantagem/leadlag_exec.py`, com fim
  de linha LF). COMMIT_CODIGO: `89c75ddfe1b950468ac944b481d9787577446681`. Um teste falha, e a etapa confirmatória é recusada pelo código
  (`verificar_codigo_congelado`), se as fontes mudarem sem uma emenda datada que atualize estas linhas.
- **Escopo:** pesquisa. Nada aqui liga sinal, probabilidade ou texto de produto. O código da Fase 6d
  (congelado) não foi tocado. Família própria (q = 0,05, abaixo); aprovar uma família não aprova outra.
- **Mudança incorporada antes de qualquer rodada (pedido do cliente):** a regra de robustez do preço
  do corretor (seção 5). Ela entrou neste pré-registro antes da primeira execução.

## 1. Dados (só Binance, públicos)

aggTrades diários de data.binance.vision, spot e USD-M (BTCUSDT, ETHUSDT), reduzidos a **barras de 1 s
por tempo de evento** (`transact_time`). Fontes: `BTCspot`, `ETHspot`, `BTCfut`, `ETHfut`. O arquivo
spot de 2025+ traz microssegundos e o de futuros, milissegundos: tudo é levado a ms (teste de
alinhamento). `is_buyer_maker = true` significa que o agressor **vendeu**. Uma barra que começa em
`t` só é conhecida em `t + 1000`.

**Disponibilidade (verificada na rodada, não no desenvolvimento):** o ambiente de desenvolvimento
não alcança `data.binance.vision` nem `fapi.binance.com` (proxy bloqueia). O workflow
`pesquisa-leadlag-fluxo` tem a etapa `sonda` (HEAD de cada tipo de arquivo e GET em
`/fapi/v1/ping`), cujo resultado vai para o relatório. Os runners do GitHub podem receber HTTP 451 da
API REST de futuros (Fase 18); os arquivos de data.binance.vision são o caminho usado aqui e não
dependem dela.

## 2. Execução e walk-forward

- **Decisão:** cada minuto cheio D (UTC). Entrada no preço da última barra **terminada** em D + 5 s;
  vencimento em D + 5 s + h, h ∈ {1, 5, 15} min. Empate **devolve** (fora do n). Uma operação por
  vencimento dentro de cada teste (guloso no tempo), como nas Fases 6c/6d.
- **Walk-forward expansivo por mês:** os 2 primeiros meses da etapa só treinam; cada mês seguinte é
  testado com treino em todos os meses anteriores. **Purga:** o treino termina 20 min antes do teste
  (nenhum rótulo, decisão + 5 s + 15 min, cruza a fronteira). **Embargo:** o teste ignora os 60 min
  iniciais do mês. Só operações dos meses de teste entram nas taxas.
- **Defasagem (lag) medida no treino e congelada:** para cada (líder, alvo, modo, horizonte), a janela
  N ∈ {5, 15, 30, 60, 180, 300} s é escolhida **só no treino de cada dobra** (maior acerto, com ≥ 200
  operações; empate: menor N) e **congelada** para o mês de teste. Sem janela elegível, a dobra não
  opera. Descritivo: correlação cruzada dos retornos de 1 s de BTCfut e ETHspot (lags −5..+10 s) na
  janela de treino inicial; ela não escolhe parâmetro.
- **Etapas:** exploratória 2025-11 a 2026-04; validação 2026-05 a 2026-10; **confirmatória 2027-01 a
  2027-06, bloqueada pelo código até 2027-07-15** (meses ainda inexistentes). Sem sobreposição.

## 3. Hipóteses e testes (76 no total)

Retorno `r` = log-retorno de 1 s. `z` = soma dos últimos N incrementos ÷ (desvio-padrão de 1 s dos
3600 s anteriores × √N). Sinal só com |z| ≥ limiar; a direção é fixa (abaixo), nunca escolhida.

**H-LL (24 testes).** Pares (líder → alvo spot): BTCfut→ETHspot, BTCspot→ETHspot, BTCfut→BTCspot,
ETHfut→ETHspot. Modo `lider`: x = r do líder. Modo `divergencia`: x = r do líder − r do alvo
(o alvo ainda não alcançou). |z| ≥ 2. Direção: **a do movimento** (segue o líder). 4 pares × 2 modos
× h ∈ {1, 5, 15} min.

**H-FLUXO (24 testes).** Do fluxo agressor dos **futuros**, para a direção do **spot** do mesmo ativo
(BTC, ETH), h ∈ {1, 5, 15}:

| Feature | Definição | Direção apostada |
|---|---|---|
| `imbalance` | z do fluxo líquido (compra − venda agressora) em 300 s, \|z\| ≥ 2 | do fluxo |
| `burst` | volume dos últimos 60 s ≥ 3× o volume médio de 60 s dos 3600 s anteriores | do fluxo líquido desses 60 s |
| `cvd_div` | em 900 s, z do preço e z do fluxo de sinais opostos, ambos \|z\| ≥ 1 | do fluxo (contra o preço) |
| `liq_proxy` | em 60 s, \|z\| do retorno ≥ 4 **e** volume ≥ 3× (cascata) | **contra** o movimento |

`liquidationSnapshot` e `bookTicker` **não existem** nos arquivos (404 no levantamento da Fase 6d),
por isso a liquidação é só um **proxy** (cascata de preço e volume). A sonda confirma na rodada.

**H-SESSAO (28 testes).** Os "melhores" resultados existentes **não existem**: as 32 hipóteses do
pré-registro de pullback/MTF foram todas reprovadas (`resultado-exploratoria-pullback-mtf.md`). Por
isso o recorte por sessão e regime é aplicado aos dois sinais **fixos** (sem seleção de N) deste
programa, com h = 5 min: `lider60` (BTCfut, janela 60 s, modo líder, |z| ≥ 2) e `imbalance300`, para
BTC e ETH, em 7 células: sessões `fim_de_semana` (sáb/dom UTC), `ny_abertura` (09:30 de
America/New_York ± 1 h, com horário de verão, dias úteis), `asia` (00–07 UTC), `londres` (07–12 UTC);
e regime `vol_baixa`/`vol_media`/`vol_alta` = tercis do **percentil do ATR14 relativo de 1 m** do
alvo contra os 7 dias anteriores (candles de 1 m **fechados** até D; ≥ 1 dia de histórico). Prioridade
de sessão: fim de semana > NY > Ásia > Londres. Cada célula é uma estratégia própria (uma operação
por vencimento dentro da célula). Sinal e regime são causais (teste de causalidade).

## 4. Critério de aprovação (por teste)

Aprovado só se **todos**: n ≥ 300; ≥ 30 dias distintos com operação; limite inferior do IC 95%
(percentil, **bootstrap que reamostra dias UTC**, 10.000 repetições, semente 20261210 + índice) >
53,76% (payout 0,86); sobrevive ao **Benjamini-Hochberg q = 0,05 sobre os 76 testes** (p unilateral
do mesmo bootstrap, centrado no ponto de equilíbrio); **e passa também na regra pessimista (5)**. O
Wilson não decide. Resultado exploratório **não aprova nada**: só a confirmatória decide.

## 5. Robustez do preço do corretor (regra pessimista)

O cliente informa que o preço da Exnova acompanha a Binance quase exatamente, com desvio de **US$ 1 a
5** em momentos muito voláteis. Para toda operação avaliada o harness registra
`|fechamento − entrada|` no vencimento. Um **quase-empate** é `|fechamento − entrada| ≤ limiar`:

- **BTC: US$ 5** (o teto do desvio informado);
- **ETH: US$ 0,50.** Escolha pré-registrada e deliberadamente conservadora: a razão BTC/ETH de
  preços (~30) daria ~US$ 0,17; 0,50 é ~3× isso, de modo que o cenário pessimista seja de fato
  pessimista para o ETH. O valor foi fixado antes de qualquer rodada.

O relatório traz, por teste, a **parcela de quase-empates** e a **taxa pessimista** (todo quase-empate
conta como derrota, inclusive os que seriam vitória e os empates exatos, que entram no n). O IC, o p
e o BH são recalculados nessa regra. **Um teste só conta como aprovado se passar também na regra
pessimista** (critérios e BH nas duas regras).

## 6. Frequência de operações e honestidade

Todo relatório mostra n, operações por dia de teste, dias, taxa, IC por dia, parcela de
quase-empates, taxa e IC pessimistas, p e BH para os 76 testes, e diz claramente quando nada passa. Uma
rodada sem operações é **inválida**, não "sem vantagem". Nenhum parâmetro é escolhido pelo resultado;
mudar qualquer parâmetro depois de ver um resultado exige um novo pré-registro (v2) escrito antes de
rodar a etapa seguinte.

## 7. Livro de ofertas (fora da família)

Não é testado aqui; ver `plano-coleta-livro.md`.
