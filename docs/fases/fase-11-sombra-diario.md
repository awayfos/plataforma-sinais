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

## Adiado / próximos passos

- **Extensão do navegador** para importar o histórico da corretora com um clique: próximo passo, **depende da verificação dos termos de uso** da Exnova/Polarium.
- **Formato exato do histórico da Exnova**: `TODO(exnova)` em `diario/importacao.py` e fixture reservada `tests/unit/diario/fixtures/exnova_historico.txt` (teste marcado `skip`) até o cliente enviar uma amostra.
- **Leitura automática (OCR) do print**: sem biblioteca disponível; a tela diz "em breve".
- **Preditor ao vivo do modelo v2** (fs-2 com 1 s) para `EstrategiaCampeaoV2`: só faz sentido com um campeão aprovado (confirmatória a partir de 2027-02).
- `apertado` dos sinais ao vivo continua `null` (o limiar de 1 s por ativo ainda não foi calibrado ao vivo).
- Relatório semanal por e-mail/notificação (hoje só na página).
