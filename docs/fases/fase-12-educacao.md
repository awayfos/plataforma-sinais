# Fase 12 (V1.1) — Educação: cursos, imagens padronizadas, progresso e modo treino

- **Data:** 2026-12-01
- **Branch:** `educacao-cursos-treino` (base `main` `b24af77`)
- **Plano:** `docs/superpowers/plans/2026-12-01-educacao.md`
- **Contrato:** seção "Educação" abaixo (e resumo em `docs/api/contrato-v1.md`); snapshot `docs/api/openapi-v1.json`
- **Design:** §5 item 8 (cursos escritos do zero a partir de pesquisa, fontes citadas, imagens do motor de gráficos num padrão único com selo "ilustrativo", teste no fim de cada aula), §6 (V1.1), §18 (`recursos.cursos`)

## Objetivo

Área de cursos com três trilhas, teste por aula corrigido no servidor, progresso e certificados por usuário; modo treino em gráficos históricos reais, com a resposta validada no servidor antes de revelar o futuro; o ícone "aprenda" de cada termo leva à aula correspondente.

## O que foi construído

### 1. Conteúdo (16 aulas, 3 trilhas)

Arquivos versionados e revisáveis em `backend/src/sinais/aprender/conteudo/`:

- `trilhas.json` — ordem das trilhas e aulas;
- `aulas/<id>.md` — cabeçalho JSON (título, versão, data, objetivos, termos do glossário, cartão de resumo, fontes, quiz com gabarito e explicação) + corpo em Markdown (subconjunto: `##`, `###`, parágrafos, listas, tabelas, citações, `**`, `*`, `` ` `` e `[[figura:id]]`);
- `figuras/<id>.json` — velas `[o, h, l, c, v]` + anotações (linha, zona, vertical, seta, rótulo, pivô, segmento, quebra BOS/CHoCH), indicadores (EMA, Bollinger, VWAP) e painel (RSI ou volume).

| Trilha | Aula | Fontes | Figuras |
|---|---|---|---|
| Iniciante | Como a opção binária funciona e o que o payout exige (equilíbrio, valor esperado) | 4 | operação binária |
| Iniciante | Leitura de candles (OHLC, corpo/pavio, tempos gráficos, ATR) | 4 | anatomia do candle |
| Iniciante | Padrões de candle (e o que a pesquisa diz) | 4 | 5 padrões |
| Iniciante | Suporte, resistência e toques (regra de pivôs/fusão da plataforma) | 4 | S/R com toques; painel "0,4 ATR" |
| Iniciante | Tempo de expiração e janela de compra na Exnova (1 e 15 min) | 4 | janela de 15 min |
| Iniciante | Gestão de risco e banca: por que nunca martingale (tabela 2,16×, 86% de chance de 7 perdas em 500) | 5 | — |
| Intermediário | Estrutura de mercado: HH/HL/LH/LL, BOS e CHoCH | 4 | estrutura marcada pelo detector |
| Intermediário | Tendência e força: médias, ADX, lateral (e Brock et al. × Sullivan et al.) | 5 | EMA 9/21 |
| Intermediário | Volume e pressão compradora/vendedora (taker buy da Binance), VWAP | 4 | rompimento com volume |
| Intermediário | Indicadores: RSI, MACD, Estocástico, Bollinger, Fibonacci — o que medem e limites | 5 | RSI > 70; Bollinger; Fibonacci |
| Intermediário | Como ler o painel de análise e a tabela de sinais | 4 | — |
| Intermediário | Psicologia e disciplina (Kahneman-Tversky, Barber-Odean, Chague et al.) | 4 | — |
| Avançado | Price action, impulso e falsos rompimentos | 4 | falso rompimento |
| Avançado | Divergências (regular, oculta, volume) | 4 | divergência de RSI |
| Avançado | Como usar o diário e o que é o modo sombra | 4 | — |
| Avançado | O que significa "validado" e por que a maioria dos sinais vendidos é falsa (Wilson, amostra, sorte × vantagem, múltiplos testes) | 5 | — |

Total: **68 fontes** (todas https, citadas no fim da aula, texto parafraseado), **80 perguntas** (5 por aula, gabarito distribuído igualmente entre A–D), **14 figuras**. Cada aula tem objetivos, exemplos numéricos, seção "Erros comuns", cartão de resumo e versão.

Os números das aulas foram calculados, não estimados: equilíbrio 1/(1+r); valor esperado; fator do martingale (1+r)/r = 2,163 e a tabela acumulada; probabilidade de sequência de perdas por programação dinâmica; intervalos de Wilson; 1 − 0,95²⁰ = 64%; P(≥ 30 de 50 a 50%) = 10,1%; tamanho de amostra para 56% contra 53,76% (≈ 2.000).

### 2. Imagens padronizadas

- **Gerador** `sinais/aprender/gerar_figuras.py` (determinístico, sementes fixas; `python -m sinais.aprender.gerar_figuras`). Todas as séries são **ilustrativas** (selo "Ilustrativo" na imagem). Na figura de estrutura, pivôs (k = 3), HH/HL/LH/LL, BOS e CHoCH vêm do **próprio detector** `sinais.analise.estrutura`; o RSI da divergência usa a mesma fórmula do gráfico (Wilder 14).
- **Renderizador único** `frontend/src/components/educacao/GraficoDidatico.tsx` (SVG, sem dependências): paleta do terminal, vela de 7 de largura em passo de 12, fonte mono, etiquetas com borda da cor da anotação, selo "Ilustrativo" ou "Dado real · Binance SÍMBOLO TG · data". O modo treino usa o mesmo renderizador com dados reais.
- Nenhuma imagem externa ou figura com direitos de terceiros.

### 3. Progresso (backend)

- `sinais/aprender/conteudo.py`: esquema Pydantic do conteúdo (carregar falha com o arquivo e o motivo se algo estiver errado); `corrigir()`; nota mínima 70%.
- `sinais/aprender/progresso.py`: `ServicoAprender` + `RepositorioProgresso` (memória) e `persistencia/repositorio_educacao_pg.py` (PostgreSQL). Conclusão na primeira tentativa ≥ 70%; guarda a melhor nota, tentativas e a versão da aula; certificado por trilha (código `XXXX-XXXX-XXXX`) emitido uma vez quando todas as aulas da trilha estão concluídas.
- **Migração `0004_educacao`**: `aprender_progresso` (PK usuário × aula, CHECK nota 0..1), `aprender_certificados` (PK usuário × trilha, código único, CHECK trilha), `treino_rodadas` (CHECKs de tg, decisão, expiração, resultado e "resposta completa ou nenhuma"). FKs `ON DELETE CASCADE` para `usuarios`.

### 4. Modo treino

- `sinais/treino/rodadas.py` (puro): vencimento pela `EXNOVA.regras` a partir de `corte + 2 s`; liquidação WIN/LOSS/EMPATE/SEM_DADO/NAO_OPEROU; estatísticas com Wilson 95%, equilíbrio 1/(1+payout), valor esperado, sequência atual/melhor e veredito (`amostra_pequena` < 30 decididas, `acima`, `abaixo`, `inconclusivo`).
- `sinais/treino/servico.py`: sorteia um corte alinhado ao tempo gráfico (1m/5m/15m) entre o 120º candle e o fim do histórico menos 45 min + 3 candles; exige contexto ≥ 60 candles terminando no corte e o candle de 1m do vencimento das três expirações (senão sorteia de novo, até 25 vezes; depois `404 historico_insuficiente`). Grava a rodada **antes** de devolver qualquer coisa.
- **Sem vazamento**: `POST /rodadas` só devolve candles com abertura < corte (todos fechados no corte). O futuro, o preço no vencimento e a análise saem só em `POST /rodadas/{id}/resposta`, que vale **uma vez** (UPDATE atômico `WHERE respondida_em IS NULL`; a segunda resposta → `409`).
- **"O que a análise dizia naquele momento"**: `montar_snapshot` + `montar_analise` (o mesmo código do motor de análise ao vivo) sobre os últimos `JANELA_AO_VIVO_1M` minutos **até o corte**. Teste de causalidade: duas séries iguais até o corte e diferentes depois dão a mesma análise.
- Payout de referência para o equilíbrio: o cadastrado pelo admin para BTCUSDT 15m; sem cadastro, 0,86 (menor payout informado pelo cliente).

### 5. API

Todas exigem sessão + assinatura ativa + `recursos.cursos` no plano (admin sempre passa); mutações exigem CSRF; nenhuma recebe id de usuário. Ver "Contrato" abaixo.

### 6. Frontend

- `/aprender` (trilhas, progresso, certificados), `/aprender/[aula]` (texto, figuras, cartão de resumo, quiz, fontes, navegação), `/treino` (rodada, decisão, revelação, "o que teria acontecido" em cada expiração, análise daquele momento, estatísticas com IC).
- Links "Aprender" e "Treino" no cabeçalho; o tooltip "aprenda" ganhou "Ver aula completa →" (`lib/glossarioAulas.json`, conferido contra o conteúdo pelos testes Python e Vitest).
- `lib/markdown.tsx`: Markdown seguro (sem HTML, sem `dangerouslySetInnerHTML`).

## Contrato (adições)

| Método e rota | Corpo | Resposta |
|---|---|---|
| `GET /api/aprender/trilhas` | — | `{trilhas: [{id, titulo, descricao, aulas: [{id, titulo, descricao, minutos, versao, concluida, melhor_nota}], concluidas, certificado}], nota_minima}` |
| `GET /api/aprender/progresso` | — | `{aulas: [ProgressoAula], certificados: [{trilha, codigo, emitido_em}]}` |
| `GET /api/aprender/aulas/{aula_id}` | — | `AulaPublica` = cabeçalho + `corpo` (Markdown) + `figuras` + `quiz: [{pergunta, alternativas}]` (**sem gabarito**) + `anterior`, `proxima`, `progresso`; `404 aula_inexistente` |
| `POST /api/aprender/aulas/{aula_id}/quiz` | `{respostas: [int]}` (uma por pergunta) | `{acertos, total, nota, aprovada, correcao: [{escolhida, correta, acertou, explicacao}], progresso, certificado_novo}`; `422 respostas_invalidas`; `404 aula_inexistente` |
| `GET /api/treino/estatisticas` | — | `EstatisticasTreino` = `{rodadas, operadas, vitorias, derrotas, empates, sem_dado, nao_operar, taxa, wilson_inf, wilson_sup, payout, equilibrio, valor_esperado, sequencia_atual, melhor_sequencia, veredito}` |
| `POST /api/treino/rodadas` | `{simbolo, tg: "1m"\|"5m"\|"15m"}` | `201 {id, simbolo, tg, corte_t, preco_entrada, candles: [Candle] (abertura < corte), vencimentos: {"5m","15m","30m": ms}}`; `403 ativo_nao_incluido`; `404 ativo_desconhecido \| historico_insuficiente` |
| `POST /api/treino/rodadas/{id}/resposta` | `{decisao: "COMPRA"\|"VENDA"\|"NAO_OPERAR", expiracao: "5m"\|"15m"\|"30m"}` | `{id, decisao, expiracao, vencimento_t, preco_entrada, preco_vencimento, resultado: WIN\|LOSS\|EMPATE\|SEM_DADO\|NAO_OPEROU, finais: {exp: preço\|null}, vencimentos, futuro: [Candle], analise: Analise\|null, estatisticas}`; `404 rodada_inexistente` (inclusive de outro usuário); `409 rodada_respondida` |

Erros comuns a todas: `401 sessao_invalida`, `402 assinatura_vencida`, `403 recurso_nao_incluido` (plano sem `cursos`), `403 csrf_invalido` (mutações), `503 treino_indisponivel` (processo sem serviço de treino).

## Decisões (rulings)

1. **Conteúdo no pacote do backend** (`backend/src/sinais/aprender/conteudo/`), não em `frontend/src/conteudo/`: o servidor filtra pelo plano e corrige o quiz sem mandar o gabarito ao navegador; o arquivo continua revisável em PR. O workflow Frontend passou a rodar também quando esse conteúdo muda (os testes Vitest renderizam todas as figuras e conferem o glossário).
2. **Explicações depois do envio**: a correção revela o gabarito e as explicações (é material didático). O certificado atesta conclusão, não é prova supervisionada.
3. **Modo treino também sob `recursos.cursos`** (é parte da área educacional) e o ativo precisa estar no plano.
4. **Resolução de 1 minuto no treino** (`candles_1m`): entrada = fechamento do último 1m visível; preço no vencimento = fechamento do 1m que termina no vencimento. A liquidação real (1 s) pode diferir em resultados apertados; a tela diz isso.
5. **Data oculta só na interface**: o `corte_t` vai na resposta (as regras de vencimento dependem do relógio). Quem procurar a data em outro lugar só engana a própria estatística, que não vale certificado.
6. **Taxa do treino** = vitórias / (vitórias + derrotas); empates, NÃO OPERAR e SEM_DADO à parte, como no resto da plataforma.
7. **Figuras ilustrativas**: sem acesso à Binance no ambiente de desenvolvimento, todas as figuras das aulas são séries didáticas rotuladas "Ilustrativo"; dados reais aparecem no modo treino. O formato e o renderizador já aceitam `origem: {fonte: "Binance", simbolo, tg, inicio_utc}` para trechos reais.
8. **Migração 0004 com `down_revision = "0002"`**: a 0003 é do PR #21. Se o #21 entrar antes, trocar `down_revision` para `"0003"` na integração (tabelas independentes).
9. **Aulas sobre diário e modo sombra** descrevem o comportamento do PR #21 (ainda não em `main`); revisar o texto se o PR mudar.

## Testes

- Python: `tests/unit/aprender/` (esquema do conteúdo real, fontes, quiz, termos do glossário, figuras reproduzíveis pelo gerador, erros de formato, progresso e certificado, isolamento), `tests/unit/treino/` (regra de vencimento, liquidação, Wilson e veredito, só candles fechados até o corte, resposta única, outro usuário → inexistente, causalidade da análise), `tests/unit/api/test_rotas_educacao.py` (portão 401/402/403 por rota, CSRF, quiz sem gabarito, A × B, treino 201/409/404/422/503, conteúdo real servido sem gabarito), `tests/integracao/test_educacao_pg.py` (PostgreSQL real: progresso/certificado/treino A × B, resposta única, CHECKs, limites do histórico, migração 0004 desce e sobe).
- Vitest: `tests/educacao/` (conteúdo real: Markdown suportado, figuras existentes, **toda figura renderiza** com selo e largura de vela padrão; Markdown seguro; aula + quiz; trilhas; plano sem cursos; glossário → aula; treino ponta a ponta com fetch simulado).
- Playwright (`e2e/educacao.spec.ts`, backend simulado servindo a aula **real** do repositório): /aprender → aula → quiz corrigido; "aprenda" do terminal → aula; /treino passado → decisão → revelação.

## Adiado

- Trechos reais da Binance nas figuras das aulas (precisa de um job de CI que extraia e grave os JSON com data e símbolo).
- Editor de aulas no admin (design §6) e revisão do cliente antes de publicar (o conteúdo está pronto para revisão em PR).
- Página pública de verificação de certificado pelo código.
- Treino com 1 s na liquidação e expiração de 1 minuto.
- Divergência encontrada: o glossário do frontend diz que a pressão compradora é "acima de 50%", mas o backend envia de −1 a +1 (a aula explica a escala real). Corrigir o texto do glossário e a barra do painel fica para quem mantém o terminal.
