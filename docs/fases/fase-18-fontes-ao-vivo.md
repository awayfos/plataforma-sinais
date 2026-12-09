# Fase 18 — Fontes ao vivo (1 s, futuros USD-M, livro e negócios)

Branch `fontes-ao-vivo`. Só dados públicos da Binance; nenhuma chave.

## 1 s ao vivo
O `coletor_binance` já consome `@kline_1s` (spot BTCUSDT/ETHUSDT), grava em `candles_1s` e preenche
lacunas por REST a cada reconexão (mesmo `ConsumidorStreams`/backoff). Novo: a migração **0010**
põe **retenção de 30 dias** em `candles_1s` (`add_retention_policy`). `SINAIS_HISTORICO_DIAS_1S`
(padrão 2) continua sendo só o quanto se baixa na partida; as estratégias precisam de 120 min.

## Futuros USD-M (`coletor_futuros`)
| Fonte | Tabela | Frequência | Observação |
|---|---|---|---|
| `@markPrice@1s` (WS) | `futuros_mark` | 1 s, gravado em lote de 2 s | só ao vivo; retenção 7 d |
| `@forceOrder` (WS) | `futuros_liquidacoes` | evento | só ao vivo (sem backfill); retenção 365 d |
| `/fapi/v1/klines` 1m | `futuros_klines_1m` | 1 min (+3 s) | só velas **fechadas**; preenche lacuna do último gravado |
| `/fapi/v1/premiumIndexKlines` 1m | `futuros_premio_1m` | 1 min | idem |
| `/fapi/v1/fundingRate` | `futuros_funding` | 5 min | só `calc_time` ≤ agora; intervalo 8 h (BTC/ETH) |
| `/fapi/v1/openInterest` | `futuros_oi` | 1 min | instantâneo, não entra no fs-3; retenção 90 d |
| `futures/data/{openInterestHist,topLongShortPositionRatio,globalLongShortAccountRatio,takerlongshortRatio}` 5m | `futuros_metricas` | 5 min | só carimbos presentes nas 4 séries (como o arquivo) |

Limites: ~15 chamadas REST/min para 2 símbolos (pesos 1); bloqueio 418 espera o `Retry-After`;
429/5xx usam o backoff do cliente spot. Inserções idempotentes (`ON CONFLICT DO NOTHING`).

## Causalidade do fs-3 ao vivo
`vantagem/fontes_vivas.py` lê do banco **só tempo < decisão** (`D = última vela + 60 s`) e entrega
a `vetor_vivo`, que passa tudo por `fs3.disponibilidade`: os MESMOS lags da pesquisa (velas ≤ D−60 s,
funding ≤ D, métricas ≤ D − 5 min − 1 s). Se faltar 1 s recente, a vela de futuros/prêmio do minuto,
funding ou métricas, `obter` devolve `None` e **nada é emitido** (a vela de futuros chega ~3 s depois
da do spot: o provedor espera até 20 s). Sem `bookDepth` ao vivo, as `d_livro_*` não existem: um
artefato que as exija não emite (limitação conhecida).

**Carimbo das métricas**: o REST não diz se o carimbo é início ou fim da janela. O job `fontes-vivas`
compara o REST de ontem com o arquivo diário e mede o deslocamento; `DESLOCAMENTO_CARIMBO_MS`
(`dados/futuros.py`, hoje 0) deve ser igual a ele — o job falha se divergir. Enquanto o job não rodar
em verde, a paridade das métricas é **não verificada** e T1–T3 seguem com
`paridade-nao-verificada`.

## Paridade e fixtures
- `test_fontes_vivas.py`: dados gravados no formato do REST → banco → provedor → vetor == vetor da
  pesquisa; nada depois da decisão; espera e desistência quando falta fonte.
- `.github/workflows/fontes-vivas.yml` (manual e semanal): grava uma janela REAL (ontem, UTC), confere
  velas/prêmio com data.binance.vision e roda `test_janela_gravada.py` (artefato `janela-gravada`;
  copie para `backend/tests/fixtures/vivo/janela.json` para o teste rodar também no CI normal).
- Estratégias seguem **só sombra e só admin** (`so_sombra`, visibilidade do motor inalterada).

## Livro e negócios
- `livro_ao_vivo`: `depth20@100ms` spot → Pub/Sub `livro:SIMB`, 20 níveis, ≤ 1 msg/250 ms/ativo.
- `negocios:SIMB`: a API já ouve `ticks:*`; guarda os últimos 50 e envia lotes a cada 250 ms.
- `gravador_livro` (kit de produção, arquivos `.jsonl.gz`) entrou também no compose de dev, perfil `pesquisa`.
- Plano: ambos exigem **modo avançado**; contam nos 20 canais. Contrato em `docs/api/contrato-v1.md`.
- Frontend: abas "Livro de ofertas" (barras de profundidade acumulada, spread) e "Negócios" (hora,
  preço, qtd; verde = agressor comprou).

## Compose e fumaça
Serviços `coletor_futuros` e `livro_ao_vivo` no dev e na produção; variáveis
`SINAIS_BINANCE_FUTUROS_REST_URL/WS_URL`. `infra/fumaca.sh` confere as tabelas `futuros_*`, a
retenção de `candles_1s` e mensagens em `livro:*`.

## Limitação dos runners
Os runners do GitHub (EUA) recebem **HTTP 451** de `fapi.binance.com`/`fstream.binance.com`. A fumaça
detecta isso no log do `coletor_futuros` e pula só a conferência das tabelas `futuros_*` (com aviso);
o job `fontes-vivas` precisa de um runner fora dos EUA (ou rodar na máquina do servidor) para medir o
carimbo das métricas. Em produção (servidor fora dos EUA) o coletor roda normalmente.

## URL do WebSocket de futuros
Os URLs legados (`/ws`, `/stream`) de `fstream.binance.com` foram aposentados em 2026-04-23 para
`markPrice`, `forceOrder` e `kline`: o coletor usa `wss://fstream.binance.com/market` (combinado em
`/market/stream?streams=...`). Descoberto na fumaça: a conexão no URL legado abre mas não entrega
mark price.
