# Fase 11 (parte de produto) — Modo sombra, área de sinais, diário de operações e gestão de risco

- **Data:** 2026-11-30
- **Branch:** `plataforma-sombra-diario` (base `main` `ed598e3`, rebaseada sobre `1b2c813` com o motor de situações do PR #18)
- **Plano:** `docs/superpowers/plans/2026-11-29-sombra-diario-risco.md`
- **Contrato:** `docs/api/contrato-v1.md` (seções "Área de sinais", "Diário de operações" e as rotas novas do admin); snapshot `docs/api/openapi-v1.json`

## Objetivo

Deixar o produto útil **antes** de qualquer sinal aprovado: o motor de sinais roda ao vivo em modo sombra (só o admin vê), cada candidato é liquidado pela regra da Exnova e medido com Wilson; o usuário registra as próprias operações com um toque e vê o acerto real dele; a gestão de risco usa esse diário. Nenhum sinal é inventado: para o cliente, `/api/sinais` continua AGUARDAR.

## O que foi construído

### 1. Motor de sinais ao vivo, liquidador e desligamento (backend)

| Peça | Onde | Como |
|---|---|---|
| Estratégias plugáveis | `sinais/operacoes/estrategias.py` | `Estrategia.avaliar(simbolo, velas_1m) -> [Candidato]`, com `so_sombra`. `EstrategiaCampeaoV2`: só emite com campeão aprovado no registro **e** preditor ao vivo (hoje não há nenhum dos dois: não emite). `EstrategiaSituacoes`: os detectores S1–S8 da Fase 6c (`sinais.situacoes.motor.detectar_todas`, PR #18) numa janela de 1.440 min; só os eventos da última decisão, sem conflito (§9b.6), expiração 15 min, **sempre sombra** |
| Janela de entrada | `operacoes/janela.py` | vencimento pela regra da corretora (`RegraVencimento`), janela até o corte − 2 s de margem |
| Motor | `operacoes/motor.py`, `processos/motor_sinais.py` | grupo `motor_sinais` em `candle.fechado`; janela do banco (fonte da verdade); só minuto recente (≤ 45 s) vira sinal; grava **todo** candidato em `sinais_ao_vivo` com `estrategia, simbolo, direcao, expiracao_s, decisao_t, janela_ate, preco_referencia, tolerancia (0,5 × ATR14 de 1m), vencimento_t, modo`. Público só se a estratégia não é só-sombra, está aprovada no registro, não foi desligada e não há outro público ativo no mesmo ativo × expiração. Um ativo por estratégia × ativo × expiração (índice único parcial) |
| Liquidador | `operacoes/liquidador.py`, `processos/liquidador.py` | a cada 1 s: entrada simulada = 1 s 2 s depois da decisão; final = fechamento do 1 s que termina no vencimento (até 2 s antes; senão 1m na fronteira); sem preço espera 60 s e grava `SEM_DADO`. WIN/LOSS/EMPATE/SEM_DADO |
| Desligamento (§12.9, §9b.4) | `operacoes/monitor.py` | últimos 100 públicos decididos: Wilson superior < p* → desliga (volta a sombra) + alerta `desligamento`; Wilson inferior < p* → alerta `aviso` (uma vez por transição). p* = 1/(1+payout vigente da Exnova) |
| Resumo do admin | `operacoes/resumo.py` | por estratégia × ativo × expiração × modo: n, W/L/E, sem dado, pendentes, taxa + Wilson total e dos últimos 100, p* |
| Migração 0003 | `migracoes/versions/0003_sombra_diario.py` | `sinais_ao_vivo`, `estrategias_estado`, `alertas_admin`, `diario_operacoes`, `diario_prints`, `diario_preferencias` + seed da Polarium; CHECKs de direção, modo, resultado, expiração, tipo e tamanho do print |

### 2. Área de sinais e marcações no gráfico (frontend)

- `components/sinais/CartaoSinalAoVivo.tsx`: "VENDA · BTCUSDT · 15 min", preço de entrada que a IA mandou, tolerância, horário da entrada, contagem até o fim da janela ("Fora da janela, não entre" depois), vencimento, preço final e WIN/LOSS/EMPATE; selo "Sombra" no admin.
- `components/sinais/AreaSinais.tsx`: cartões ativos + histórico com taxa de acerto, IC 95% e n (empates à parte). No terminal aparece só quando há sinal público; o admin pode ligar "Ver modo sombra".
- `lib/marcadores.ts` + `Grafico.tsx`: seta de COMPRA/VENDA no candle e no preço exato da entrada (`createSeriesMarkers`, `atPriceMiddle`), linha da entrada enquanto ativo, linha vertical tracejada do vencimento (`primitivaVerticais.ts`) e o resultado desenhado no preço final ao vencer.
- `/admin/sombra`: alertas do monitor, tabela por estratégia com Wilson total e dos últimos 100 contra o equilíbrio ("Coletando n/100", "Abaixo", "Inconclusivo", "Acima") e a mesma área de sinais com os sinais do modo sombra.
- Testado com dados **simulados rotulados** (só nos testes): Vitest `area-sinais.test.tsx`, `marcadores.test.ts`, `modo-sombra.test.tsx`; Playwright `e2e/sombra.spec.ts`.

### 3. Diário de operações (esforço zero primeiro)

- **"Entrei" com um toque** (`BotaoEntrei`): em cada cartão de sinal (expiração e direção do sinal) e no painel "Registrar minha operação" do terminal (Compra/Venda rápidos com a expiração escolhida). O servidor grava: horário = relógio do servidor, preço = último negócio ao vivo da Binance (≤ 15 s; senão 409), corretora + payout + valor das preferências (payout cadastrado pelo admin quando o usuário não define), vencimento pela regra da corretora. Editável por **5 minutos**.
- **Resultado automático** no vencimento pela Binance (`LiquidadorDiario`, mesmo processo `liquidador`): preço de 1 s na entrada e no vencimento; a tela diz "resultado pela Binance; a corretora pode diferir". O usuário pode marcar WIN/LOSS/Empate (fonte manual) ou voltar ao automático; o automático nunca sobrescreve o manual.
- **Relatório semanal automático** no topo do Diário: "Seu acerto real nesta semana" (segunda 00:00 em Brasília), com IC 95%, resultado em R$, equilíbrio e a semana anterior.
- **Estatísticas**: taxa com Wilson, por expiração/hora/dia da semana/setup (Brasília), resultado nos payouts lançados, equilíbrio pelo payout médio ("acima com 95% de confiança" só se o Wilson inferior passa), sequências, CSV (`;`, vírgula decimal, sem injeção de fórmula).
- **Lançamento manual** (secundário): ativo, direção, expiração, corretora, entrada (horário de Brasília), valor, payout, resultado opcional, setup, nota e print.
- **Importar histórico** (secundário, **sem credenciais**): colar a tabela copiada do histórico da corretora → parser genérico (tab, `;` ou 2+ espaços; datas dd/mm/aaaa, aaaa-mm-dd, dd.mm.aaaa; "R$ 1.234,56"; compra/call/alta…; WIN/ganho/+8,60…) → mapeamento de colunas salvo por corretora e usuário → prévia com erro por linha e duplicados (mesmo segundo + ativo + direção + valor, contra o próprio texto e o diário) → confirmar (o servidor revalida). Print do histórico (≤ 2 MiB, PNG/JPEG pelos bytes mágicos) guardado com as operações importadas; "leitura automática do print em breve".
- **Isolamento**: nenhuma rota de cliente recebe id de usuário; outra conta recebe 404. Contratos de repositório (dublê e PostgreSQL) com A × B, testes de rota e teste de integração com banco real (`test_diario_de_a_nunca_aparece_para_b_com_banco_real`).
- **LGPD e aprendizado**: a IA não aprende com diários (usa o modo sombra). Caixa de consentimento com texto LGPD; o admin vê só o agregado de quem consentiu, sem nenhum id, e grupos com menos de 5 usuários ficam ocultos (`/admin/diario`). "Apagar todo o meu diário" (`DELETE /api/diario`).

### 4. Gestão de risco (`/risco`)

Equilíbrio por payout (1/(1+r)) e resultado médio por operação; tamanho de posição = % fixo da banca (sugestão 1–2%), com **aviso explícito contra martingale**; stops de perda e de ganho do dia e "parar após N perdas seguidas" nas preferências; faixa de alerta no terminal e no diário quando atingidos (`GET /api/diario/risco`, dia em Brasília).

### 5. Polarium

`corretoras/regras.py`: `POLARIUM` com as mesmas regras da Exnova e `hipoteses` = todas as expirações; `PERFIS`/`perfil_corretora`. Seed na migração 0003; `GET/PUT /api/admin/corretoras/{corretora}/payout`; editor de payout com abas Exnova/Polarium e o aviso de hipótese. O diário aceita as duas corretoras.

## Decisões (rulings)

1. **Resultado `EMPATE`** em todo lugar novo e em `SinalHistorico` (o `TIE` do contrato nunca foi emitido: a rota devolvia `[]`); o frontend aceita os dois.
2. **Preço de referência × entrada liquidada**: o cartão mostra o preço que a IA mandou (fechamento do 1m da decisão); a liquidação usa a entrada simulada (1 s, decisão + 2 s, design §13.1). Os dois ficam gravados.
3. **SEM_DADO** só depois de 60 s sem o 1 s do vencimento (o 1 s pode chegar atrasado); antes disso o sinal espera.
4. **Um ativo por estratégia × ativo × expiração** no banco; para o público, um só por ativo × expiração (o segundo candidato público vira sombra).
5. **Decisão atrasada não é sinal**: minuto com mais de 45 s de atraso (fila acumulada depois de uma parada) só atualiza a janela.
6. **Situações** são estratégias só-sombra, nome `situacao:<variação>:<espelho>`, expiração 15 min; janela de 1.440 min (≥ 4 h de contexto do design).
7. **Campeão v2**: o motor só o usa com um preditor ao vivo injetado; ainda não existe preditor de produção (nem campeão). `/api/sinais` mantém o motivo "Modelo validado, mas o motor de sinais ao vivo ainda não está ativo" se um campeão aparecer sem preditor.
8. **Edição do "Entrei"**: 5 min a partir do registro (`editavel_ate`); lançamentos manuais e importados continuam editáveis (o resultado é declarado pelo usuário).
9. **Valor padrão do "Entrei"**: valor das preferências; senão banca × risco%; senão 0 (o diário avisa nas preferências).
10. **Prints no banco** (`BYTEA`, CHECK de tipo e tamanho), servidos só ao dono como anexo; sem biblioteca de OCR disponível: leitura automática adiada.
11. **Horários importados** são interpretados em Brasília (UTC−3 fixo, sem horário de verão desde 2019), como o eixo do gráfico.
12. **Agregado do admin**: mínimo de 5 usuários por grupo (ativo × expiração).
13. Upload do print como **corpo binário** (`Content-Type: image/png|jpeg`), sem `multipart` (evita nova dependência).

## Testes (saídas reais)

**Local** (sem FastAPI/SQLAlchemy/Redis; esses rodam no CI):

```
$ python -m pytest -q tests/unit/operacoes tests/unit/diario tests/unit/processos tests/unit/corretoras tests/unit/api
168 passed, 7 skipped
$ ruff check . && ruff format --check .   → All checks passed!
$ python -m mypy                          → Success: no issues found in 304 source files
```

**CI** (commit `1a47168`, run 46542504739 + Frontend 46542504642): todos os jobs verdes.

```
backend:    688 passed, 46 skipped — cobertura 97,29%
integracao: 45 passed (contratos de sinais e diário no PostgreSQL, migração 0003 sobe/desce,
            CHECKs de print e de modo, diário de A nunca aparece para B com banco real)
fumaca:     área de sinais vazia, diário e risco respondendo; motor_sinais e liquidador rodando
e2e-real:   login com 2FA → terminal real → "Entrei: Compra" com preço real da Binance → /diario
            mostra a operação → /admin/sombra → /risco (1 passed)
Frontend:   Vitest 34 arquivos, 163 testes; Lint 0 erros; Playwright 16 passed
            (diario.spec.ts, sombra.spec.ts novos)
```

## Correções da revisão independente do PR #21 (base `d3b2762`)

A revisão não achou nada crítico (sombra nunca chega ao cliente; diários isolados). Os testes foram enviados antes, num commit só de testes (`0d3810d`): CI vermelho (backend parou no mypy com as APIs novas inexistentes; integração 9 falhas + 7 erros; Vitest 10 falhas). Correções em `a92b2d3` e seguintes.

| # | Problema | Correção | Teste |
|---|---|---|---|
| 1 | Liquidação do modo sombra não seguia §9b.1 (15 min decidido às :41 mirava 01:00 e era aceito) | `operacoes/janela.plano_entrada` reusa `situacoes.simulacao` (`janela_valida`, `deslocamento_entrada` com a mesma semente); fora da grade → gravado já `FORA_DA_JANELA` (só sombra); entrada em decisão + 2..10 s gravada (`entrada_t`); recusa `FORA_DA_TOLERANCIA` (\|entrada − decisão\| > 0,5 × ATR14 de 1m, ATR na janela inteira) decidida logo depois da entrada (a recusa não ocupa a combinação); preços pela regra de 1 s da `SeriePrecos`; precedência SEM_DADO > tolerância > WIN/LOSS/EMPATE como `simular_eventos`. As recusas ficam fora das taxas | `test_janela_liquidacao.py` (plano igual à simulação, :41 fora, :45–:54 válidos, precedência), `test_motor.py::test_15_min_decidido_aos_41_vira_fora_da_janela_e_nao_ocupa`, `test_recusa_por_tolerancia_sai_logo_depois_da_entrada...` |
| 2 | Editar um "Entrei" já liquidado pela Binance mantinha o resultado velho | Mudar direção, entrada, expiração, ativo ou corretora com fonte `binance` apaga resultado, fonte, preço final e entrada da Binance (liquida de novo); resultado manual é mantido | `test_revisao.py::test_2_...` |
| 3 | Depois de 5 min não dava para corrigir o resultado | Resultado, nota, setup, print, corretora, valor e payout sempre; travam só `entrada_t`, `preco_entrada`, `direcao`, `simbolo`, `expiracao` do toque. Botões WIN/LOSS/Empate sempre na lista | `test_3_...`, `test_rotas_revisao.py::test_resultado_corrigivel...`, `revisao.test.tsx` #3 |
| 4 | Uma célula ruim derrubava a importação (500) | Cada célula em `try`; no máximo 18 dígitos; valor ≤ R$ 1 milhão; preço em (0, 10⁹]; datas 1970–2100 e `entrada_t ≥ 0`; `int()` só com dígitos limitados; o lote entra numa transação | `test_4_celula_ruim...` (7 casos reproduzidos: `1e999999`, 5.000 dígitos, ano 0001, R$ 2 milhões, preço de 40 dígitos, 30 dígitos, preço negativo), `test_4_importacao_grava_o_lote_numa_transacao` |
| 5 | Toque + importação contavam a mesma operação duas vezes | "Possível duplicada": mesmo ativo, direção e expiração a ±5 s (qualquer valor) só entra com confirmação da linha; botão desativado enquanto envia; trava por usuário (`pg_advisory_xact_lock`) cobrindo leitura + gravação | `test_5_...` (inclui duas importações simultâneas → só uma grava), contrato `lote_exclusivo_prints_orfaos_e_cota`, `revisao.test.tsx` #5 |
| 6 | Rotas novas sem limites | Prints: cota de 200 prints / 200 MB por usuário, 30 por hora (429), `DELETE /api/diario/prints/{id}`, apagar a operação apaga o print órfão, liquidador apaga órfãos com mais de 24 h, a tela de importação só envia o print ao confirmar. `/api/publico/estatisticas`: `GROUP BY` no banco, cache de 30 s, 60 pedidos/min por IP | `test_6_...`, `test_gc_de_prints_orfaos_no_liquidador`, `test_estatisticas_publicas_agregadas_com_cache_e_limite` |
| 7 | Estatísticas truncadas em silêncio (limite de linhas) | `/sombra/resumo` e as públicas agregadas no SQL: contagens com `GROUP BY`, últimos 100 com `row_number()` | contrato `resumo_agregado_no_banco_e_estatisticas_publicas` (memória e PostgreSQL) |
| 8 | Liquidação podia usar um 1 s defasado | Espera até 60 s pelo 1 s com `abertura + 1 s = vencimento`; depois prefere o fechamento do 1m que termina no vencimento, então o 1 s até 2 s antes; senão SEM_DADO. Vale também para o diário | `test_vencimento_espera_60s...`, `test_liquidador_espera_o_1s_exato_mesmo_com_um_1s_defasado` |
| 9 | Resultado numérico ambíguo na importação | Mapeamento pergunta "lucro líquido" ou "retorno bruto" (comparado ao valor apostado); sem isso um número nunca vira resultado (nunca 0 → EMPATE) | `test_9_...`, `revisao.test.tsx` #9 |

Menores: rearme auditado da estratégia desligada (`POST /api/admin/sombra/rearmar`, janela do monitor recomeça em `rearmado_em`); texto negativo só com o Wilson superior abaixo do equilíbrio ("Inconclusivo" quando cruza); equilíbrio pelo payout médio ponderado pelo valor; taxa da área de sinais rotulada "(n = X)"; "Entrei" desativado depois de `janela_ate`; `sinal_id` só guardado se for um sinal público visível ao usuário e na janela; a lista mostra o preço de entrada da Binance usado na liquidação; `Content-Type` do upload igual aos bytes mágicos; `ler_payout`: acima de 1 é porcentagem e a faixa aceita é 10%–100% ("2" é erro, não 0,02); linhas além de 2.000 contam em `ignoradas` e linhas em branco antes do cabeçalho são puladas; agregado do admin sem total com menos de 5 usuários; migração com índice em `print_id`, índice único parcial do público ativo por `(simbolo, expiracao_s)`, CHECK `janela_ate < vencimento_t` e de `entrada_t`, seed da Polarium idempotente; `motor_sinais` só avança a janela depois de processar e só então faz ACK (falha → relê os pendentes); ids de rota além do int64 → 422; acessibilidade (abas do diário como `tablist`/`tab`/`tabpanel`, uma região viva para os alertas do admin, `aria-label` nos botões da lista); calculadora de risco começa pelo diário (payout médio, taxa, banca e risco salvos) ou vazia, com aviso acima de 5%.

Pedido extra do cliente (resumo da análise): com `price_action.lateral` mas BOS recente ou tendência em ≥ 2 tempos gráficos, a frase é "Força de tendência baixa (ADX X) — movimento ainda sem confirmação" (e não repete "Tendência fraca"); "Mercado lateral" só sem BOS e sem tendência alinhada. Só template; o teste `test_resumo_nunca_inventa_numeros` ganhou esse caso (`test_lateral_com_tendencia_ou_bos_nao_diz_mercado_lateral`).

Diferença residual declarada em relação à simulação: ao vivo, um candidato que chega enquanto a mesma estratégia tem um sinal pendente não é gravado (a simulação o marca `IGNORADO_ATIVO`); as taxas não mudam. Um sinal recusado por tolerância antes do vencimento fica `FORA_DA_TOLERANCIA` mesmo que depois falte o preço do vencimento (a simulação diria `SEM_DADO`); os dois ficam fora da taxa.

## Adiado / próximos passos

- **Extensão do navegador** para importar o histórico da corretora com um clique: próximo passo, **depende da verificação dos termos de uso** da Exnova/Polarium.
- **Formato exato do histórico da Exnova**: `TODO(exnova)` em `diario/importacao.py` e fixture reservada `tests/unit/diario/fixtures/exnova_historico.txt` (teste marcado `skip`) até o cliente enviar uma amostra.
- **Leitura automática (OCR) do print**: sem biblioteca disponível; a tela diz "em breve".
- **Preditor ao vivo do modelo v2** (fs-2 com 1 s) para `EstrategiaCampeaoV2`: só faz sentido com um campeão aprovado (confirmatória a partir de 2027-02).
- `apertado` dos sinais ao vivo continua `null` (o limiar de 1 s por ativo ainda não foi calibrado ao vivo).
- Relatório semanal por e-mail/notificação (hoje só na página).
- Da revisão (não pedidos nesta passada): edição completa da operação na tela (hoje só resultado e print; o resto pela API), tela de gestão dos prints (lista/apagar fora da operação), limite de requisições geral por sessão nas rotas do diário (Fase 11 de segurança), `apertado` ao vivo.
