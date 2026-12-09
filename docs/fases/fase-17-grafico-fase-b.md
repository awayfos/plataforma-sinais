# Fase 17 — Gráfico fase B: desenhos e indicadores como no TradingView

Origem: feedback do cliente ("testando as linhas de tendência, está bem ruim; se as ferramentas e os indicadores funcionassem como no TradingView, seria perfeito"). Branch `grafico-fase-b`.

## Defeitos encontrados na leitura do código anterior

1. Selecionar e arrastar eram dois passos: o primeiro clique só selecionava; só então o arraste funcionava.
2. Não havia alças: não dava para mover uma ponta; só o desenho inteiro.
3. Sem realce ao passar o mouse e sem rótulos de preço/tempo nos eixos durante o desenho.
4. A prévia (linha seguindo o mouse) existia só para tendência e raio; a zona não tinha prévia.
5. Sem estilo (cor, espessura, tracejado), sem estender para os lados, sem bloquear, duplicar ou ocultar.
6. Sem barra flutuante, menu de botão direito ou diálogo de configurações; só Delete e Esc.
7. Zona selecionável apenas pelas bordas; linha horizontal sem rótulo editável.
8. Ímã desligado por padrão, sem Ctrl para alternar e sem Shift para horizontal.
9. A barra de ferramentas ficava escondida abaixo de `lg` (sem toque no celular).
10. Só 5 ferramentas; sem árvore de objetos, sem ocultar/bloquear todos.
11. Indicadores: cinco interruptores fixos, uma instância de cada, sem legenda por painel (olho, engrenagem, ×), sem abas de configuração, sem visibilidade por tempo gráfico.

## Desenhos

- **Modelo** (`lib/api/tipos.ts`, `lib/grafico/desenhos.ts`): todo desenho tem `id`, `oculto?`, `bloqueado?` e `estilo?` (`cor`, `espessura`, `linha`, `estenderEsq`, `estenderDir`). Âncoras em tempo (ms UTC, abertura da barra) e preço, então acompanham zoom, rolagem e troca de tempo gráfico. Persistência por ativo (vale em todos os tempos), com o limite de 60 KB e o arredondamento às casas do ativo. A leitura descarta o que não tiver o formato certo e limpa estilo inválido.
- **Ferramentas**: linha de tendência, raio, linha estendida, linha horizontal, raio horizontal, linha vertical, canal paralelo (3 cliques), retângulo, zona de preço, Fibonacci (0, 0,236, 0,382, 0,5, 0,618, 0,786 e 1, com rótulos de nível e preço), texto, régua (Δ, %, barras, tempo) e posição long/short (entrada, stop, alvo, R:R, % de cada lado). Atalhos Alt + T/R/E/H/J/V/C/Z/X/F/N/M/L/S.
- **Criação**: dois cliques (ou pressionar-arrastar-soltar) com prévia ao vivo e rótulos nos eixos; no toque, toque-toque. A tendência mostra a variação % e o número de barras enquanto se desenha ou arrasta.
- **Ímã** ligado por padrão: grudar no O/H/L/C da barra (14 px); **Ctrl** inverte por um momento; **Shift** prende na horizontal.
- **Seleção e edição**: realce ao passar o mouse; um clique seleciona e já arrasta; alças para mover uma ponta; arrastar o corpo move tudo; bloqueado só seleciona. **Mini-barra flutuante**: cor, espessura, estilo, estender à esquerda/direita, bloquear, duplicar, configurações, remover. **Menu de botão direito** com as mesmas ações, **duplo clique** abre o diálogo de configurações. Delete/Backspace remove; Esc cancela o desenho em curso e depois solta a seleção.
- **Árvore de objetos** (botão "Objetos" na barra de desenho): lista, mostrar/ocultar, bloquear, remover, e ocultar/bloquear todos.
- **Desfazer/refazer** (Ctrl+Z / Ctrl+Y): todas as ações passam pelo mesmo histórico (criar, mover, estilo, bloquear, ocultar, duplicar, remover).
- **Arquitetura**: `lib/grafico/geometria.ts` monta uma "cena" (formas, rótulos, alças) por desenho; a primitiva (`primitivaDesenhos.ts`) pinta essa cena e o hit-test usa a mesma, então o que se vê é o que se clica. Substitui as linhas de preço e a primitiva de zonas dos desenhos.

## Indicadores

- **Janela "Indicadores"** (botão "+ Indicadores"): busca e categorias; cada clique adiciona uma instância nova (várias EMAs, por exemplo).
- **Conjunto**: EMA, SMA, Bollinger, VWAP (só intradiário), RSI, MACD, RSI Estocástico, ATR, OBV, Volume (com média), Ichimoku e SuperTrend (`lib/grafico/indicadores/catalogo.ts`).
- **Legenda** na própria janela do gráfico ou do painel: nome com entradas ("EMA 21 close"), valores no cursor, olho (ocultar), engrenagem (configurações) e × (remover); nos painéis, mover para cima/baixo, maximizar e minimizar.
- **Configurações**: abas Entradas (períodos, fonte), Estilo (cor, espessura e visibilidade de cada linha; níveis editáveis, como RSI 30/70) e Visibilidade (tempos gráficos).
- **Painéis**: osciladores em painéis próprios, com divisor arrastável (do lightweight-charts).
- **Cálculo**: `MotorIndicador` tem a mesma semântica de `IndicadoresIncrementais` (tick recalcula só a última barra; barra atrasada recalcula dali até o fim); testes comparam com `lib/indicadores.ts` e com `IndicadoresIncrementais`, e com valores de referência.
- Persistência em `layout.instanciasIndicadores` (validada ao ler, máximo 20). Os interruptores antigos foram removidos (ver "Perfil padrão 15m e migração" abaixo).

## Camadas da análise (pedido do cliente sobre a captura do BTC 1m)

- Rótulos BOS/CHoCH/HH sem sobreposição: empilham por prioridade (zona, CHoCH, BOS, pivô) e o que não couber some. Eventos iguais em até 3 barras viram um só; ficam os 6 BOS/CHoCH mais recentes.
- Zonas que se sobrepõem ou ficam a até 0,25×ATR viram uma (máximo de toques, maior força). Mais antigas e mais fracas ficam mais transparentes; zona fechada além do lado oposto (com folga de 0,25×ATR) deixa de ser desenhada.
- API reservada para a "faixa de consolidação": `CamadasAnalise.consolidacoes` (`topo`, `base`, `t_inicio`, `status`) e `VisibilidadeCamadas.consolidacao`. Os interruptores existentes foram mantidos.

## Limite de tamanho do layout e cancelamento (revisão do PR)

- O servidor mede o layout em JSON compacto (`separators=(",", ":")`, `contas/servico.py`), com teste; o cliente usa a mesma medida e guarda margem de 56 KB contra o limite de 64 KB.
- Cada mutação (texto, estilo, ocultar/bloquear todos, instâncias de indicador, novo desenho) confere o tamanho antes: se estourar, só aquela mudança é recusada com "limite de desenhos atingido" e nada vira passo de desfazer. Um desenho grande nunca impede salvar tempo gráfico, favoritos ou indicadores. O 201º desenho também é recusado.
- `periodo()` é cancelável (token de geração): novo período, troca de tempo gráfico ou de ativo e desmontagem interrompem a execução anterior, sem `fitContent`, aviso ou paginação do ativo errado.
- Rótulos Long/Short nunca ficam invertidos (o lado é derivado de alvo e stop).

## Limitações conhecidas

- Ichimoku: Senkou A/B são projetadas `deslocamento` barras à frente da última (pontos futuros na série); Chikou é deslocada para trás. A nuvem não é preenchida: o lightweight-charts 5.3 não tem preenchimento entre duas séries e uma primitiva própria ficou fora do escopo.
- Maximizar/minimizar painel usa alturas fixas; não é persistido.
- O menu de botão direito só abre sobre um desenho; fora dele vale o menu do navegador.

## Testes

- Vitest: `tests/grafico/desenhos-b.test.ts` (geometria, hit-test, ímã/Shift, âncoras, serialização, desfazer), `tests/grafico/indicadores-b.test.ts` (cada indicador, motor incremental, instâncias), `tests/hud/camadas-b.test.ts`.
- Playwright: `e2e/grafico-fase-b.spec.ts` (tendência: dois cliques, mover, cor, desfazer; RSI: adicionar e mudar o período), com capturas em `capturas/`.

## Perfil padrão 15m e migração dos interruptores legados

O cliente aprovou um perfil "15m" como padrão de todos os usuários, mas a lista exata não consta em `docs/` (busca por "perfil" e "15m" em `fase-17*`, `PROGRESSO.md` e na auditoria). **Escolha feita** (conjunto sensato para expirações binárias de 15 min, editável pelo usuário): EMA 9 e EMA 21 (sobre o preço), VWAP (só intradiário), RSI 14 em painel próprio e Bollinger 20/2 **oculto** (o olho da legenda liga). Fica em `lib/grafico/indicadores/migracao.ts` (`perfilPadrao15m`); se o cliente passar outra lista, só esse arquivo muda.

- **Quem recebe**: quem não tem nenhum layout de indicadores salvo (`instanciasIndicadores`, `indicadores` e `configIndicadores` ausentes), incluindo usuários novos. É derivado na leitura: abrir o terminal **não grava** nada; o perfil só vai para o servidor quando o usuário muda um indicador.
- **Nunca sobrescreve**: `instanciasIndicadores` salvas (inclusive a lista vazia, escolha deliberada) valem como estão.
- **Migração do legado**: `layout.indicadores` (interruptores) e `layout.configIndicadores` (períodos e cores) viram instâncias (EMA rápida e lenta, Bollinger, VWAP, RSI, MACD), com os mesmos períodos e cores. Os padrões antigos (EMA e RSI ligados) valem para chaves ausentes de um `indicadores` salvo. Se já há instâncias salvas, o legado ainda ligado é acrescentado sem duplicar (mesmo tipo e entradas). Na primeira mudança de indicadores o layout grava as instâncias e **remove** `indicadores` e `configIndicadores`. O legado efetivo é o que a versão anterior exibia: `{EMA: ligada, RSI: ligado, demais desligados, ...layout.indicadores}` com `configIndicadores`; vale também para quem tem instâncias salvas sem chaves legadas (ex.: EMA 12/26 customizada). A marca `layout.indicadoresMigrados = true`, gravada na primeira mudança, evita reacrescentar o que o usuário removeu depois. **Limite de 20**: nada é descartado; o que não couber fica pendente, as chaves legadas e a marca não são gravadas, e o terminal avisa "N indicadores antigos não couberam no limite de 20" até haver espaço.
- **Menu**: a barra do gráfico não tem mais os interruptores nem "Configurar períodos e cores…" (cada instância tem as próprias configurações). O menu que sobrou, só com as camadas da análise, chama-se "Camadas". Em "+ Indicadores" há o botão **Restaurar padrão 15m** (pede confirmação e troca todas as instâncias pelo perfil).
- Testes: `tests/grafico/perfil-15m.test.ts`, `tests/terminal/indicadores-layout.test.tsx`, `tests/terminal/dialogo-indicadores.test.tsx`, `tests/terminal/barra-ferramentas.test.tsx`.
