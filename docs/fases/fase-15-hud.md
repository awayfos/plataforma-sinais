# Fase 15 — Nova HUD do terminal

Aprovada pelo cliente em 2026-12-08. Referências: `docs/design/2026-12-08-hud-conceito.html` (cores, fontes, layout e textos exatos) e `docs/design/referencia-cliente-tradingview.png`. O visual é inspirado em plataformas de gráfico, sem usar logotipo, nome ou marca de terceiros.

## O que entrou

- **Tokens de tema** (`globals.css`): paleta escura do conceito (Inter + JetBrains Mono) e tema claro, que só troca os valores das mesmas variáveis (`html[data-tema="claro"]`). Todo o app muda junto. Texto e fundos com contraste >= 4,5:1 nos dois temas. O tema salvo é aplicado por um script inline antes da pintura (sem piscar).
- **Casca (`components/hud`)**: `AppShell` (barra superior, ferramentas de desenho à esquerda, gráfico, períodos, doca, painel direito), `BarraSuperior` (busca, preço, variação, estatísticas de 24 h, Ao vivo + latência, Essencial/Avançado, alertas, menu do usuário com tema e sair), `BarraDesenho` (vertical), `DockInferior` (Mente da IA, Livro de ofertas, Negócios, Diário, Alertas), `PresetsPeriodo` (1D 5D 1M 3M 6M YTD 1A Tudo), `Favoritos` (grupos por classe, mini-gráficos, preço ao vivo), `CartaoAtivo` (faixa do dia e de 52 semanas), `Secao` recolhível, `Esqueleto`, `AjudaAtalhos`.
- **Barra do gráfico** (`BarraFerramentas`, com compatibilidade): tempos, tipo (velas/vazadas), indicadores, camadas da análise, layout (painel direito e doca), log/%, captura (PNG) e tela cheia. As ferramentas de desenho foram para a barra vertical (`semDesenho`).
- **Camadas desenhadas da análise do backend** (`primitivaCamadas.ts`, primitiva de série do lightweight-charts), cada uma com liga/desliga salvo no layout:
  - zonas de oferta/demanda estendidas à direita, com rótulo de toques e força;
  - linhas BOS/CHoCH com etiqueta;
  - rótulos HH/HL/LH/LL;
  - faixas de regime de tendência (desligadas por padrão).
  A geometria é pura e testada (`lib/hud/camadas.ts`); a primitiva só converte tempo/preço em pixels e pinta. Os instantes (candles de 1m) são alinhados à barra do tempo gráfico atual.
- **Backend** (retrocompatível): `Analise.camadas` (opcional) com `pivos`, `eventos`, `zonas` e `regimes`, calculados por `sinais/analise/camadas.py` com as mesmas funções do motor (`pivos`, `estrutura`, `Niveis`), só com dados confirmados. Contrato em `docs/api/contrato-v1.md`. Servidores antigos (sem o campo) funcionam: o menu avisa que a análise ainda não trouxe as camadas.
- **Layout salvo** em `layout.hud` (camadas, seções abertas, aba e estado da doca, painel direito, tema, tipo de vela, escala), lido com validação campo a campo (`lib/hud/layout.ts`).
- **Atalhos** (`lib/hud/atalhos.ts`, tecla `?` mostra a lista): 1–7 tempo gráfico, Shift+Z/E/P/R camadas, `/` ou Ctrl+K busca, T tema, B painel direito, D doca, F tela cheia; Alt+letra e Ctrl+Z/Y seguem como antes.
- **Celular**: gráfico em largura total e barra de abas (Gráfico, Análise, Painéis).
- **Acessibilidade**: botões reais com `aria-label`, `aria-pressed`/`aria-expanded`, abas com setas, diálogos com `aria-modal`, foco visível, `prefers-reduced-motion`, esqueletos de carregamento.

## Encaixes para a frente `inteligencia-ao-vivo`

`<Terminal encaixes={{ leitura, situacao, mente, alertas, alertasAtivos }} />` (`EncaixesTerminal`): o que vier entra nas seções "Leitura da IA" e "Situação agora" do painel direito, na aba "Mente da IA" e "Alertas" da doca e no selo do sino. Sem eles aparece só uma nota curta. Nada foi duplicado.

## Limites conhecidos

- Livro de ofertas: não há fonte de profundidade de mercado; a aba explica isso.
- Tipo de gráfico: velas e velas vazadas. Linha, área e barras OHLC exigem outra série e ficam para depois.
- Latência: ida e volta do ticker de 24 h a cada 30 s (não há ping no WebSocket).
- ~~Barra de 1m da análise projetada na barra do tempo gráfico atual~~: resolvido na fase 16 (`/api/camadas` calcula as camadas no próprio tempo gráfico).

## Testes

- Python: `tests/unit/analise/test_camadas.py` (pivôs, eventos, zonas, regimes, limites) e o campo opcional em `test_motor_analise.py`.
- Vitest: geometria das camadas, layout, atalhos, períodos, mini-gráfico, primitiva (liga/desliga), seção, doca e barra do gráfico.
- Playwright (`e2e/hud.spec.ts`): capturas em escuro/claro, desktop/celular (`capturas/hud-*.jpg`), camadas persistindo ao recarregar, atalhos, seção e busca. Os e2e existentes seguem verdes.
