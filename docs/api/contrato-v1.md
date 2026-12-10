# Contrato da API v1 (backend ↔ frontend)

Fonte da verdade compartilhada entre o backend (FastAPI) e o frontend (Next.js). Mudanças neste arquivo exigem atualizar os dois lados. O esquema gerado do código fica em `docs/api/openapi-v1.json` (o CI confere que é igual ao código).

## Convenções

- Base: `/api`. JSON em UTF-8. Instantes em **milissegundos UTC** (`int`). Preços como **string decimal** (precisão preservada); valores de análise como `number` (`null` quando ainda não há histórico para calculá-los).
- Autenticação por **cookie de sessão** `sinais_sessao` (httpOnly, Secure, SameSite=Lax, Path=/). Mutações exigem o cabeçalho `X-CSRF-Token` igual ao cookie `sinais_csrf` (não httpOnly, para o JavaScript ler).
- Cookie **`sinais_dispositivo`** ("dispositivo confiável"; httpOnly, Secure, SameSite=Strict, Path=/api/auth, 90 dias): emitido em todo login bem-sucedido, assinado (HMAC) e amarrado ao e-mail. Quem o apresenta não é barrado pelo teto global de falhas do e-mail (ataque distribuído), só pelo bloqueio progressivo do próprio (e-mail, IP). Sobrevive ao logout.
- `Secure` vem de `SINAIS_COOKIE_SEGURO` (padrão `true`; `false` só no desenvolvimento, e a configuração de produção recusa).
- Erros: `{"erro": {"codigo": "texto_curto", "mensagem": "Texto para o usuário"}}`. A tela mostra `mensagem`; o código serve para decidir o comportamento.
- Toda rota de dados (fora de `/api/auth/*`, `/api/eu*` e `/api/publico/*`) exige sessão **e** assinatura ativa, checadas no servidor em cada requisição. Admin não precisa de assinatura.

### Códigos de status

| Status | Quando | `codigo` |
|---|---|---|
| `401` | sem sessão, sessão revogada/expirada/ociosa; login inválido | `sessao_invalida`, `credenciais_invalidas` (mensagem genérica, igual para e-mail inexistente), `totp_necessario`, `totp_invalido` |
| `402` | assinatura vencida ou inexistente (só rotas de dados) | `assinatura_vencida` |
| `403` | sem permissão; CSRF ausente/errado; ativo ou recurso fora do plano | `sem_permissao`, `csrf_invalido`, `ativo_nao_incluido`, `recurso_nao_incluido` |
| `404` | recurso inexistente | `nao_encontrado`, `ativo_desconhecido`, `analise_indisponivel`, `usuario_inexistente`, `plano_inexistente`, `assinatura_inexistente` |
| `409` | conflito de unicidade ou de estado | `email_em_uso`, `plano_existente`, `preco_indisponivel`, `edicao_encerrada` |
| `422` | validação (inclusive corpo ilegível ou aninhado demais) | `validacao`, `periodo_invalido`, `senha_fraca`, `senha_atual_incorreta`, `email_invalido`, `vencimento_invalido`, `plano_invalido`, `plano_inexistente`, `acao_invalida`, `layout_invalido`, `layout_grande`, `corretora_invalida`, `mapeamento_invalido`, `print_invalido`, `print_grande`, `cota_prints`; ids de rota além do int64 |
| `423` | login bloqueado (bloqueio progressivo, teto global ou conta bloqueada pelo admin) | `conta_bloqueada` |
| `429` | limite de tentativas (login por IP e por e-mail+IP, troca de senha por sessão) | `muitas_tentativas` |
| `500` | erro interno (nunca com detalhes) | `erro_interno` |

## Autenticação e conta

| Método e rota | Corpo | Resposta |
|---|---|---|
| `POST /api/auth/login` | `{email, senha, totp?}` | `200 {usuario: Usuario}` + cookies `sinais_sessao`, `sinais_csrf` e `sinais_dispositivo`. Admin sem `totp` → `401 totp_necessario`. Bloqueio progressivo por (e-mail, IP) a partir da 5ª falha (60 s, dobrando até 30 min); teto global por e-mail; IPv6 conta por bloco /64 |
| `POST /api/auth/logout` | — | `204` sempre (com ou sem sessão válida, com ou sem assinatura); com sessão válida exige CSRF e revoga a sessão |
| `GET /api/eu` | — | `200 Usuario`. Só exige sessão: funciona com assinatura vencida (a tela de assinatura usa) |
| `POST /api/eu/senha` | `{senha_atual, senha_nova}` (nova com 10 a 256 caracteres) | `204`; derruba as outras sessões. Até 5 tentativas por sessão a cada 15 min |
| `PATCH /api/eu/preferencias` | `{modo?: "essencial"\|"avancado", layout?: object}` | `200 Usuario`. `layout` é livre (definido pelo frontend), até 64 KiB e 16 níveis. Modo avançado fora do plano → `403 recurso_nao_incluido` |

`Usuario = {id, email, nome, papel: "cliente"|"admin", modo: "essencial"|"avancado", layout: object, assinatura: {plano: string|null, status: "ativa"|"vencida"|"bloqueada", vence_em: int|null}}` (`layout` é `{}` quando nada foi salvo). Chaves usadas pelo frontend em `layout` (objeto livre, até 64 KB): `desenhos`, `indicadores`, `configIndicadores`, `ima`, `favoritos`, `tempo`, `simbolo`, `hud` e, desde a fase 16, `simples` (boolean: Modo Simples ligado; ausente = Completo) e `avisarSinais` (boolean: avisar COMPRAR/VENDER no Modo Simples). `modo` (Essencial/Avançado) vale dentro do Completo e não muda.

## Mercado

| Método e rota | Resposta |
|---|---|
| `GET /api/ativos` | `[{simbolo: "BTCUSDT", nome: "Bitcoin", classe: "cripto", aberto: true, precisao_preco: 2, tick: "0.01"}]` — só os ativos do plano. `precisao_preco` = casas decimais do preço; `tick` = menor variação (string decimal) |
| `GET /api/candles?simbolo=BTCUSDT&tg=1m&ate=<ms>&limite=500` | `[{t, o, h, l, c, v, n, parcial}]` em ordem crescente, só candles fechados (oficiais). `tg ∈ 1m,3m,5m,15m,30m,1h,4h,1d,1w`. `limite ≤ 1500`. Semana começa segunda 00:00 UTC. Barras maiores que 1m são montadas com os minutos de 1m que existem: `n` = quantos (1 em 1m), `parcial` = `n` menor que o esperado (lacuna na coleta). Período sem nenhum minuto não vem: a lacuna aparece como diferença de `t` maior que a duração. **Paginação**: a página anterior é `ate=<t da primeira barra recebida>` (abertura `< ate`); vazio = não há mais histórico |
| `GET /api/ticker24h?simbolo=BTCUSDT` | `{simbolo, t, preco, abertura, maxima, minima, volume, variacao, variacao_pct}` — janela móvel dos últimos 1440 minutos (inclui o atual). Preços e volume em string decimal; `variacao_pct` com 2 casas (`"-1.25"`). `404 ticker_indisponivel` sem dados na janela |
| `GET /api/analise?simbolo=BTCUSDT` | `Analise` (abaixo) do último minuto fechado. `404 analise_indisponivel` enquanto o motor não publicou a primeira |
| `GET /api/camadas?simbolo=BTCUSDT&tg=1h` | `Camadas` (pivôs, BOS/CHoCH, zonas, regimes) calculadas **no tempo gráfico `tg`** (padrão `1m`; mesmos valores de `tg` do `/api/candles`), sobre os últimos 300 períodos. Causal: só períodos **encerrados** do próprio `tg` entram; os instantes (`t`, `t_origem`, `t_inicio`, `t_ini`, `t_fim`) são aberturas de candles desse tempo, então caem nas barras do gráfico em 1h, 1d etc. Sem dados: listas vazias. O campo `camadas` de `/api/analise` continua sendo o de 1m |
| `GET /api/sinais?simbolo=BTCUSDT` | `[Sinal]` das expirações do plano |
| `GET /api/sinais/historico?simbolo=&inicio=&fim=` | `[SinalHistorico]`. **`simbolo` é opcional**: sem ele, todos os ativos do plano do usuário (filtro "Todos" e resumo do Perfil); com ele, ativo fora do plano → `403`. `fim < inicio` → `422 periodo_invalido`. Vazio até o motor de sinais ao vivo gravar o primeiro |

Ativo desconhecido → `404 ativo_desconhecido`; fora do plano → `403 ativo_nao_incluido`.

`Sinal = {expiracao: "1m"|"5m"|"15m"|"30m"|"60m", direcao: "COMPRA"|"VENDA"|"AGUARDAR", probabilidade: number|null, n_validacao: int|null, motivo: string, janela_ate: int|null, invalidacao: string|null, modelo: string|null, tolerancia_preco: number|null, preco_referencia: string|null, vencimento_t: int|null}`. `tolerancia_preco` (k × ATR, em preço) e `preco_referencia` (string decimal) descrevem a janela de entrada (design §12.6); são `null` enquanto a direção for `AGUARDAR`. `vencimento_t` (ms, relógio do servidor; opcional, `null` em `AGUARDAR`) é o vencimento do sinal; o Modo Simples mostra "vence HH:MM" só quando ele vem.

`SinalHistorico = {id, simbolo, expiracao, direcao, gerado_em, preco_referencia, resultado: "WIN"|"LOSS"|"EMPATE"|"SEM_DADO"|null, apertado: bool|null, estrategia?, janela_ate?, vencimento_t?, preco_entrada?, preco_final?}` (acréscimos opcionais da área de sinais; `resultado` usa `EMPATE` desde a Fase 11 — `TIE` nunca chegou a ser emitido). Só sinais **públicos**; os do modo sombra ficam no admin.

`Analise = {simbolo, t, preco, tendencia: {"1m"|"5m"|"15m"|"1h": -1|0|1}, forca_tendencia: number|null (ADX), regioes: {resistencia: {preco, distancia_atr, toques}|null, suporte: {...}|null}, estrutura: {ultimo_evento: "BOS_ALTA"|"BOS_BAIXA"|"CHOCH_ALTA"|"CHOCH_BAIXA"|null, topo: number|null, fundo: number|null}, volume: {relativo, pressao_compradora}, indicadores: {rsi, macd_hist, estoc_k, bb_pct, atr}, price_action: {impulso, desaceleracao, lateral: bool}, resumo: string[]}`

**Campo opcional `camadas` (HUD, adicionado de forma retrocompatível; `null` quando a análise não traz candles).** Alimenta as camadas do gráfico, calculadas pelas mesmas funções do motor (`pivos`, `estrutura`, `Niveis`) e só com dados já confirmados (sem vazamento do futuro). Todos os instantes em ms UTC, do candle de 1m:

`camadas = {pivos: [{t, preco, rotulo: "HH"|"HL"|"LH"|"LL"}], eventos: [{tipo: "BOS"|"CHOCH", sentido: 1|-1, preco, t_origem, t}], zonas: [{tipo: "oferta"|"demanda", de, ate, toques, forca: "fraca"|"moderada"|"forte", t_inicio}], regimes: [{t_ini, t_fim, tendencia: 1|-1}]}`

`pivos`: `t` é o candle do pivô (não o da confirmação). `eventos`: linha do nível rompido de `t_origem` (pivô) até `t` (rompimento). `zonas`: faixa de preço (±0,25 ATR em torno do nível), só com 2+ toques, até 3 por lado; `forca` forte >= 4 toques, moderada 3, fraca < 3. `regimes`: faixas de tendência (HH/HL = 1, LH/LL = -1); lateral não gera faixa. Listas limitadas (40 pivôs, 24 eventos, 24 regimes) e ordenadas no tempo.
**Acréscimos da Fase 14 (todos opcionais; payloads antigos continuam válidos):**
- `Analise.forca_tendencia_tempo: "1m"|"5m"|"15m"|"1h"` (padrão `"1m"`): tempo gráfico do ADX de `forca_tendencia`.
- `Analise.volume.parcela_compradora: number|null` (0 a 1; 0,5 = equilíbrio) = `(pressao_compradora + 1) / 2`. **`volume.pressao_compradora` continua sendo o SALDO da agressão, de -1 a +1** (nome histórico, mantido por compatibilidade): não é uma porcentagem e pode ser negativo. A tela mostra a parcela (0–100%, linha em 50%), nunca o saldo.
- `Analise.estrutura.evento_ha_min: int|null`: minutos de 1m desde o último BOS/CHoCH.
- `Analise.indicadores.atr_15m: number|null`: ATR(14) do 15m em preço.
- `Analise.regioes.faixa: {inferior, superior, largura_atr_15m, toques_inferior, toques_superior}|null`: suporte e resistência a ≤ 0,5 ATR(15m) um do outro formam uma **faixa de consolidação** (a tela mostra uma linha só, não dois "difícil de romper"). A fusão de pivôs em `analise/regioes.py` não mudou (tolerância 0,5 ATR de 1m; mudar alteraria as features `fs-1` dos modelos congelados).
- `Analise.price_action.fase: string|null`: impulso e desaceleração numa frase ("Impulso forte perdendo força"). `desaceleracao < 0` = perdendo força.
- `Analise.leitura: Leitura|null` (**Leitura da IA**, descritiva, nunca um sinal): `{vies: "comprador"|"vendedor"|"neutro", forca: "fraco"|"moderado"|"forte", contexto: "tendencia"|"lateral"|"zona_de_decisao"|"exaustao", pontuacao: -1..1, pontos_a_favor: string[], pontos_contra: string[], o_que_esperar: string, nivel_de_confianca_da_leitura: "baixa"|"media"|"alta", sinais_concordantes, sinais_considerados, aviso: "Leitura descritiva — não é sinal", alinhamento: "a_favor"|"contra"|"neutro"|null, contra_tendencia_maior: bool}`. `alinhamento` compara o viés da leitura com o viés do 4h/1D (`Analise.contexto_maior`); `null` sem dados de 4h/1D. Leitura **contra** o 4h/1D: `contra_tendencia_maior = true` e um ponto "contra a tendência maior". São marcas descritivas: **não alteram** a pontuação, o viés nem o nível de confiança (nenhum peso está validado). Contexto descritivo, sem probabilidade. O nível de confiança mede só a concordância entre os sinais da leitura; **não é probabilidade de acerto**. Pesos e limiares: `backend/src/sinais/analise/leitura.py` (de exibição, não validados). Os números dos textos vêm da própria `Analise`. A regra do AGUARDAR não muda: `/api/sinais` segue como está.
- `Leitura.condicao: Condicao|null` (**semáforo de condição**, o cartão fixo da Leitura da IA; descritivo, nunca sinal): `{estado: "condicao_de_alta"|"condicao_de_baixa"|"esperar"|"sem_condicao", rotulo: "CONDIÇÃO DE ALTA"|"CONDIÇÃO DE BAIXA"|"ESPERAR"|"SEM CONDIÇÃO", subtitulo, motivo (uma linha), o_que_esperar, faixa_preco: {suporte, resistencia, suporte_toques, resistencia_toques, preco_pct, suporte_pct, resistencia_pct, situacao: "dentro"|"acima"|"abaixo"}|null, regua: [{tempo: "1m"|"5m"|"15m"|"1h"|"4h"|"1D", direcao: "alta"|"baixa"|"lateral"|"sem_dados", peso: "maior"|"menor"}] (4h e 1D = "maior"), expiracao: {faixa: "5–15 min", estado, texto}, checklist: [{id: "contexto_maior"|"tendencia_15m"|"rompimento"|"volume"|"cinco_alinhado", rotulo, ok: true|false|null}] (null = sem dados), falta: string[], niveis: {itens: [NivelReferencia], sem_dados: bool, aviso: "Níveis de estrutura — não são sinal nem garantia"}, nota, detalhes: {regioes, estrutura, volume_fluxo, pullback}, aviso}`. Regras (`backend/src/sinais/analise/condicao.py`, de exibição, não validadas): **SEM CONDIÇÃO** só para dados insuficientes (sem 4h/1D, sem o 15m ou sem o 5m); **CONDIÇÃO DE ALTA/BAIXA** quando os cinco itens do checklist estão ✓ (4h/1D, tendência 15m, rompimento de BOS/CHoCH de até 15 min, volume relativo acima de 1,0, 5m alinhado ao 15m) e a leitura não é contra o 4h/1D; **ESPERAR** em todo o resto (é um resultado válido). Sem probabilidade, taxa de acerto ou ordem de entrada.
- `NivelReferencia` (dentro de `Condicao.niveis.itens`): `{papel: "zona"|"confirmacao"|"invalidacao"|"acima"|"abaixo", rotulo, de, ate|null (faixa de preços), origem, texto, distancia (preço), distancia_atr (ATR 1m)|null, toques|null, rompido_ha_min|null}`. Preços arredondados às casas do ativo. Baixa: zona = candidato mais perto acima do preço (resistência, topo da faixa, nível do último BOS/CHoCH de baixa, zona de Fibonacci 38,2%–61,8% de pullback de baixa), confirmação = suporte abaixo, invalidação = nível estrutural acima da zona; alta = espelho; ESPERAR = "acima de X: condição de alta" / "abaixo de Y: condição de baixa" (bordas da faixa ou regiões); SEM CONDIÇÃO = sem níveis. Nível ausente é **omitido**, nunca inventado. A API não guarda o instante do último toque de regiões e Fibonacci (`rompido_ha_min` só existe para o nível de um BOS/CHoCH). Níveis de estrutura: não são sinal nem garantia.
- `Analise.amplitude: AmplitudeProximoCandle|null` (**amplitude esperada do próximo candle**, só magnitude; `null` = sem 2 dias de histórico, o painel mostra "sem dados"): `{itens: [{tempo: "1m"|"5m"|"15m", amplitude: Quantis, faixa: Quantis, regime: "baixa"|"normal"|"alta", percentil_volatilidade, cobertura: {amostras, acerto|null, acerto_faixa|null, calibrado, janela_dias: 30, minimo_amostras: 300, texto}, texto}], limiar_empate: 5|0.5|null, aviso}` com `Quantis = {q10, q25, q50, q75, q90}` em preço: `amplitude` = |fechamento − abertura| e `faixa` = máxima − mínima; `q50` é a amplitude esperada, [q25, q75] o intervalo de 50% e [q10, q90] o de 80%. Modelo em `backend/src/sinais/analise/amplitude.py` (sazonalidade por hora UTC + EWMA λ = 0,94 de retornos de 1m, quantis dos resíduos padronizados do histórico de treino; regime por percentil: ≤ 25 baixa, ≥ 75 alta). **Cobertura ao vivo:** cada previsão (emitida na abertura de cada candle alinhado) é guardada e, ao fechar, registra se a amplitude (e a faixa) caiu no intervalo de 80%; `cobertura.acerto` é a taxa dos últimos 30 dias e `calibrado` só vale com 300 amostras ou mais (senão `texto` = "calibrando (n<300)"). **Nunca traz direção nem probabilidade.** Quando o ESPERAR tem amplitude mediana de 5m ≤ 2× `limiar_empate` (US$ 5 no BTC, US$ 0,50 no ETH), `Condicao.motivo` ganha "Movimento esperado pequeno — fechamento perto da entrada."
- `Analise.sinal_validado: {aprovada: bool, estrategias: string[]}|null` (só em `GET /api/analise`; o canal ao vivo `analise:SIMB` não o traz): estado **real** de aprovação, `aprovada = true` quando há campeão aprovado no registro de modelos para alguma expiração do plano. O painel mostra "Nenhuma estratégia aprovada ainda" só com `aprovada = false`; `null` = "sem dados".
- Cópia do pullback: o recuo só é "perto de N%" quando está a menos de 5 pontos percentuais do nível de Fibonacci; senão "recuo raso (X%), abaixo de 23,6%", "recuo de X%, entre A% e B%" ou "recuo fundo (X%), acima de 78,6%".
- `Analise.contexto_maior: ContextoMaior|null` (descritivo): `{vies: "alta"|"baixa"|"neutro"|"sem_dados", pontuacao: -1..1, h4: ViesMaiorTempo|null, d1: ViesMaiorTempo|null, aviso}`; `ViesMaiorTempo = {tempo: "4h"|"1d", vies: "alta"|"baixa"|"neutro"|null, estrutura: -1|0|1, medias: -1|0|1, inclinacao_atr, candles}`; `incompleto: bool` avisa que faltam períodos nos agregados. Estrutura (HH/HL, LH/LL) + EMAs + inclinação, só períodos fechados; 4h pesa 0,6 e 1D, 0,4. Usa os agregados contínuos `candles_4h`/`candles_1d` quando o motor os recebe; senão agrega os 1m da janela (o 1D pode ficar `null` por falta de histórico). Regra em `backend/src/sinais/analise/mtf.py` (de exibição, não validada).
- `Analise.pullbacks: PullbackAnalise[]` (descritivo, 0 a 3 itens: 1m, 5m, 15m): `{tempo, direcao: "alta"|"baixa" (do impulso), t_inicio, t_fim, preco_inicio, preco_fim, tamanho_atr, retracao, retracao_max, fib_proxima, fib_distancia, estado: "impulso"|"em_pullback"|"gatilho"|"retomou", t_gatilho, rotulo: "pullback 38% de alta", alinhamento}`. Perna por pivô confirmado e ATR, recuo em fração da perna, nível de Fibonacci mais próximo (23,6/38,2/50/61,8/78,6) e gatilho de continuação (fechamento rompe a microestrutura do recuo). **Não é sinal nem probabilidade**: a hipótese está pré-registrada em `docs/pesquisa/preregistro-pullback-mtf.md` e não foi validada. Regra em `analise/pullback.py`.
- `Analise.camadas.consolidacoes: ConsolidacaoCamada[]` (5m e 15m): `{tipo: "consolidacao", topo, base, t_inicio, status: "ativa"|"rompida", tempo, duracao_candles, toques_topo, toques_base, largura_atr, contracao_atr, comprimida, rompimento: "alta"|"baixa"|null, t_rompimento}`. Os cinco primeiros campos seguem o formato `ConsolidacaoAnalise` que o frontend do gráfico espera. Regra em `analise/consolidacao.py`; descritivo.

### Situação agora (Fase 14)

| Método e rota | Resposta |
|---|---|
| `GET /api/situacoes?simbolo=BTCUSDT` | `SituacoesAgora = {simbolo, t, itens: [SituacaoAtiva], aviso: "Descritivo — não é sinal"}`, as situações S1–S8 (incl. S3b, S6a) dos últimos 15 min sobre os candles fechados. **Só planos com modo avançado** (`403 recurso_nao_incluido` fora dele). Ativo fora do plano → `403 ativo_nao_incluido`. Sem situação: `itens: []` |

`SituacaoAtiva = {variacao, nome, aponta_para: "alta"|"baixa", fundamento: string, decisao_t, ha_min, nivel: number|null, conflito: bool, confluencias: int, historico: HistoricoSituacao|null}`. `HistoricoSituacao = {rotulo: "Histórico fora da amostra — não validado", expiracao: "15m", n, taxa, wilson_inf, wilson_sup, ponto_equilibrio, elegivel}`: resultado da Fase 6c (camada A, 15 min), de `situacoes/historico_6c.json`. Nenhuma situação passou nos critérios; não há botão nem texto de compra/venda.

### Derivativos da Binance Futures (Fase 18b)

| Método e rota | Resposta |
|---|---|
| `GET /api/derivativos?simbolo=BTCUSDT` | `DerivativosFuturos = {simbolo, t, funding, liquidacoes, open_interest, long_short, aviso}`; só leitura, dados de mercado (iguais para todos; nada de usuário). **Só planos com modo avançado** (`403 recurso_nao_incluido`); ativo fora do plano → `403 ativo_nao_incluido`; desconhecido → `404 ativo_desconhecido`. Sem sessão → `401`. |

Cada bloco é **`null`** quando não há dado recente (coletor parado, Binance bloqueada): o cliente mostra "Sem dados da Binance Futures no momento" e nunca preenche com valor inventado. Limites de idade: `funding` e `liquidacoes` 60 s (o mark price de 1 s prova que a conexão do coletor está viva; "nenhuma liquidação" é `itens: []`, não `null`), `open_interest` 3 min, `long_short` 15 min (e carimbo de até 30 min).

- `funding = {taxa, proximo_ms, faltam_s, atualizado_ms, atualizado_ha_s}`: `taxa` é fração (0,0001 = 0,01%), estimada, do mark price.
- `liquidacoes = {itens: [{t, lado: "long"|"short", preco, qtd, valor_usd}], h1, h24, atualizado_ms, atualizado_ha_s}`: `lado` é a **posição liquidada** (ordem SELL liquida um long); até 30 itens, mais recentes primeiro; `h1`/`h24 = {long_usd, short_usd, n_long, n_short, janela_s, cobertura_s}` (preço × quantidade). `cobertura_s < janela_s` = total **parcial**: a coleta só estava viva nos últimos `cobertura_s` segundos da janela (início = primeiro mark price gravado na janela); o cliente mostra "parcial (últimos X min)".
- `open_interest = {valor, variacao_1h_pct, variacao_24h_pct, atualizado_ms, atualizado_ha_s}`: `valor` em contratos do ativo-base; a variação é `null` sem amostra a até 10 min (1 h) ou 30 min (24 h) do instante-alvo.
- `long_short = {top_posicoes, contas, taker_compra_venda, carimbo_ms, atualizado_ms, atualizado_ha_s}`: razões de 5 min (maiores traders, todas as contas, volume taker de compra ÷ venda).

Sem WebSocket: o cliente consulta a cada 5 s, só com a aba visível, o dock aberto e o plano com acesso (não conta no limite de 20 canais). O servidor guarda o resultado por ativo por 2,5 s (compartilhado entre usuários) e limita a 60 pedidos por minuto por usuário (`429 muitas_tentativas`). Fonte: tabelas `futuros_*` da migração 0011, gravadas pelo `coletor_futuros`.

### Alertas do usuário (Fase 14)

Definições guardadas por usuário (isoladas: o id de outro usuário dá `404 alerta_desconhecido`); a avaliação roda no navegador com a aba aberta (toast, som e Notification API). Web push fica para depois da hospedagem online.

| Método e rota | Corpo | Resposta |
|---|---|---|
| `GET /api/alertas` | — | `[Alerta]` do próprio usuário |
| `POST /api/alertas` | `{simbolo, tipo: "preco"\|"situacao"\|"regiao"\|"rompimento", parametros}` | `201 Alerta`. `preco`: `{nivel > 0, sentido: "acima"\|"abaixo"}`; `regiao`: `{margem_atr?: 0,1–3}` (região de ≥ 3 toques); `situacao`: `{variacao?: S1..S8\|null}`; `rompimento`: `{}`. Parâmetros inválidos → `422`; ativo fora do plano → `403`; mais de 30 ativos → `409 limite_alertas`; mais de 60 criações por hora → `429 limite_taxa` |
| `POST /api/alertas/{id}/disparado` | — | `200 Alerta` com `disparado_em`; o de preço desativa (`ativo: false`), os demais continuam |
| `DELETE /api/alertas/{id}` | — | `204` |

`Alerta = {id, simbolo, tipo, parametros, ativo, criado_em, disparado_em|null}`.

### Mente da IA (Fase 14, só admin)

Operações de **paper trading** da IA (sinais não validados): nunca aparecem para clientes (`ia_trader/visibilidade.py`; hoje só admin, e só mudaria com uma estratégia aprovada no registro). Todas exigem admin (`403` para cliente, `401` sem sessão).

| Método e rota | Resposta |
|---|---|
| `GET /api/admin/ia/feed?simbolo=&limite=100` | `[PensamentoIA]`: `{t, simbolo, decisao: "opera"\|"observa"\|"veta", direcao: -1\|0\|1, pontuacao, limiar, pesos_versao, contexto, razoes: [{id, texto, sinal, forca, peso, contribuicao}], texto}` |
| `GET /api/admin/ia/operacoes?limite=200` | `[OperacaoIA]`: decisão, entrada pelo tick (`preco_entrada_tick`), vencimento, `resultado` (liquidado pelo liquidador), `p_prevista` e `pontuacao` **de antes** da operação, razões |
| `GET /api/admin/ia/estatisticas` | acerto **prequencial** (cada operação pontuada pelos pesos de antes dela): `{n, wins, taxa, wilson_inf, wilson_sup, equilibrio, brier, por_razao, por_combinacao, aviso}` |
| `GET /api/admin/ia/pesos?limite=100` | histórico versionado dos pesos e do limiar, com data e motivo |

Canal WebSocket `situacoes:SIMB` (ver "Tempo real"): mesma regra do plano.


`resumo` traz frases curtas montadas por template só a partir desses números (ex.: "Tendência de alta em 15m e 1h", "Preço a 0,4 ATR de uma resistência tocada 5 vezes"). Nenhum número é inventado; tempo gráfico sem histórico aparece como "Sem dados de tendência em …".

**Enquanto nenhum modelo estiver aprovado**, `/api/sinais` devolve `AGUARDAR` em todas as expirações, com `motivo: "Nenhum modelo validado para esta expiração"` e `probabilidade: null`. Quando existir um sinal **público** (estratégia aprovada, não desligada) ainda antes do vencimento, a linha da expiração vira `COMPRA`/`VENDA` com `janela_ate`, `preco_referencia`, `tolerancia_preco` e `modelo` = nome da estratégia. Sinais do modo sombra nunca aparecem em `/api/sinais`.

### Área de sinais (Fase 11)

| Método e rota | Resposta |
|---|---|
| `GET /api/sinais/area?simbolo=&limite=100` | `[SinalAoVivo]` **públicos** (ativos e liquidados), do mais novo para o mais antigo; `simbolo` opcional (sem ele: os ativos do plano); só as expirações do plano. Vazio até haver estratégia aprovada |

`SinalAoVivo = {id (UUID v7), estrategia, simbolo, expiracao, direcao: "COMPRA"|"VENDA", modo: "sombra"|"publico", decisao_t, janela_ate, preco_referencia: string, tolerancia: string|null, vencimento_t, entrada_t, preco_entrada: string|null, preco_final: string|null, resultado: "WIN"|"LOSS"|"EMPATE"|"SEM_DADO"|"FORA_DA_JANELA"|"FORA_DA_TOLERANCIA"|null, liquidado_em: int|null}`.

Regras de liquidação = as **pré-registradas** do motor de situações (§9b.1, `situacoes.simulacao`): vencimento mirado na decisão e válido só se `vencimento − decisão ≤ grade` (15 min: decisões de :45 a :54 para o vencimento de :00), senão `FORA_DA_JANELA` (gravado já liquidado, só em sombra); `entrada_t` = decisão + 2..10 s (hash da decisão), preço pela regra de 1 s da `SeriePrecos`; `FORA_DA_TOLERANCIA` se |entrada − decisão| > `tolerancia` (0,5 × ATR14 de 1m), decidido logo depois da entrada; `preco_final` = fechamento do 1 s que termina **exatamente** no vencimento (espera até 60 s; depois, o fechamento do 1m que termina nele, o 1 s até 2 s antes ou `SEM_DADO`). Só WIN/LOSS entram nas taxas; empate, `SEM_DADO` e as duas recusas são contados à parte. `preco_referencia` é o preço que a IA mandou (fechamento do 1m da decisão).

## Diário de operações (Fase 11)

Do próprio usuário (sessão + assinatura; mutações com CSRF). Nenhuma rota recebe id de usuário; a operação ou o print de outro usuário responde `404 nao_encontrado`. **Nunca** se pede ou guarda credencial de corretora.

| Método e rota | Corpo | Resposta |
|---|---|---|
| `POST /api/diario/entrei` | `{simbolo, direcao: "COMPRA"\|"VENDA", expiracao, sinal_id?}` | `201 Operacao`. `sinal_id` só é guardado se for um sinal público visível ao usuário (mesmo ativo, expiração do plano e direção) e ainda dentro da janela; senão fica `null`. Um toque: `entrada_t` = relógio do servidor, `preco_entrada` = último preço ao vivo (≤ 15 s; senão `409 preco_indisponivel`), corretora/payout/valor das preferências, vencimento pela regra da corretora. Ativo fora do plano → `403` |
| `GET /api/diario/operacoes?inicio=&fim=` | — | `[Operacao]` (mais nova primeiro) |
| `POST /api/diario/operacoes` | `{simbolo, direcao, expiracao, corretora: "exnova"\|"polarium", entrada_t, valor_centavos, payout (0–1], preco_entrada?, resultado?, nota? (≤ 500), setup? (≤ 60), print_id?, sinal_id?}` | `201 Operacao` (lançamento manual). Entrada no futuro (> 60 s) → `422 validacao`; ativo fora da V1 → `422 ativo_desconhecido`; corretora → `422 corretora_invalida` |
| `PATCH /api/diario/operacoes/{id}` | campos a mudar; `resultado: null` devolve à liquidação automática | `200 Operacao`. Resultado, nota, setup, print, corretora, valor e payout: sempre. Origem `toque`: `entrada_t`, `preco_entrada`, `direcao`, `simbolo` e `expiracao` só até 5 min depois do registro (`409 edicao_encerrada`). Mudar direção, entrada, expiração, ativo ou corretora de uma operação liquidada pela Binance apaga o resultado (liquida de novo) |
| `DELETE /api/diario/operacoes/{id}` | — | `204`; o print dela é apagado quando nenhuma outra operação o usa |
| `DELETE /api/diario` | — | `200 {apagadas}`: apaga operações, prints e preferências (LGPD) |
| `GET /api/diario/estatisticas?inicio=&fim=` | — | `ResumoDiario` |
| `GET /api/diario/relatorio-semanal` | — | `{inicio, fim, resumo: ResumoDiario, anterior: ResumoDiario}` (semana de segunda 00:00 em Brasília) |
| `GET /api/diario/risco` | — | `{dia_inicio, operacoes_dia, resultado_dia_centavos, perdas_seguidas, stop_perda_atingido, stop_ganho_atingido, pare_por_hoje, mensagens: string[]}` |
| `GET /api/diario/preferencias` · `PUT` | `{corretora, payout?, valor_centavos?, banca_centavos?, risco_pct (0–10], stop_perda_centavos?, stop_ganho_centavos?, max_perdas_seguidas (0–20), consentimento_dados}` | `Preferencias` (+ `consentimento_em`, `mapeamentos` por corretora) |
| `POST /api/diario/importar/previa` | `{corretora, texto (≤ 200 KB), mapeamento: {colunas: {horario, ativo, direcao, valor, expiracao?, resultado?, payout?, preco_entrada?: índice}, cabecalho, expiracao_padrao?, resultado_tipo?: "lucro_liquido"\|"retorno_bruto"}, print_id?, confirmar?: [numero]}` | `{linhas: [{numero, colunas, valida, erros, duplicada, possivel_duplicada, dados}], validas, invalidas, duplicadas, possiveis_duplicadas, excedentes}`. Salva o mapeamento da corretora. Mapeamento sem coluna obrigatória → `422 mapeamento_invalido`. Cada célula ruim vira erro da linha (nunca 500): valor até R$ 1 milhão, preço até 10⁹, datas de 1970 a 2100, no máximo 18 dígitos. Resultado numérico só com `resultado_tipo` (sem ele, só palavras: WIN, perda, empate…). Payout 10%–100% (acima de 1 é porcentagem). `possivel_duplicada`: mesmo ativo, direção e expiração a até 5 s de uma operação já registrada (ex.: "Entrei"), qualquer valor; só entra com o número da linha em `confirmar`. Linhas em branco puladas; o cabeçalho é a primeira não vazia; `excedentes` = linhas além de 2.000 |
| `POST /api/diario/importar` | o mesmo corpo | `{importadas, ignoradas}`: revalida no servidor e grava, numa transação com trava por usuário (`pg_advisory_xact_lock`), só as linhas válidas, não duplicadas e as possíveis duplicadas confirmadas; `ignoradas` inclui os excedentes |
| `POST /api/diario/prints` | bytes da imagem, `Content-Type: image/png` ou `image/jpeg` | `201 {id, tipo, tamanho, criado_em}`. Tipo conferido pelos bytes mágicos e igual ao `Content-Type` declarado (`422 print_invalido`); > 2 MiB → `422 print_grande`; mais de 30 por hora → `429 muitas_tentativas`; cota de 200 prints ou 200 MB por usuário → `422 cota_prints`. Prints sem operação há 24 h são apagados pelo liquidador |
| `DELETE /api/diario/prints/{id}` | — | `204`; as operações que o usavam ficam sem print |
| `GET /api/diario/prints` · `GET /api/diario/prints/{id}` | — | lista; a imagem com `Content-Disposition: attachment`, `nosniff`, `Cache-Control: private, no-store` |
| `GET /api/diario/exportar.csv` | — | CSV `;` com vírgula decimal; texto começado por `= + - @` ganha `'` (sem injeção de fórmula) |

`Operacao = {id, simbolo, direcao, expiracao, corretora, entrada_t, vencimento_t, preco_entrada, valor_centavos, payout, origem: "toque"|"manual"|"importado", nota, setup, sinal_id, print_id, resultado, resultado_fonte: "binance"|"manual"|null, preco_entrada_binance, preco_final, lucro_centavos, criado_em, editavel_ate: int|null}`. Sem resultado manual, o liquidador grava o resultado no vencimento pela Binance (preço de 1 s na entrada e no vencimento): a tela mostra "resultado pela Binance; a corretora pode diferir". `lucro_centavos` = `valor × payout` (WIN), `−valor` (LOSS), 0 (EMPATE/SEM_DADO/pendente).

`ResumoDiario = {n, win, loss, empate, sem_dado, pendentes, taxa, wilson_inf, wilson_sup, lucro_centavos, apostado_centavos, payout_medio, equilibrio, acima_do_equilibrio, maior_seq_win, maior_seq_loss, seq_atual, por_expiracao, por_hora, por_dia_semana, por_setup}`; cada recorte é `[{chave, n, win, loss, taxa, wilson_inf, wilson_sup, lucro_centavos}]` (hora e dia em Brasília). Taxa = WIN/(WIN+LOSS) com Wilson 95%.

## Tempo real

`GET /api/ws` (WebSocket, mesma sessão por cookie). No desenvolvimento, conecte pelo mesmo host do frontend (`ws://localhost:3000/api/ws`, repassado pelo Next) ou direto em `ws://localhost:8000/api/ws` — sempre `localhost`, nunca `127.0.0.1`: o cookie é do host `localhost` e, sem ele, o servidor fecha com `4401` em laço.

O cliente envia `{"acao": "assinar", "canal": ...}` e `{"acao": "cancelar", "canal": ...}` (texto até 512 bytes). Canais:

| Canal | `dados` | Ao assinar (snapshot) |
|---|---|---|
| `candles:SIMB:TG` | `{t, o, h, l, c, v, fechado: bool}`; com `fechado: true`, também `n` e `parcial` | a vela em formação, se houver |
| `preco:SIMB` | `{preco, t}` (último negócio) | o último preço, se houver |
| `ticker:SIMB` | o mesmo objeto de `/api/ticker24h`, no máximo 1 vez por segundo | o valor atual, se houver |
| `situacoes:SIMB` | `SituacoesAgora` a cada fechamento de 1m (Fase 14); só plano com modo avançado (senão `{canal, erro: {codigo: "recurso_nao_incluido"}}`) | o último valor, se houver |
| `analise:SIMB` | `Analise` | a última análise, se houver |
| `livro:SIMB` | `{t, bids: [[preço, qtd], ...], asks: [[preço, qtd], ...]}`: até **20 níveis** por lado, em texto, `bids` do maior ao menor preço e `asks` do menor ao maior; `t` = recebimento no servidor (ms). No máximo **1 mensagem a cada 250 ms** por ativo (a mais recente). Só plano com modo avançado (senão `recurso_nao_incluido`) | o último livro, se houver |
| `negocios:SIMB` | **lista** de `{id, t, p, q, lado: "compra"\|"venda"}` (aggTrade; `lado` = o do agressor). Depois da foto, lotes enviados a cada 250 ms só com os negócios novos. Só plano com modo avançado | os últimos 50 negócios |
| `sinais:SIMB` | a lista de `/api/sinais` (filtrada pelas expirações do plano) | a lista atual |

`livro:` e `negocios:` contam no limite de **20 canais** por conexão (`limite_canais`), como os demais.

O servidor envia `{"canal": ..., "dados": ...}`.

- **`fechado: false`**: vela em formação montada negócio a negócio (aggTrade da Binance, igual à Binance: abertura = primeiro negócio, fechamento = último, máxima/mínima, volume = soma). Sai no máximo **uma vez a cada 100 ms** por canal (coalescida: vale o valor mais recente), só nos canais com assinantes. Serve só para o gráfico.
- **`fechado: true`**: a barra fechada **oficial**, com `n` e `parcial` (mesma regra do `/api/candles`). Em `1m`, é o candle oficial da Binance (o mesmo do banco; `n = 1`). Em 3m..1w, sai quando o período termina, somando os 1m oficiais que existem; se faltar o último minuto (lacuna), sai quando chega o primeiro minuto do período seguinte, com `parcial: true`. Chega 1–2 s depois da virada, quando já pode ter havido `fechado: false` da barra seguinte: o cliente deve substituir a barra de mesmo `t` (não só a última). A vela em formação de 5m, 1h, 1w… soma os 1m oficiais do período + os negócios dos minutos abertos.
- Ao (re)assinar, o servidor manda o snapshot; depois de uma reconexão o cliente recarrega o REST.

Erros sem fechar a conexão:

- `{"erro": {"codigo": "mensagem_invalida", "mensagem": ...}}` — mensagem fora do formato, canal ou ativo desconhecido.
- `{"canal": ..., "erro": {"codigo": "ativo_nao_incluido", ...}}` — ativo fora do plano (também quando o plano muda com a conexão aberta: o canal é cancelado).
- `{"canal": ..., "erro": {"codigo": "limite_canais", ...}}` — no máximo **20 canais** por conexão.

Códigos de fechamento: `4401` sessão revogada ou expirada (não reconectar), `4402` assinatura vencida (não reconectar), `4403` origem (`Origin`) não permitida (`SINAIS_ORIGENS_PERMITIDAS`). Sessão e assinatura são conferidas na conexão, em cada `assinar` e a cada 5 s.

## Administração (papel `admin`, 2FA obrigatório)

| Método e rota | Corpo / uso | Resposta |
|---|---|---|
| `GET /api/admin/usuarios?busca=&status=` | busca por nome ou e-mail; `status ∈ ativo, bloqueado, desativado` | `[UsuarioAdmin]` |
| `POST /api/admin/usuarios` | `{email, nome, senha_temporaria (≥ 10), plano: id, vence_em?: ms}` (sem `vence_em`: duração do plano) | `201 UsuarioAdmin`; `409 email_em_uso`; `422 plano_inexistente` |
| `PATCH /api/admin/usuarios/{id}` | `{nome?, email?, status?: "ativo"\|"bloqueado"\|"desativado", senha_temporaria?}` | `200 UsuarioAdmin`; bloquear/desativar derruba as sessões; o admin não bloqueia a si mesmo (`422 acao_invalida`) |
| `GET /api/admin/planos` | — | `[Plano]` |
| `POST /api/admin/planos` | `Plano` sem `id` | `201 Plano`; `409 plano_existente` |
| `PATCH /api/admin/planos` · `PATCH /api/admin/planos/{id}` | campos a mudar (no primeiro, com `id` no corpo) | `200 Plano` |
| `POST /api/admin/assinaturas` | `{usuario_id, plano_id, inicio, fim}` (criar ou renovar) | `201 Assinatura` |
| `POST /api/admin/assinaturas/{id}/encerrar` | — (antecipa o fim para agora; auditado) | `200 Assinatura`; o cliente perde o acesso na hora (REST e WebSocket); `404 assinatura_inexistente` |
| `GET /api/admin/acessos?usuario_id=` | log de acesso (até 500) | `[{id, usuario_id, email, evento, ip, user_agent, t, ts}]` |
| `GET /api/admin/auditoria` | ações dos admins (até 500) | `[{id, admin_id, admin_email, acao, alvo, antes, depois, t, ts}]` |
| `GET /api/admin/corretoras/exnova/payout` · `PUT` (lista inteira) | `[{simbolo, expiracao, payout}]` | `payout` é **fração** (`0 < payout ≤ 1`, ex.: `0.86` = 86%) |
| `GET /api/admin/qualidade` | eventos de qualidade de dados recentes | `[{simbolo, intervalo, inicio, fim, tipo, detalhes}]` |
| `GET /api/admin/corretoras/{corretora}/payout` · `PUT` | `corretora ∈ exnova, polarium`; mesmo formato do payout da Exnova | a Polarium usa as regras de vencimento da Exnova como **hipótese** |
| `GET /api/admin/sombra/sinais?simbolo=&modo=&limite=200` | todos os sinais ao vivo, inclusive os do modo sombra | `[SinalAoVivo]` |
| `GET /api/admin/sombra/resumo` | acerto por estratégia × ativo × expiração × modo, agregado no banco (`GROUP BY`; últimos 100 com `row_number()`) | `[{estrategia, simbolo, expiracao, modo, n, win, loss, empate, sem_dado, fora_da_janela, fora_da_tolerancia, pendentes, taxa, wilson_inf, wilson_sup, n_100, taxa_100, wilson_inf_100, wilson_sup_100, p_estrela, ligada}]` (Wilson 95% total e dos últimos 100 decididos; `p_estrela` = 1/(1+payout vigente da Exnova)) |
| `POST /api/admin/sombra/rearmar` | `{estrategia, simbolo, expiracao}` | `204`: religa a estratégia desligada pelo monitor e zera a janela dele (só sinais decididos a partir daí contam); auditado (`estrategia.rearmar`); `404` sem estado |
| `GET /api/admin/alertas` | alertas do monitor de desligamento | `[{id, t, nivel: "aviso"\|"desligamento", estrategia, simbolo, expiracao, mensagem}]` |
| `GET /api/admin/diario/agregado` | só diários com consentimento; nenhum dado individual | `{usuarios_consentidos: int|null, minimo_usuarios: 5, grupos: [{simbolo, expiracao, usuarios, n, win, loss, taxa, wilson_inf, wilson_sup}], ocultos}` (grupos com menos de 5 usuários ficam ocultos; o total é `null` com menos de 5) |

`UsuarioAdmin = Usuario + {status: "ativo"|"bloqueado"|"desativado", criado_em, assinatura_id: int|null}` (`assinatura_id` = assinatura vigente, usada pelo botão "Encerrar").

`Plano = {id, nome, duracao_dias, preco_centavos, recursos: {ativos: [], expiracoes: [], modo_avancado: bool, cursos: bool}, ativo}` · `Assinatura = {id, usuario_id, plano_id, inicio, fim, origem}`.

Toda mutação de admin exige CSRF e fica na auditoria (antes/depois).

## Público

| Método e rota | Uso |
|---|---|
| `GET /api/publico/estatisticas` | `[{simbolo, expiracao, n, taxa, inicio, fim}]` agregadas por ativo e expiração, sem sinais individuais recentes: só sinais **públicos** decididos (`n` = WIN + LOSS), agregados no banco, guardados por 30 s e limitados a 60 pedidos por minuto por IP (`429`). Vazio até haver sinais públicos liquidados |

## Educação (Fase 12)

Exigem sessão, assinatura ativa e `recursos.cursos` no plano (`403 recurso_nao_incluido`); mutações com CSRF; nenhuma recebe id de usuário. Detalhes dos corpos em `docs/fases/fase-12-educacao.md`.

| Método e rota | Uso |
|---|---|
| `GET /api/aprender/trilhas` | trilhas com aulas, progresso do usuário e certificado; `nota_minima` (0,7) |
| `GET /api/aprender/progresso` | `{aulas: [{aula_id, versao, tentativas, melhor_nota, concluida_em}], certificados: [{trilha, codigo, emitido_em}]}` |
| `GET /api/aprender/aulas/{aula_id}` | aula publicada (Markdown, figuras, resumo, fontes, quiz **sem gabarito**); `404 aula_inexistente` |
| `POST /api/aprender/aulas/{aula_id}/quiz` | `{respostas: [int]}` → correção com gabarito e explicações, progresso e `certificado_novo`; `422 respostas_invalidas` |
| `GET /api/treino/estatisticas` | taxa, Wilson 95%, equilíbrio, valor esperado, sequências e veredito do usuário |
| `POST /api/treino/rodadas` | `{simbolo, tg: 1m\|5m\|15m}` → `201` com candles **só até o corte** e os vencimentos de 5/15/30 min; `404 historico_insuficiente` |
| `POST /api/treino/rodadas/{id}/resposta` | `{decisao: COMPRA\|VENDA\|NAO_OPERAR, expiracao: 5m\|15m\|30m}` → resultado (WIN, LOSS, EMPATE, SEM_DADO, NAO_OPEROU), futuro, preços finais, análise daquele instante e estatísticas; uma vez só (`409 rodada_respondida`); de outro usuário `404 rodada_inexistente` |

`503 treino_indisponivel` quando o processo da API não tem o serviço de treino configurado.
| `GET /api/publico/planos` | Planos à venda (ativos e com preço > 0): `[{id, nome, duracao_dias, preco_centavos, recursos}]` |
| `GET /api/publico/config` | `{cadastro, pagamentos, pagamentos_teste}`: o que está ligado no servidor (e-mail e Mercado Pago configurados) |
| `GET /api/saude` | `{status: "ok"}` (200) ou `{status: "falha"}` (503): banco e Redis. Para healthchecks e monitores externos |

## Cadastro, pagamentos e LGPD (Fase 13)

Sem sessão, com limites por IP e por e-mail (`429`). Respostas genéricas: cadastrar um e-mail já usado ou pedir
redefinição de um e-mail desconhecido não revela se a conta existe. Tokens vão no **fragmento** do link do e-mail
(`#token=…`) e o frontend os manda no corpo. Sem e-mail configurado: `503 cadastro_indisponivel`.

| Método e rota | Uso |
|---|---|
| `POST /api/cadastro` | `{email, nome, senha (≥ 10), aceite_termos}` → `202 {mensagem}`. Sem aceite: `422 consentimento_obrigatorio`. Grava o consentimento (versão dos termos, instante, IP) |
| `POST /api/cadastro/verificar` | `{token}` → `204`; inválido/expirado (48 h)/usado: `422 token_invalido` |
| `GET /api/cadastro/situacao` | Sessão. `{email_verificado}` (contas criadas pelo admin contam como verificadas) |
| `POST /api/cadastro/reenviar` | Sessão + CSRF. Reenvia o link de confirmação → `204` |
| `POST /api/cadastro/senha/esqueci` | `{email}` → `202 {mensagem}` (só clientes ativos recebem o link de 1 h) |
| `POST /api/cadastro/senha/redefinir` | `{token, senha}` → `204`; revoga as sessões e conta como e-mail verificado |
| `POST /api/pagamentos/pix` | Sessão + CSRF. `{plano_id}` → `201 Pagamento` com `qr_code` (copia e cola), `qr_code_base64` (PNG) e `expira_em` (30 min). Reaproveita um Pix pendente do mesmo plano. `403 email_nao_verificado`, `422 plano_indisponivel`/`admin_nao_compra`, `502 pagamento_indisponivel`, `404 pagamentos_desligados` |
| `GET /api/pagamentos` | Sessão. Os próprios pagamentos, do mais novo ao mais antigo |
| `GET /api/pagamentos/{id}` | Sessão. Um pagamento próprio (de outro usuário: `404`). Se pendente, o servidor consulta o Mercado Pago (no máximo a cada 10 s) |
| `POST /api/pagamentos/webhook/mercadopago` | Notificação do Mercado Pago. Exige `x-signature` válido (HMAC-SHA256 de `id:{data.id};request-id:{x-request-id};ts:{ts};`), senão `401`. O status é sempre relido em `GET /v1/payments/{id}`. `200 {resultado: processado\|ignorado}` |
| `GET /api/eu/dados` | Sessão. Exportação LGPD dos próprios dados (JSON) |

`Pagamento`: `{id, plano_id, plano, valor_centavos, status, criado_em, expira_em, aprovado_em, qr_code, qr_code_base64, ticket_url}`,
com `status` em `pendente | aprovado | recusado | cancelado | expirado | estornado | contestado | em_disputa`
(QR só enquanto pendente). Aprovado cria uma assinatura de agora até `max(agora, fim vigente) + duração` (origem
`pix`); estornado/contestado encerra na hora a assinatura daquele pagamento.

Admin (2FA; mutações com CSRF e auditoria):

| Método e rota | Uso |
|---|---|
| `GET /api/admin/negocio?dias=30` | Assinantes ativos, MRR, receita, cadastros, churn, conversão, pagamentos por status, últimos pagamentos e avisos de configuração |
| `GET /api/admin/saude` | `{status, versao, t, componentes}`: banco, Redis, idade de candles/ticks/análise, último backup e disco |
| `GET /api/admin/lgpd/usuarios/{id}/exportar` | Exportação LGPD de um usuário (auditada `lgpd.exportar`) |
| `POST /api/admin/lgpd/usuarios/{id}/anonimizar` | `{confirmacao: e-mail atual}` → `204`. Anonimiza a conta (auditada `lgpd.anonimizar`, sem dados pessoais na auditoria) |

## Telegram (Fase 19)

Sessão obrigatória; mutações exigem CSRF. Se o serviço `telegram_bot` não está configurado (`SINAIS_TELEGRAM_TOKEN`), `disponivel=false` com `aviso`, e `POST /api/telegram/ligacao` responde 503 `telegram_indisponivel`.

- `GET /api/telegram`: `{disponivel, aviso, vinculado, vinculado_em, pausado, tipos{alertas,sinais,resultados,relatorio,conta}, silencio_inicio, silencio_fim}`.
- `POST /api/telegram/ligacao`: `{url, expira_em}`; `url = https://t.me/<bot>?start=<token>`, token de uso único, 10 minutos, guardado em hash; 5 por hora.
- `DELETE /api/telegram` (204): desvincula (o bot avisa no chat). O bot também desvincula com `/desvincular`.
- `PATCH /api/telegram/preferencias`: `{tipos?, altera_silencio?, silencio_inicio?, silencio_fim?, pausado?}` (horas 0-23, America/Sao_Paulo).
- `GET|PUT /api/eu/contato`: `{telefone, consentimento, consentimento_em, revogado_em}`; PUT `{telefone, consentimento}`: telefone só com `consentimento=true` (422 sem); `consentimento=false` apaga o telefone e registra a revogação. Entra na exportação LGPD e é apagado na anonimização.
- `POST /api/telegram/webhook` (fora do schema): exige `X-Telegram-Bot-Api-Secret-Token` (403); 404 se o webhook não está configurado; 204 e repassa a atualização ao bot pelo Redis.
- Admin: `GET /api/admin/telegram` (`{ativo, aviso, modo, bot, canal_configurado, admin_configurado}`), `POST /api/admin/telegram/previa` `{texto}` → `{html, caracteres}`, `GET|POST /api/admin/telegram/posts` (`{texto, agendado_para?}`), `DELETE /api/admin/telegram/posts/{id}` (409 se não está mais agendado).
- Redis: `telegram:status` (JSON, TTL 120 s, escrito pelo bot), `telegram:updates` (webhook), `telegram:fila` (saída).
- Conteúdo: usuários e canal só recebem sinais públicos aprovados; sombra, Mente da IA e saúde vão só ao `SINAIS_TELEGRAM_ADMIN_CHAT_ID`.
