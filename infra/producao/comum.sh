#!/usr/bin/env bash
# Funções comuns dos scripts de produção (carregado com "source").
# shellcheck disable=SC2034  # variáveis usadas por quem carrega este arquivo

RAIZ=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
ENV_FILE=${ENV_FILE:-$RAIZ/.env.producao}
ARQ_COMPOSE="$RAIZ/infra/producao/docker-compose.prod.yml"
COMPOSE=(docker compose -f "$ARQ_COMPOSE" --env-file "$ENV_FILE")

info() { printf '\033[1;33m==>\033[0m %s\n' "$*"; }
ok() { printf '\033[1;32m ok\033[0m %s\n' "$*"; }
erro() { printf '\033[1;31mERRO:\033[0m %s\n' "$*" >&2; exit 1; }

exigir_root() { [ "$(id -u)" -eq 0 ] || erro "rode com sudo (ex.: sudo $0 $*)"; }

exigir_env() { [ -f "$ENV_FILE" ] || erro "não achei $ENV_FILE. Rode antes o infra/producao/instalar.sh."; }

# Lê uma variável do .env.producao (sem executar o arquivo).
valor_env() { grep -E "^$1=" "$ENV_FILE" 2>/dev/null | tail -n1 | cut -d= -f2-; }

# Espera o contêiner do serviço ficar "healthy" (até $2 segundos, padrão 300).
esperar_saudavel() {
  local servico=$1 limite=${2:-300} id estado
  for _ in $(seq 1 "$limite"); do
    id=$("${COMPOSE[@]}" ps -q "$servico" 2>/dev/null || true)
    if [ -n "$id" ]; then
      estado=$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$id" 2>/dev/null || echo "?")
      if [ "$estado" = healthy ]; then return 0; fi
    fi
    sleep 1
  done
  "${COMPOSE[@]}" logs --tail=60 "$servico" || true
  erro "o serviço $servico não ficou saudável em ${limite}s (logs acima)"
}
