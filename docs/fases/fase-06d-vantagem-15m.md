# Fase 6d — Vantagem honesta no 15m (derivativos, entrada na janela, meta-rotulagem, radar)

- **Status:** concluída (descoberta + revisão do PR #22). **Nada ligado.** Confirmatória pré-registrada (v2)
  para 2026-12..2027-11, presa à tag `fase-06d-congelada`.
- **Plano:** `docs/superpowers/plans/2026-11-29-vantagem-15m.md`
- **Pré-registro da descoberta:** `docs/laboratorio/2026-11-29-vantagem-15m-pre-registro.md` (+ emendas 1 e 2)
- **Resultado:** `docs/laboratorio/2026-12-01-vantagem-15m-resultado.md` (run 46542642746; relatório
  reconsolidado na run 46579365814)
- **Pré-registro confirmatório:** `docs/laboratorio/2026-12-01-vantagem-15m-pre-registro-confirmatorio.md`

## 1. Pergunta

Qual a maior taxa de acerto honestamente alcançável em opções de 15 min (BTC/ETH, Exnova, payout 0,86,
equilíbrio 53,76%), e com qual frequência? O cliente quer 70%.

## 2. Resposta

- **70% não aparece.** Máximo no 15m: 61,4% com ~1 operação/dia (ETH, só o primeiro minuto da janela,
  n = 443, escolhido depois de ver o teste). Nenhuma linha com n ≥ 300 passa de 62,5%.
- **ETH 15m tem vantagem pequena e consistente** na descoberta (sobrevive ao BH): 55,5% com ~36
  operações/dia, 56,4% com ~20/dia, 57,3% com ~11/dia, 57,5% com ~5/dia; no holdout já visto, 54,0–55,0%.
  Com a faixa incerta de 5 USD contada como perda, ~1,3 p.p. a menos (holdout abaixo do equilíbrio).
- **BTC 15m:** sem vantagem utilizável (52–54,8%).
- **30m:** ETH 56,4% (8/dia) e 58,8% (3,7/dia); BTC 57,5% (3,7/dia, meta-rotulagem); holdout ~54–55%.
- Derivativos, meta-rotulagem, regime, recuo na janela, radar e situações **não acrescentaram nada**
  mensurável. O melhor momento de compra é o **início da janela** (E − 15 min). A vantagem vem de reversão
  de curto prazo no ETH.

## 3. O que foi construído

| Parte | Onde | O que faz |
|---|---|---|
| Derivativos | `dados/derivativos.py` | Leitura e download de klines de futuros, índice de prêmio, funding, metrics (5 min) e bookDepth da Binance |
| `fs-3` | `features/fs3.py` | 31 colunas: taxa agressora do futuro, base, prêmio, funding, OI (atraso de 5 min), long/short, taker, proxy de liquidação, livro ±1/2/5%, sessões NY/Londres |
| Radar | `features/radar.py` | Estado dos últimos 15/60 min (amplitude em USD/ATR, posição na faixa, toques, rompimentos e falhas, pressão) e as 8 células pré-registradas |
| Janela | `vantagem/janelas.py` | Slots da Exnova e as decisões da janela do cliente (10 no 15m, 20 no 30m), rótulo de 1 s |
| Políticas | `vantagem/politicas.py` | P1 (primeiro minuto acima do limiar), recuo k × ATR com prazo, valor esperado |
| Walk-forward | `vantagem/avaliacao.py` | A/B (primário), OOF, C (meta-rotulagem), R (regime), C2 (recuo), P0, momento, I (busca de indicadores), radar |
| Indicadores | `vantagem/indicadores.py` | 105 regras (RSI, Bollinger, EMAs, MACD, divergência × filtros de ADX); busca no treino, seleção na calibração |
| Situações | `vantagem/situacoes_meta.py` | Situações S1–S8 da Fase 6c como primário, com meta-rotulagem juntando ativos e espelhos |
| Estatística | `vantagem/curva.py` | Curva acerto × cobertura, Wilson, faixa incerta, BH, McNemar |
| Cartão | `vantagem/cartao.py` | `VENDER · 15 min · faixa de preço de venda X–Y · Z% de chance (n, IC)` |
| Relatório e CLI | `vantagem/relatorio.py`, `vantagem/executar.py`, `.github/workflows/vantagem.yml` | Um job por ativo + consolidação; seção confirmatória para meses novos |

**Causalidade:** `tests/regressao_vazamento/test_causalidade_fs3.py` compara a linha t calculada com as
fontes cortadas pela disponibilidade (metrics só depois de 5 min, livro até a decisão, funding até a
liquidação) e com o futuro embaralhado. **Validado por mutação programática**: seis vazamentos
(`shift(-1)` no futuro, metrics sem atraso, livro adiantado 45 s, funding do próximo período, `bfill` no
prêmio, radar com vela em formação) fazem o verificador falhar, dentro da própria suíte. As regras de
indicadores têm o mesmo teste de corte e uma mutação (bloco em formação tratado como fechado).

**Prova contra falso negativo:** `tests/unit/vantagem/test_ponta_a_ponta.py` planta um sinal só no `fs-3`
e o caminho inteiro (janela → OOF → B/C → limiar na calibração → P1/recuo no 1 s) o encontra (> 65%);
A (sem `fs-3`) e B com o sinal embaralhado ficam abaixo de 60%.

## 4. Fontes de dados (sonda de 2026-11-29)

Existem e foram usados: futuros USD-M klines 1m, premiumIndexKlines 1m, markPrice/indexPrice 1m (não
usados), fundingRate mensal, metrics diário (730/730 dias) e bookDepth diário (729/730; falta 2026-10-08).
Não existem no período: liquidationSnapshot e bookTicker (404). Os mensais saem ~dia 15 do mês seguinte;
os diários, no dia seguinte.

## 4b. Revisão independente (PR #22)

Nenhum problema crítico nem vazamento. Mudanças: atraso estrito de metrics (5 min + 1 s), descoberta
refeita (as taxas mudam de 1 a 4 p.p. entre rodadas, que é ruído do modelo). Diagnósticos de
transferência: o índice 1m da Binance custa 0,8–1,8 p.p. e entrar 30–120 s atrasado custa até 2,6 p.p. no
15m. Protocolo confirmatório refeito: meses 2026-12..2027-11, início de carga fixo em 2026-01, limiares
do mês-canário registrados e verificados (a rodada para se diferirem mais de 10⁻⁶), código preso à tag,
`uv.lock` congelado, BH a 0,025 (Bonferroni com a emenda A da Fase 6b) e potência simulada sob a regra
completa. As operações ficam arquivadas na release `fase-06d-dados`. Detalhes no resultado, §9.

## 5. Desvios

Ver §8 do resultado: reconsolidação do relatório (bug na contagem do recuo e pareado enviesado), R8 sem
disparos, I como diagnóstico no 30m, escolha das candidatas confirmatórias.

## 6. Próximos passos (decisão do cliente)

1. **No merge deste PR, criar a tag `fase-06d-congelada` no commit de merge** (o workflow da
   confirmatória só aceita essa tag). Rodar a confirmatória a partir de ~2027-12-16 (pré-registro v2,
   §6). Leituras intermediárias só descritivas: não mudam nada.
2. Se não confirmar: o produto fica no painel de análise, sem sinais.
3. Investigar o preço de referência da Exnova: com a faixa incerta de 5 USD, 2–7% das operações mudam de
   lado, o que vale ~1,3–1,8 p.p. de taxa — da mesma ordem da vantagem.
