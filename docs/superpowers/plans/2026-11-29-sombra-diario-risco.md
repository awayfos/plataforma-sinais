# Modo sombra, área de sinais, diário de operações e gestão de risco — Plano de implementação

> **Para agentes:** sub-skill obrigatória: superpowers:executing-plans (execução nativa, aprovada pelo coordenador). Passos com caixas (`- [ ]`).

**Objetivo:** deixar o produto útil antes de qualquer sinal aprovado: motor de sinais ao vivo em modo sombra com liquidação automática e desligamento automático; área de sinais e marcações no gráfico; diário de operações de esforço zero ("Entrei"), com importação, estatísticas e relatório semanal; gestão de risco; perfil Polarium.

**Arquitetura:** núcleo puro e testável localmente em `sinais/operacoes/` (janela, liquidação, monitor, estratégias) e `sinais/diario/` (estatísticas, importação, risco, imagens); portas de persistência com dublê em memória + PostgreSQL (migração 0003) cobertas pelos mesmos casos de contrato; processos `motor_sinais` (consome `analise.atualizada`) e `liquidador` (laço por relógio); rotas FastAPI novas; frontend Next 16 com lógica pura em `src/lib/` e componentes testados com Vitest + Playwright com backend falso.

**Pilha:** Python 3.13, FastAPI 0.165, SQLAlchemy Core async, Alembic, Redis Streams; Next 16, React 19, Lightweight Charts 5.3 (`createSeriesMarkers`), Vitest 4, Playwright 1.65.

**Especificação:** pedido do coordenador (2026-11-29, com os dois acréscimos do cliente), design `docs/superpowers/specs/2026-11-25-plataforma-sinais-design.md` §5, §12.6–§12.9, §15 e design do motor de situações (`fase-06c-situacoes`, commit `a2d1e32`) §7–§9c.

## Restrições globais

- Todo texto de tela, identificador, documentação, commit e PR em português do Brasil.
- **Nenhum sinal inventado.** Estratégias só emitem candidato a partir de um campeão aprovado no registro (com preditor ao vivo) ou de um detector registrado; o registro de detectores começa vazio.
- `/api/sinais` continua AGUARDAR para clientes até existir estratégia aprovada com modo `publico`. Sinais `sombra` só para admin.
- Liquidação pela regra Exnova: vencimento alinhado ao relógio (`RegraVencimento`), preço do candle de 1 s que termina no vencimento (tolerância 2 s; senão 1m na fronteira), WIN/LOSS/EMPATE/SEM_DADO; empate devolve o valor e fica fora da taxa.
- Desligamento §12.9 / §9b.4: nos últimos 100 sinais públicos decididos, Wilson **superior** < p* → desliga (modo volta a `sombra`) e alerta; Wilson **inferior** < p* → só alerta. p* = 1/(1+payout vigente).
- Diário: **nunca** pedir nem guardar credenciais de corretora. Isolamento estrito por usuário (toda consulta filtra pelo usuário da sessão; nenhuma rota de cliente recebe id de usuário). Print ≤ 2 MiB, só PNG/JPEG conferidos pelos bytes mágicos, guardado no banco (`BYTEA`), servido só ao dono com `Content-Disposition: attachment` e `nosniff`.
- Resultado automático do diário: "resultado pela Binance; a corretora pode diferir".
- Aprendizado da IA **não** usa diários (usa o modo sombra). Diários só entram em conjunto anonimizado com consentimento explícito (caixa + texto LGPD); o admin vê só agregados de quem consentiu, com no mínimo 5 usuários por célula.
- Sem martingale: aviso explícito na gestão de risco.
- Polarium: mesmas regras da Exnova como **hipótese** declarada em todas as expirações.

## Foco de revisão

1. Sinal cujo vencimento cai numa lacuna de 1 s (coletor parado) → SEM_DADO, nunca WIN/LOSS inventado (teste em `test_liquidacao.py`).
2. Usuário B tenta ler/editar/apagar operação ou print de A pelo id → 404 igual a inexistente (teste de contrato do repositório + integração com banco real).
3. Texto colado com linhas vazias, separador misto (tab e vários espaços), vírgula decimal e "R$" → prévia com erro por linha, sem derrubar as boas (teste em `test_importacao.py`).
4. Upload com extensão `.png` mas bytes de outro tipo, ou > 2 MiB → 422 (`print_invalido`/`print_grande`) (teste de rota e de `imagens.py`).
5. "Entrei" sem preço ao vivo disponível → 409 `preco_indisponivel`, nada gravado; edição depois de 5 min → 409 `edicao_encerrada` (testes de serviço).

---

## Estrutura de arquivos

Backend (`backend/src/sinais/`):
- `corretoras/regras.py` — + `POLARIUM`, `PERFIS`, `perfil_corretora(nome)`, `Resultado.EMPATE` (mantém `TIE` como alias? não: novo enum `ResultadoOperacao` em `operacoes/liquidacao.py`).
- `operacoes/janela.py` — `janela_do_sinal(decisao_t, expiracao, regra, margem_ms=2000) -> Janela | None`.
- `operacoes/liquidacao.py` — `ResultadoOperacao`, `preco_no_instante(candles_1s, candles_1m, t)`, `liquidar_operacao(direcao, entrada, final) `.
- `operacoes/monitor.py` — `avaliar_trava(resultados, payout, n=100) -> DecisaoTrava`.
- `operacoes/estrategias.py` — `Estrategia` (Protocol), `Candidato`, `EstrategiaCampeaoV2`, `RegistroDetectores` (vazio), `estrategias_padrao(...)`.
- `operacoes/modelos.py` — dataclasses `SinalRegistrado`, `NovoSinal`, `EstadoEstrategia`, `Alerta`.
- `operacoes/repositorio.py` — Protocol `RepositorioSinais` + `RepositorioSinaisMemoria`.
- `operacoes/motor.py` — `MotorSinais.processar(simbolo, t_decisao, preco, atr)`; `operacoes/liquidador.py` — `Liquidador.rodar_uma_vez(agora)`.
- `operacoes/resumo.py` — `resumo_por_estrategia(sinais, payouts)` com Wilson.
- `diario/modelos.py`, `diario/repositorio.py` (Protocol + memória), `diario/servico.py` (`ServicoDiario`), `diario/estatisticas.py`, `diario/importacao.py`, `diario/imagens.py`, `diario/risco.py`, `diario/csv.py`.
- `persistencia/tabelas_operacoes.py`, `persistencia/repositorio_sinais_pg.py`, `persistencia/repositorio_diario_pg.py`.
- `migracoes/versions/0003_sombra_diario.py`.
- `processos/motor_sinais.py`, `processos/liquidador.py`.
- `api/rotas/diario.py`, `api/rotas/sombra.py` (admin), alterações em `rotas/mercado.py`, `rotas/publico.py`, `rotas/admin.py` (payout por corretora), `api/servicos.py`, `api/esquemas.py`, `api/sinais_ao_vivo.py`, `processos/api.py`.

Frontend (`frontend/src/`):
- `lib/api/tipos.ts`, `lib/api/endpoints.ts` (+ `requisicao` com corpo binário).
- `lib/risco.ts` (equilíbrio, tamanho de posição, alertas de stop e sequência), `lib/marcadores.ts` (marcações do gráfico a partir de `SinalAoVivo`), `lib/sinais.ts` (+ Wilson).
- `components/sinais/AreaSinais.tsx`, `CartaoSinalAoVivo.tsx`, `BotaoEntrei.tsx`.
- `components/diario/Diario.tsx`, `ListaOperacoes.tsx`, `FormOperacao.tsx`, `Estatisticas.tsx`, `RelatorioSemanal.tsx`, `Importar.tsx`, `Preferencias.tsx`.
- `components/risco/GestaoRisco.tsx`, `AlertaRisco.tsx`.
- `components/admin/ModoSombra.tsx`, `components/admin/AgregadoDiario.tsx`; `EditorPayout.tsx` com seletor de corretora.
- Páginas: `app/(app)/diario`, `app/(app)/risco`, `app/(app)/admin/sombra`, `app/(app)/admin/diario`.
- `components/terminal/Grafico.tsx` (prop `marcadores`), `Terminal.tsx` (área de sinais + botões Entrei).

---

### Tarefa 1: núcleo puro de sinais (janela, liquidação, monitor, Polarium)

**Arquivos:** `corretoras/regras.py`, `operacoes/{janela,liquidacao,monitor}.py`; testes `tests/unit/operacoes/test_{janela,liquidacao,monitor}.py`, `tests/unit/corretoras/test_regras.py`.

**Interfaces produzidas:**
- `Janela(vencimento_t: int, janela_ate: int)`; `janela_do_sinal(decisao_t: int, expiracao: Expiracao, regra: RegraVencimento, margem_ms: int = 2000) -> Janela | None` (None se `janela_ate < decisao_t`).
- `ResultadoOperacao(StrEnum)`: `WIN, LOSS, EMPATE, SEM_DADO`.
- `preco_no_instante(velas_1s: Sequence[Candle], velas_1m: Sequence[Candle], t: int, tolerancia_ms: int = 2000) -> Decimal | None` — fechamento do 1 s com fim em `(t − tol, t]` mais recente; senão abertura do 1m que abre em `t`.
- `liquidar_operacao(direcao: Direcao, entrada: Decimal | None, final: Decimal | None) -> ResultadoOperacao`.
- `DecisaoTrava(desligar: bool, alertar: bool, n: int, wilson_inf: float | None, wilson_sup: float | None, p_estrela: float)`; `avaliar_trava(resultados: Sequence[ResultadoOperacao], payout: float, n: int = 100) -> DecisaoTrava` (só WIN/LOSS contam; só decide com n decididos completos).
- `POLARIUM: PerfilCorretora` (hipóteses = todas), `PERFIS: dict[str, PerfilCorretora]` com chaves `"exnova"`, `"polarium"`.

- [ ] Testes: 1m decidido 00:30:00 → vencimento 00:31:00, janela até 00:30:27,999 (corte 30 s − margem 2 s); 15m decidido 00:41:00 → vence 00:45:00? (00:41 → próximo 00:45 só tem 4 min < corte 5 min → 01:00); lacuna de 1 s no vencimento → SEM_DADO; empate; Wilson superior abaixo de p* com 100 LOSS-pesados desliga; 99 sinais não decide; Polarium com hipóteses em todas.
- [ ] Rodar (falha), implementar, rodar (passa), ruff + mypy, commit.

### Tarefa 2: estratégias, repositório de sinais, motor e liquidador

**Interfaces:**
- `Candidato(estrategia: str, simbolo: str, expiracao: Expiracao, direcao: Direcao)`.
- `Estrategia` Protocol: `nome: str`; `so_sombra: bool`; `avaliar(simbolo: str, velas_1m: Sequence[Candle]) -> list[Candidato]` (decisão = abertura da última vela + 60 s; só velas fechadas).
- `EstrategiaSituacoes(variacoes=VARIACOES, janela_min=1440, expiracoes=(Expiracao.M15,))` — roda `sinais.situacoes.motor.detectar_todas` (PR #18) na janela e devolve os eventos **da última decisão**, sem conflito (§9b.6), com nome `situacao:<variação>:<espelho>`; `so_sombra = True` (nenhuma situação aprovada: nunca pública).
- `EstrategiaCampeaoV2(campeao: BuscaCampeao, preditor: Preditor | None)` — sem campeão ou sem preditor ao vivo → `[]`; `Preditor = Callable[[str, str, str, Mapping], Direcao | None]`.
- `estrategias_padrao(campeao, preditor) -> list[Estrategia]` = `[EstrategiaCampeaoV2, EstrategiaSituacoes]`.
- `NovoSinal` com os campos do pedido: `estrategia, simbolo, direcao, expiracao_s, decisao_t, janela_ate, preco_referencia: Decimal, tolerancia: Decimal | None, vencimento_t, modo: Literal["sombra","publico"]`; `SinalRegistrado = NovoSinal + id: str (uuid7-like), preco_entrada, preco_final, resultado, liquidado_em`.
- `RepositorioSinais`: `inserir(NovoSinal) -> SinalRegistrado | None` (None se já há ativo para estrategia×simbolo×expiração), `pendentes(ate: int) -> list[SinalRegistrado]`, `liquidar(id, preco_entrada, preco_final, resultado, agora)`, `listar(modo: str | None, simbolos, inicio, fim, limite) -> list`, `ultimos_decididos(estrategia, simbolo, expiracao_s, modo, n)`, `estado(estrategia, simbolo, expiracao_s) -> EstadoEstrategia | None`, `definir_estado(...)`, `alertar(Alerta)`, `alertas(limite)`.
- `MotorSinais(estrategias, repo, aprovada: Callable[[str,str,str], bool], perfil=EXNOVA)`; `async processar(simbolo, velas_1m) -> list[SinalRegistrado]` (modo `publico` só se `not so_sombra`, aprovada e estado não desligado; tolerância = 0,5 × ATR(14) de 1m; preço de referência = fechamento da última vela). Processo consome `candle.fechado` (grupo `motor_sinais`) com a mesma janela/pendentes do `motor_analise`.
- `Liquidador(repo_sinais, repo_candles, payouts: Callable[[str,int], float], relogio, atraso_entrada_ms=2000)`; `async rodar_uma_vez() -> int` liquida pendentes com `vencimento_t + 3000 <= agora`, entrada = preço em `decisao_t + atraso`, e roda `avaliar_trava` nos públicos.
- Contrato `tests/contrato/repositorio_sinais.py` rodado em memória (unit) e no PG (integração, Tarefa 3).

- [ ] Testes: motor sem estratégias não grava nada; estratégia falsa (dublê de teste rotulado) grava sombra; aprovada grava público; um ativo por combinação; liquidador WIN/LOSS/SEM_DADO e desligamento com alerta.
- [ ] Implementar, verificar, commit.

### Tarefa 3: migração 0003 + repositórios PostgreSQL (sinais e diário) + processos

**Tabelas:** `sinais_ao_vivo` (UUID texto PK, campos acima, índice único parcial de ativo `(estrategia, simbolo, expiracao_s) WHERE resultado IS NULL`), `estrategias_estado`, `alertas_admin`, `diario_operacoes`, `diario_prints`, `diario_preferencias`; seed `polarium` em `corretoras`/`corretora_ativos`. CHECKs: modo, direção, resultado, expiração, tamanho do print ≤ 2 MiB, tipo do print.
- [ ] `test_migracoes.py`: downgrade para 0002 remove as tabelas novas e o seed Polarium; upgrade de novo. `banco.py`: truncar tabelas novas.
- [ ] `test_repositorio_sinais_pg.py`, `test_repositorio_diario_pg.py` rodando os contratos.
- [ ] `processos/motor_sinais.py` (grupo `motor_sinais` em `analise.atualizada`) e `processos/liquidador.py` (laço de 1 s), serviços no Compose.
- [ ] Commit.

### Tarefa 4: diário (domínio)

**Interfaces:**
- `Operacao` dataclass: `id, usuario_id, simbolo, direcao, expiracao_s, corretora, entrada_t, preco_entrada: Decimal | None, valor_centavos, payout, nota, setup, origem ("toque"|"manual"|"importado"), sinal_id, vencimento_t, resultado, resultado_fonte ("binance"|"manual"|None), preco_final, print_id, criado_em`.
- `RepositorioDiario`: `inserir`, `obter(usuario_id, id)`, `listar(usuario_id, inicio, fim)`, `atualizar(usuario_id, id, campos)`, `apagar(usuario_id, id)`, `pendentes_binance(ate)`, `liquidar(id, ...)`, `salvar_print(usuario_id, tipo, dados) -> int`, `obter_print(usuario_id, id)`, `preferencias(usuario_id)`, `salvar_preferencias(usuario_id, p)`, `agregado_consentido() -> list[...]`.
- Acréscimos do cliente: **"Entrei" com um toque** é a captura principal (cartão de sinal e painel de análise; Compra/Venda rápido sem sinal): instante = relógio do servidor, preço = último preço ao vivo, corretora + payout + valor das preferências; editável por 5 min. **Relatório semanal** automático. **Importar histórico** sem credenciais: texto colado (parser genérico tab/espaços + mapeamento de colunas salvo por corretora e usuário, prévia, validação por linha, duplicados por hora+ativo+direção+valor, confirmação) e print do histórico (≤ 2 MiB, PNG/JPEG; leitura automática "em breve"). Formato exato da Exnova: TODO + fixture reservada. Extensão do navegador: próximo passo documentado (depende dos termos de uso).
- `ServicoDiario(repo, relogio, preco_ao_vivo: Callable[[str], Decimal | None], payout_vigente)` com `entrei`, `criar`, `editar` (toque: 5 min), `apagar`, `listar`, `estatisticas`, `relatorio_semanal`, `risco_hoje`, `previa_importacao`, `importar`, `csv`.
- `estatisticas.py`: `resumir(ops) -> Resumo` (n, win, loss, empate, taxa, wilson, lucro_centavos, payout_medio, equilibrio, sequências max/atual, por expiração/hora/dia da semana/setup em America/Sao_Paulo).
- `importacao.py`: `Mapeamento` (índices de colunas), `ParserGenerico`, `PARSERS = {"generico": ..., "exnova": ParserGenerico (TODO formato exato), "polarium": ...}`, `previa(texto, mapeamento, existentes) -> list[LinhaPrevia]` com erros e duplicados (hora+ativo+direção+valor).
- `imagens.py`: `validar_print(dados: bytes) -> str` (mime) ou `ErroPrint`.
- `risco.py`: `estado_risco(ops_hoje, prefs) -> EstadoRisco` (resultado do dia, stop de perda/ganho atingido, perdas seguidas ≥ limite).
- [ ] Testes de cada módulo (isolamento A/B no contrato do repositório), commit.

### Tarefa 5: rotas da API + contrato

- `/api/sinais` (públicos ativos substituem AGUARDAR), `/api/sinais/area?simbolo=`, `/api/sinais/historico` real, `/api/publico/estatisticas` real.
- `/api/admin/sombra/sinais`, `/api/admin/sombra/resumo`, `/api/admin/alertas`, `/api/admin/diario/agregado`, `/api/admin/corretoras/{corretora}/payout` (exnova, polarium).
- `/api/diario/*` (ver contrato). Dependência `Assinante` para leitura, `Mutacao` + assinatura nas mutações.
- [ ] `tests/unit/api/test_rotas_diario.py`, `test_rotas_sombra.py` (isolamento A/B, admin só agregados, upload), atualizar `test_matriz_autorizacao` e `test_todas_as_rotas_do_contrato_existem`, regenerar `openapi-v1.json` pelo CI. Commit.

### Tarefa 6: frontend — área de sinais, marcações, Modo sombra

- [ ] Testes Vitest: `marcadores.test.ts` (entrada no candle e preço, linha do vencimento, resultado), `area-sinais.test.tsx` (cartão "VENDA · BTCUSDT · 15 min", contagem, WIN/LOSS/EMPATE, taxa + n), `modo-sombra.test.tsx` (Wilson e p*). Dados simulados só nos testes, rotulados.
- [ ] Implementar, commit.

### Tarefa 7: frontend — diário, importação, risco, payout por corretora

- [ ] Testes Vitest: `risco.test.ts` (equilíbrio 0,86 → 53,76%; posição 2% de R$ 1.000 = R$ 20; alerta de stop e de sequência), `diario.test.tsx` (lista, Entrei, edição bloqueada após 5 min, "resultado pela Binance; a corretora pode diferir"), `importar.test.tsx` (mapeamento, prévia, confirmar), `payout.test.tsx` (Polarium).
- [ ] E2E Playwright `e2e/diario.spec.ts`, `e2e/sombra.spec.ts`; real: `e2e-real/diario-real.spec.ts`.
- [ ] Commit.

### Tarefa 8: documentação e PR

- [ ] `docs/api/contrato-v1.md`, `docs/fases/fase-11-sombra-diario.md`, `docs/PROGRESSO.md`.
- [ ] PR para `main` via `gh api`, CI verde em todos os jobs, sem merge.
