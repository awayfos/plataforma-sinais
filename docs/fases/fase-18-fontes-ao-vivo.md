# Fase 18 — Fontes ao vivo (1 s, futuros USD-M, livro e negócios)

Branch `fontes-ao-vivo`. Só dados públicos da Binance; nenhuma chave.

## 1 s ao vivo
O `coletor_binance` já consome `@kline_1s` (spot BTCUSDT/ETHUSDT), grava em `candles_1s` e preenche
lacunas por REST a cada reconexão (mesmo `ConsumidorStreams`/backoff). Novo: a migração **0011**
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
da do spot: o provedor espera até 5 s). Sem `bookDepth` ao vivo, as `d_livro_*` não existem: um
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

## Revisão do PR #34 (correções)
- **Aquecimento do fs-1 (skew treino/ao vivo)**: o motor passa só 1440 velas (`JANELA_MIN`), mas as
  features H1 pedem `JANELA_AO_VIVO_1M` = 18 000 min (a pesquisa usa `montar_snapshot_em_blocos`).
  `ProvedorFontesBanco` mantém um cache rolante de 18 000 velas de 1m (lê do banco na 1ª vez e depois
  só as novas) e entrega a janela completa a `vetor_vivo`; incompleta (< 18 000 ou sem a vela da
  decisão) = não emite. Teste: `test_vetor_com_a_janela_do_motor_igual_ao_da_pesquisa` alimenta só
  as 1440 velas do motor, em série de 19 000 min, e exige vetor igual ao da pesquisa (e mostra que
  só com as 1440 o vetor diferia).
- **Portão de completude**: por estratégia, toda feature de fonte ao vivo (todo o `fs-3`, `mic_*` e as
  duas da janela) tem de ser finita e a linha exata de métricas (`gu`, `fs3.tem_linha_metrics`) tem de
  existir; senão não emite e registra `vantagem.dados_incompletos` (motivo "dados incompletos"). As
  do `fs-1` (só velas de 1m) podem ser NaN por definição (ex.: `pa_correcao`), como no treino.
- **Público nunca espera**: o motor público roda sem T1–T3; a sombra roda numa tarefa à parte
  (`ConsumidorSinais._lancar_sombra`) DEPOIS do público, com espera de fontes de poucos segundos.
- **1 s**: o último 1 s lido tem de ser o do fim do minuto (abertura = D − 1 s); senão a fonte é
  incompleta (as `*_ult10` seriam de outro trecho). Um segundo final sem negócios também faz pular.
- **Métricas**: `sincronizar_metricas` recomeça do último carimbo gravado, em páginas de ≤ 500
  janelas, limitado aos 29 dias que a API guarda (sem buraco depois de uma parada).
- **Resiliência**: falha de banco em `ao_mensagem` é registrada e o lote fica em buffer com teto
  (o stream não cai); falha do REST (ex.: 451) em `ao_reconectar` não impede o stream.
- **Liquidações**: o evento não traz id; a tabela ganhou `id` (identidade) na chave, então duas
  liquidações iguais no mesmo ms não se fundem.

## Verificar o carimbo das métricas no servidor
O workflow `fontes-vivas.yml` roda por `workflow_dispatch` (depois que estiver na `main`), semanal e em
PRs que mexam nele; em runners dos EUA (HTTP 451) o passo é pulado com aviso e **nada** é verificado.
A verificação que vale é no servidor de produção (BR ou UE), em um comando:

    sudo infra/producao/verificar-fontes-vivas.sh [AAAA-MM-DD]

Ele grava a janela de ontem, compara velas/prêmio com o arquivo e mede o deslocamento do carimbo das
métricas. Se `metricas_deslocamento_ms` ≠ `DESLOCAMENTO_CARIMBO_MS`, corrija a constante em
`dados/futuros.py`. Até passar, T1–T3 ficam `paridade-nao-verificada`.

## Abas de derivativos no dock (BTC/ETH)
- API: `GET /api/derivativos?simbolo=` (REST, só leitura; modo avançado; contrato em `docs/api/contrato-v1.md`). Lê `futuros_mark` (funding e próximo funding), `futuros_liquidacoes`, `futuros_oi` e `futuros_metricas` (long/short e taker). Sem WebSocket novo: não entra nos 20 canais.
- Frescor: cada bloco vem `null` se o dado for mais velho que o limite (mark/liquidações 60 s, OI 3 min, métricas 15 min). O cliente mostra "atualizado há X s" (idade do servidor + tempo local desde o recebimento) e, sem dado ou defasado, "Sem dados da Binance Futures no momento" (por exemplo com a Binance bloqueada por região). Nenhum número é estimado ou preenchido.
- Abas: **Funding** (taxa estimada e contagem até o próximo), **Liquidações** (totais long × short em 1 h e 24 h e lista ao vivo), **Open interest** (valor e variação em 1 h/24 h), **Long/Short** (maiores traders, contas e compra ÷ venda taker). Textos descritivos, sem promessa de resultado.
- Testes: `backend/tests/unit/api/test_derivativos.py` (autenticação, plano, ativo, isolamento por ativo, dado defasado), `tests/integracao/test_derivativos_pg.py`, `frontend/tests/derivativos/`.
