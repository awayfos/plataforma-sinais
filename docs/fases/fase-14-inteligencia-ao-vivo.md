# Fase 14 — inteligência ao vivo

Ramo `inteligencia-ao-vivo`. Origem: o cliente olhou o painel de análise e viu uma lista de fatos que se
contradizem, sem conclusão. Esta fase transforma isso numa leitura, corrige as contradições, mostra as situações
detectadas, liga as candidatas da Fase 6d em sombra, avisa o usuário no navegador e acrescenta a "Mente da IA"
(paper trading com raciocínio visível, só admin).

**Invariantes de honestidade (nenhum item abaixo os quebra):**

1. Nenhuma probabilidade nem COMPRA/VENDA vai ao cliente sem estratégia aprovada. A Leitura da IA e as situações são
   descritivas ("viés comprador", "aponta para baixa"), e `/api/sinais` segue AGUARDAR.
2. Todo número de texto gerado vem dos dados (testes de "nenhum número inventado" na leitura e nas situações).
3. Tudo sem validação leva o rótulo "não validado".

## 1. Leitura da IA (`backend/src/sinais/analise/leitura.py`)

Função pura e determinística `ler(Analise) -> Leitura`, anexada à `Analise` (`leitura`) pelo motor de análise e mostrada
no topo do painel com "Leitura descritiva — não é sinal".

- **Confluência** (`pontuacao` de -1 a +1): `0,35·T + 0,25·E + 0,20·P + 0,20·R`. T = tendência por tempo gráfico (pesos
  1m 0,1; 5m 0,2; 15m 0,3; 1h 0,4; × 0,7 se há "impulso forte perdendo força"); E = último BOS/CHoCH × frescor (1 até
  15 min, 0 em 120 min; × 0,5 se contraria 15m e 1h juntos); P = saldo da agressão (zero abaixo de 0,1); R = posição entre
  suporte e resistência (zero numa zona de decisão). `|pontuacao| < 0,15` neutro; `< 0,35` fraco; `< 0,6` moderado; senão forte.
- **Contexto:** zona de decisão (faixa de consolidação com as duas regiões de ≥ 3 toques) → exaustão (impulso forte
  perdendo força com RSI extremo na direção do movimento ou pressão contra) → lateral → tendência.
- **Confiança da leitura:** concordância entre T, E, P e R com o viés, menos um degrau por contradição declarada
  (lateral × ADX, impulso × desaceleração, CHoCH contra a tendência maior). **Não é probabilidade de acerto.**
- Pesos e limiares são **de exibição, não validados** (nenhum backtest os escolheu).
- Testes: `tests/unit/analise/test_leitura.py` (caso do cliente, cada combinação contraditória, nenhum número inventado,
  determinismo).

## 2. Contradições do painel

| Problema | Correção |
|---|---|
| "Pressão compradora −17%" | `volume.pressao_compradora` é o **saldo** (−1..1) e o nome era enganoso. Novo `volume.parcela_compradora` (0..1, `(saldo+1)/2`). A tela mostra "Compradores 42%", barra de 0–100% com linha em 50% e o rótulo "vendedores dominando". O campo antigo ficou (compatibilidade) |
| "Impulso forte" + "Desacelerando" | uma frase só, `price_action.fase` ("Impulso forte perdendo força"). Achado: o painel antigo tratava `desaceleracao ≥ 0,5` como "desacelerando", ao contrário do backend (`< 0` = perdendo força) |
| ADX × tendência por tempo gráfico | `forca_tendencia_tempo` ("1m") no contrato; resumo e painel dizem "ADX 26,98 no 1m" |
| S/R a < 0,5 ATR(15m) | `regioes.faixa` ("faixa de consolidação"), uma linha só. **`analise/regioes.py` não mudou:** a fusão usa 0,5 ATR de **1m**; os dois níveis do cliente estavam a ~0,8 ATR de 1m e, portanto, corretamente separados nessa escala. Mudar a fusão alteraria as features `fs-1` dos modelos congelados. `test_niveis.py` documenta a tolerância |

## 3. Situação agora

`situacoes/ao_vivo.py` transforma os eventos dos detectores S1–S8 (`situacoes.motor.detectar_todas`, os mesmos do
motor de sinais em sombra) em itens: nome, "aponta para alta/baixa", fundamento em template (com os números do evento) e o
histórico fora da amostra da Fase 6c (camada A, 15 min) de `situacoes/historico_6c.json`, extraído de
`docs/laboratorio/2026-11-26-situacoes-resultado.md` (n, taxa, Wilson 95%, equilíbrio 53,76%), com o rótulo
**"Histórico fora da amostra — não validado"**. Sem botão de compra/venda.

- O `MotorAnalise` roda os detectores na mesma janela (1440 min fechados) a cada `candle.fechado`, guarda em
  `situacoes:ultima:SIMB` (Redis) e junta ao evento `analise.atualizada`. Falha do detector não derruba a análise.
- Entrega: canal WebSocket `situacoes:SIMB` e `GET /api/situacoes`.
- **Gating por plano:** `modo_avancado` do plano (admin vê). Não criei um recurso novo de plano para não mexer na tabela de
  planos; se o negócio quiser outro corte, troca-se `pode_modo_avancado` por um recurso novo.

## 4. ETH 15m em sombra: T1/T2/T3

`vantagem/vivo.py`: T1 (ETH 15m, B, nível 5%), T2 (15m, B, 10%), T3 (30m, B, 2%) como `EstrategiaVantagem`
(`so_sombra = True`, liquidação pelas regras §9b.1 do liquidador, visível só ao admin no Modo sombra).

- **Features ao vivo:** `vetor_vivo` usa as mesmas funções da pesquisa (`montar_snapshot`, microestrutura de 1 s,
  `montar_fs3` com as fontes disponíveis até a decisão, colunas da janela). **Parity test**
  (`tests/unit/vantagem/test_vivo.py`): o vetor ao vivo (janela truncada na decisão) é igual ao da pesquisa (série
  inteira, em blocos, como em `executar._ativo`) numa janela gravada. A janela do teste é sintética; a verificação com uma
  janela real deve ser repetida ao exportar um artefato.
- **Rótulo:** a estratégia se chama `vantagem:T1:paridade-AAAA-MM-DD` (data gravada em `paridade_verificada_em` no
  artefato) ou `vantagem:T1:paridade-nao-verificada`; o painel mostra "sombra — paridade verificada em <data>".
- **Treino fora do servidor:** workflow `Vantagem — modelo ao vivo` (`.github/workflows/vantagem-modelo-vivo.yml`) roda
  `python -m sinais.vantagem.executar ativo --ativo ETHUSDT --congelar AAAA-MM --exportar-modelo registro`: treina o
  primário B (6 meses + calibração de 1 mês antes de `--congelar`) e grava `registro/ETHUSDT/<15m|30m>/vantagem-vivo` no formato do `Registro`. Os limiares dos níveis são os quantis da pontuação no mês de calibração do
  próprio modelo (mesma regra da pesquisa); `protocolo.LIMIARES_REGISTRADOS` continua sendo a prova de reprodução do
  modelo-canário.
- **Retreinar:** disparar o workflow com o novo `congelar`, baixar o artefato `registro-vantagem-vivo`, copiar para o
  volume `registro_modelos`, rodar o parity test e só então preencher `paridade_verificada_em` no `metricas.json` do artefato.
- **Pendência declarada:** o ambiente ao vivo ainda não tem fonte de 1 s nem de derivativos (`ProvedorFontes`). Sem ela
  a estratégia **não emite** (nunca preenche com NaN). O motor de sinais sobe a estratégia com provedor `None`.

## 5. Alertas no navegador

Tipos: preço (cruzou acima/abaixo), situação detectada, preço chegando em região forte (≥ 3 toques, ≤ `margem_atr`),
rompimento (BOS/CHoCH no último candle). Entrega: toast + som + Notification API enquanto a aba está aberta. Web push
fica adiado até a hospedagem online. O servidor guarda as definições (tabela `alertas_usuario`, isolada por
`usuario_id` em toda consulta), com limites de 30 ativos e 60 criações por hora. A avaliação é no navegador
(`frontend/src/lib/alertas.ts`, testada).

## 6. Mente da IA (trader mental, só admin)

`backend/src/sinais/ia_trader/` + processo `sinais.processos.ia_trader` (serviço `ia_trader` no compose).

- **Observação:** a cada `analise.atualizada` (um por candle de 1m fechado), com a análise, a Leitura, as situações ativas,
  a pressão, a estrutura, S/R e os sinais de sombra ativos, o trader escreve um *pensamento* estruturado (razões com lado,
  força, peso e contribuição) no stream `ia.pensamentos` (máx. ~5000).
- **Abertura:** se `|S| ≥ limiar` e não há zona de decisão (veto), abre uma operação de papel para o próximo vencimento
  válido da Exnova (15m e 5m) com a regra de entrada pré-registrada (`operacoes.janela.plano_entrada`). Texto de exemplo:
  "03:53 — vou vender para 04:00 (15m): tendência de baixa em 1m/5m/15m; vendedores dominando (compradores 41%); rejeição na
  resistência 47.429,54 tocada 7×; contra: CHoCH de alta" (horários em UTC). A operação é gravada como sinal em
  **sombra** (`estrategia = "ia_trader"`), então o **liquidador existente** a liquida (preço de 1 s exato no vencimento,
  empates, FORA_DA_JANELA/TOLERANCIA). O preço de entrada ao vivo é o último negócio de `ticks.recentes:SIMB` com
  `t ≤ entrada_t` (`ia_trader_operacoes.preco_entrada_tick`).
- **Modelo e aprendizado** (`ia_trader/pesos.py`): `S = Σ pesoᵣ·ladoᵣ·forçaᵣ`; previsão registrada antes da operação
  `p̂ = σ(0,5·(|S| − limiar))`. Depois da liquidação (WIN/LOSS; empate não ensina), cada razão da operação recebe uma
  atualização logística online com encolhimento para o prior 1 (λ = 0,1) e taxa `η0·n/(n+30)`: com poucos casos o peso
  quase não se mexe. Cada atualização gera uma versão imutável (`ia_trader_pesos`) com data, motivo e contagens.
- **Honestidade estatística:** a acurácia é **prequencial**: cada operação guarda a pontuação e a previsão calculadas com os
  pesos de ANTES dela; atualizar pesos nunca as reescreve (teste dedicado). Wilson 95% contra o equilíbrio do payout,
  Brier, por razão e por par de razões (n ≥ 5).
- **Limiar:** regra de frequência (quantil de `|S|` que deixa ~36 operações por dia por ativo; faixa 1–5), reavaliada a
  cada hora, **sem olhar resultados**; cada mudança também vira uma versão registrada.
- **Visibilidade:** só admin. `ia_trader/visibilidade.py` (`PUBLICO_APROVADO = False`): abrir para clientes exige uma
  estratégia aprovada no registro e uma mudança explícita no código; as rotas `/api/admin/ia/*` usam a dependência `Admin`.
  Nenhuma rota de cliente lê essas operações (o sinal em sombra já é invisível ao cliente).
- **UI:** `/admin/mente-da-ia` (feed de pensamentos, operações com entrada, contagem regressiva e distância tick a tick
  até a entrada, resultado, acerto prequencial com Wilson, estatística por razão, histórico de pesos). No gráfico, os
  marcadores de sombra do admin já incluem as operações da IA (são sinais em sombra).
- **Testes:** `tests/unit/ia_trader/` (determinismo, prequencial, liquidação e aprendizado, entrada pelo tick sem preço
  posterior, causalidade com série truncada), `tests/unit/api/test_rotas_ia_alertas.py` (cliente não acessa; admin sim),
  frontend `tests/admin/mente-da-ia.test.tsx`.

## Migração

`0007_alertas_ia_trader` (`down_revision = "0006"`; a maior em `origin/main` é a 0006; 0004/0005 seguem reservadas a
ramos abertos). Cria `alertas_usuario`, `ia_trader_operacoes` e `ia_trader_pesos`. Uma cabeça só:
`tests/unit/test_migracoes_cabeca_unica.py`.

## Limites e próximos passos

- Fonte ao vivo de 1 s e derivativos para T1–T3 (hoje não emitem).
- Web push dos alertas (depende de estar online).
- A Leitura e a Mente da IA são heurísticas não validadas; nada disso substitui a aprovação de estratégia da Fase 6/11.
