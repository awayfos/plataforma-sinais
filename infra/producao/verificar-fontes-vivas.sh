#!/usr/bin/env bash
# Verifica, no servidor (fora dos EUA: BR ou UE), o carimbo das métricas de 5 min dos futuros e a
# igualdade das velas com o arquivo da pesquisa (data.binance.vision), do dia anterior (UTC).
#
#   sudo infra/producao/verificar-fontes-vivas.sh [AAAA-MM-DD]
#
# Sai com 0 se tudo confere. Se `metricas_deslocamento_ms` do relatório for diferente de
# DESLOCAMENTO_CARIMBO_MS (backend/src/sinais/dados/futuros.py), ajuste a constante, abra PR e
# mantenha T1–T3 como "paridade-nao-verificada" até este script passar. Código 3 = a Binance
# respondeu 451 (região bloqueada): rode de outro servidor.
set -euo pipefail
# shellcheck source=infra/producao/comum.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/comum.sh"
exigir_env
dia=${1:-}
"${COMPOSE[@]}" exec -T coletor_futuros python -m sinais.vantagem.gravar_janela /tmp/janela.json ${dia:+"$dia"}
