# Plano de coleta futura — features de livro de ofertas

**Conclusão:** o livro de ofertas por nível (L2/L1: spread, profundidade do topo, desequilíbrio de
filas, ordens que somem) **não tem histórico gratuito** na Binance. Por isso não entra nos 76 testes
do pré-registro B; só pode ser estudado por **coleta própria para a frente**.

## O que existe e o que não existe nos arquivos

| Dado | Histórico em data.binance.vision | Uso |
|---|---|---|
| `bookDepth` (USD-M, diário) | sim, mas é **profundidade acumulada em faixas de ±1/2/5%** a cada ~30 s | já usado como `d_livro_*` no fs-3 (Fase 6d); **não** é topo de livro |
| `bookTicker` (melhor bid/ask) | não (404 no levantamento da Fase 6d); a sonda do workflow reconfirma | sem spread histórico |
| Snapshots/diffs de profundidade por nível | não | sem desequilíbrio de filas |
| `liquidationSnapshot` | não (404) | só proxy por preço e volume (H-FLUXO) |

## Como coletar

- `coletor_futuros` (Fase 18): `@markPrice@1s` e `@forceOrder` (liquidações reais) já gravados.
- `livro_ao_vivo`: `depth20@100ms` do spot, publicado em `livro:SIMB`; `gravador_livro` (perfil
  `pesquisa` do compose) grava `.jsonl.gz`. Plano: gravar também `depth20` de futuros e
  `bookTicker`, com tempo de **evento** (campo `E`/`T`) e de recebimento, para medir a latência.
- Meta: **≥ 90 dias contínuos** (≥ 30 dias com operação por teste e margem para falhas) de BTCUSDT e
  ETHUSDT, spot e futuros. Lacunas de reconexão são registradas e os dias com lacuna > 1% saem.

## Features candidatas (a pré-registrar antes de olhar o primeiro dia)

1. Desequilíbrio do topo: (bid₁₀ − ask₁₀)/(bid₁₀ + ask₁₀) sobre os 10 níveis.
2. Spread relativo e sua variação em 1–5 s.
3. Variação do desequilíbrio em 5/15/30 s (pressão).
4. Micro-preço (média ponderada pelo tamanho do topo) menos o meio do spread.
5. Liquidações reais (`@forceOrder`) em vez do proxy.

## Protocolo do estudo para a frente

- **Pré-registro próprio** (versão do código com SHA-256 e commit) antes de abrir qualquer dia
  coletado; mesmos critérios do pré-registro B (n ≥ 300, ≥ 30 dias, IC por dia > 53,76%, BH, regra
  pessimista de quase-empate, walk-forward com purga e embargo).
- Dados coletados são divididos por data: primeiros 45 dias = exploratória; os 45+ seguintes =
  confirmatória, que só abre depois de a exploratória estar escrita.
- Causalidade: o estado do livro em D é o último evento com tempo de evento ≤ D − latência medida.
- Honestidade: o livro do Exnova e o da Binance diferem; qualquer vantagem aqui só vale para o preço
  da Binance e passa pela regra pessimista.
