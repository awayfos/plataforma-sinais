#!/usr/bin/env bash
# Restaura um backup do banco. APAGA o banco atual e coloca o do arquivo no lugar.
#
#   sudo infra/producao/restaurar.sh                      lista os backups disponíveis
#   sudo infra/producao/restaurar.sh sinais-AAAAMMDD-HHMMSS.dump.enc [--sim]   (decifra com SINAIS_BACKUP_SENHA)
#
# Um arquivo de fora (ex.: baixado da cópia externa) entra com:
#   docker compose -f infra/producao/docker-compose.prod.yml --env-file .env.producao \
#     cp ./sinais-X.dump.enc backup:/backups/
# --sim pula a confirmação (automação). Procedimento do TimescaleDB: pre_restore → pg_restore →
# post_restore, com os serviços que escrevem no banco parados.
set -euo pipefail
# shellcheck source=infra/producao/comum.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/comum.sh"
exigir_env
arquivo=${1:-}
if [ -z "$arquivo" ]; then
  "${COMPOSE[@]}" exec -T backup /usr/local/bin/backup.sh listar
  exit 0
fi
arquivo=$(basename "$arquivo")
"${COMPOSE[@]}" exec -T backup test -f "/backups/$arquivo" || erro "não achei /backups/$arquivo"
if [ "${2:-}" != "--sim" ]; then
  read -r -p "Isto APAGA o banco atual e restaura $arquivo. Digite RESTAURAR para continuar: " resp
  [ "$resp" = RESTAURAR ] || erro "cancelado"
fi
db=$(valor_env POSTGRES_DB); db=${db:-sinais}
usuario=$(valor_env POSTGRES_USER); usuario=${usuario:-sinais}
APP=(api coletor ticks motor_analise motor_sinais ia_trader liquidador telegram_bot frontend)

info "Parando os serviços que usam o banco"
"${COMPOSE[@]}" stop "${APP[@]}"
"${COMPOSE[@]}" --profile pesquisa stop gravador_livro >/dev/null 2>&1 || true

info "Recriando o banco $db"
"${COMPOSE[@]}" exec -T db psql -v ON_ERROR_STOP=1 -U "$usuario" -d postgres \
  -c "DROP DATABASE IF EXISTS \"$db\" WITH (FORCE)" -c "CREATE DATABASE \"$db\" OWNER \"$usuario\""
"${COMPOSE[@]}" exec -T db psql -v ON_ERROR_STOP=1 -U "$usuario" -d "$db" \
  -c "CREATE EXTENSION IF NOT EXISTS timescaledb" -c "SELECT timescaledb_pre_restore()" >/dev/null

info "Restaurando $arquivo"
# Erros sobre a extensão já existente são esperados; o resultado é conferido no fim.
# Arquivos .enc são decifrados na hora (SINAIS_BACKUP_SENHA do contêiner); nada em claro vai ao disco.
case "$arquivo" in
  *.enc)
    # shellcheck disable=SC2016  # $1 e $2 expandem dentro do contêiner
    "${COMPOSE[@]}" exec -T backup sh -c \
      'openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -pass env:SINAIS_BACKUP_SENHA -in "/backups/$1" | pg_restore --no-owner -d "$2"' \
      _ "$arquivo" "$db" || true ;;
  *) "${COMPOSE[@]}" exec -T backup pg_restore --no-owner -d "$db" "/backups/$arquivo" || true ;;
esac
"${COMPOSE[@]}" exec -T db psql -v ON_ERROR_STOP=1 -U "$usuario" -d "$db" \
  -c "SELECT timescaledb_post_restore()" -c "ANALYZE" >/dev/null
n=$("${COMPOSE[@]}" exec -T db psql -U "$usuario" -d "$db" -tAc "SELECT count(*) FROM usuarios" | tr -d '[:space:]')
[ -n "$n" ] || erro "a restauração não trouxe a tabela de usuários"
ok "banco restaurado ($n usuários)"

info "Subindo os serviços"
"${COMPOSE[@]}" up -d "${APP[@]}"
esperar_saudavel api 300
ok "restauração concluída"
