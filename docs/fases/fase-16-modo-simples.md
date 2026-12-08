# Fase 16 — Modo Simples e acertos da revisão da HUD

Aprovada pelo cliente em 2026-12-08. Referência visual: `docs/design/2026-12-08-modo-simples.html` (mockup de celular; o desktop usa duas colunas com os mesmos blocos).

## Modo Simples

- **Alternador "Simples / Completo"** (`components/simples/AlternadorSimples.tsx`), salvo em `layout.simples` (servidor e navegador). Convive com Essencial/Avançado, que continuam dentro do Completo. Aparece no cabeçalho do Modo Simples e na barra superior da HUD. A rota `/terminal` escolhe a tela (`EntradaTerminal`); sem preferência salva, abre o Completo como antes.
- **Tela** (`ModoSimples.tsx`): seletor BTC/ETH com preço e variação de 24 h ao vivo, mini-gráfico (24 barras de 1 h), "O que fazer agora", "Últimos sinais", aviso e rodapé de risco. No celular é uma coluna (390 px); a partir de `lg`, duas colunas.
- **"O que fazer agora"**: um cartão grande por expiração (1m, 5m, 15m, 30m, 1h) com COMPRAR, VENDER ou ESPERAR. Dados **só** de `/api/sinais` e do canal `sinais:SIMB`.
  - COMPRAR/VENDER: faixa de preço (`preco_referencia ± tolerancia_preco`), "entre até HH:MM" e contagem pelo **relógio do servidor** (com a mesma margem de 1 s do terminal), "vence HH:MM" (`vencimento_t`, só se o servidor informar), acerto histórico com n e botão **Entrei** (um toque, diário). Passada a janela, o cartão volta a ESPERAR.
  - ESPERAR: "Sem vantagem comprovada agora." ou o `motivo` do backend quando for uma frase própria (as mensagens internas "sem modelo/motor" não aparecem).
  - **Acerto histórico**: WIN/(WIN+LOSS) dos sinais públicos já liquidados da expiração nos últimos 30 dias (`/api/sinais/historico`), com n = casos decididos. Sem casos, a tela diz isso.
- **Nunca aparecem**: Leitura da IA, situações, análise detalhada nem qualquer direção que não seja um cartão aprovado. O Modo Simples não chama `/api/analise` nem `/api/situacoes`.
- **Últimos sinais**: sinais públicos já liquidados (WIN/LOSS) de `/api/sinais/area`, do mais novo ao mais antigo; vazio mostra "Ainda não há sinais encerrados."
- **Aviso** "Avisar quando aparecer COMPRAR ou VENDER" (`layout.avisarSinais`): usa o aviso na tela e a Notification API existentes (`lib/notificar.ts`); pede a permissão ao ligar. Vale para o ativo escolhido, com a aba aberta (web push segue para depois da hospedagem). Sinais já ativos ao abrir a tela não geram aviso.
- **Backend**: `Sinal.vencimento_t` (opcional) em `/api/sinais` e no canal; ver `docs/api/contrato-v1.md`.

## Acertos da revisão da HUD (PR #30)

- `primitivaCamadas.ts`: a lista de elementos é calculada uma vez por quadro e dividida entre o passe de fundo e o da frente.
- `ProvedorSessao.salvarLayout`: gravação com atraso de 300 ms, mesclagem por ref e uma requisição por vez, sempre com o layout mais recente (alternâncias rápidas não perdem mudanças nem chegam fora de ordem). Ao sair da tela, grava o que ficou pendente.
- Etiqueta de pivô: preenchimento sólido com a cor do texto (legível no tema claro); o teste de contraste cobre as cores do canvas (`coresCamadas`).
- **Camadas por tempo gráfico**: `GET /api/camadas?simbolo&tg` calcula pivôs, BOS/CHoCH, zonas e regimes no próprio `tg` (300 períodos) com `montar_camadas_tempo` (reaproveita `montar_camadas`). Causal: só períodos encerrados entram; os instantes são aberturas de candles do `tg`. O gráfico pede `/api/camadas` de 3m em diante; em 1m continua usando `Analise.camadas`.
- Comentário do corte de zonas em `camadas.py` agora descreve o código (2+ toques; as mais próximas primeiro).

## Testes

- Python: `tests/unit/analise/test_camadas_tempo.py` (causalidade, período em formação, alinhamento em 1h/1d), rota `/api/camadas` e `vencimento_t` em `test_rotas.py` / `test_rotas_sombra.py`.
- Vitest: `tests/simples` (regras, ESPERAR, ausência de Leitura/situações, contagem com relógio do servidor, alternador salvo, aviso), `tests/sessao/layout-debounce`, `tests/terminal/camadas-tempo`, primitiva (quadro único, pivô sólido, 1h/1d) e contraste do canvas.
- Playwright (`e2e/modo-simples.spec.ts`): capturas `capturas/simples-celular.jpg` e `capturas/simples-desktop.jpg`, alternador persistindo ao recarregar.
