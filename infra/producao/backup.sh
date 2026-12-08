#!/usr/bin/env bash
# Backup do PostgreSQL (roda dentro do contêiner "backup").
#
#   backup.sh laco     espera a hora (SINAIS_BACKUP_HORA_UTC) e faz um backup por dia (padrão)
#   backup.sh agora    faz um backup já (o atualizar.sh chama antes de atualizar)
#   backup.sh listar   lista os backups locais
#
# Arquivos: /backups/sinais-AAAAMMDD-HHMMSS.dump.enc (pg_dump formato custom, comprimido e CIFRADO com
# AES-256 + PBKDF2; senha em SINAIS_BACKUP_SENHA, gerada pelo instalar.sh). O dump nunca é gravado em claro.
# Decifrar: openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -pass env:SINAIS_BACKUP_SENHA -in X.dump.enc
# Retenção local: SINAIS_BACKUP_DIAS dias. Cópia externa opcional: SINAIS_BACKUP_RCLONE_DESTINO
# (ex.: "oci:sinais-backups") com /config/rclone/rclone.conf montado (ver docs/PRODUCAO.md).
# SINAIS_BACKUP_SEM_MERCADO=1 deixa de fora os dados dos candles (rebaixáveis da Binance).
# Status do último backup: /backups/ultimo.json (lido pela página de saúde do admin).
set -euo pipefail
umask 077

DIR=/backups
DIAS=${SINAIS_BACKUP_DIAS:-14}
HORA=${SINAIS_BACKUP_HORA_UTC:-6}
DESTINO=${SINAIS_BACKUP_RCLONE_DESTINO:-}
[ -n "${SINAIS_BACKUP_SENHA:-}" ] || { echo "SINAIS_BACKUP_SENHA vazia: backups sem cifra são recusados" >&2; exit 1; }
export RCLONE_CONFIG=/config/rclone/rclone.conf

log() { printf '{"ts":"%s","evento":"%s"}\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }

fazer_backup() {
  mkdir -p "$DIR"
  local nome
  nome="sinais-$(date -u +%Y%m%d-%H%M%S).dump.enc"
  local tmp="$DIR/.$nome.tmp"
  local extra=()
  if [ "${SINAIS_BACKUP_SEM_MERCADO:-0}" = "1" ]; then
    extra=(--exclude-table-data='_timescaledb_internal.*')
  fi
  log "backup.inicio $nome"
  pg_dump --format=custom --compress=6 --no-owner "${extra[@]}" |
    openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -salt -pass env:SINAIS_BACKUP_SENHA -out "$tmp"
  mv "$tmp" "$DIR/$nome"
  local bytes
  bytes=$(stat -c %s "$DIR/$nome")
  local externo=null
  if [ -n "$DESTINO" ]; then
    if [ -f "$RCLONE_CONFIG" ] && rclone copy "$DIR/$nome" "$DESTINO" --quiet; then
      rclone delete "$DESTINO" --min-age "${DIAS}d" --include 'sinais-*.dump.enc' --quiet || true
      externo=true
      log "backup.copia_externa_ok $DESTINO"
    else
      externo=false
      log "backup.copia_externa_falhou $DESTINO"
    fi
  fi
  find "$DIR" -maxdepth 1 -name 'sinais-*.dump*' -mtime "+$DIAS" -delete
  printf '{"t": %s, "arquivo": "%s", "bytes": %s, "offsite": %s}\n' \
    "$(($(date +%s) * 1000))" "$nome" "$bytes" "$externo" >"$DIR/.ultimo.json.tmp"
  mv "$DIR/.ultimo.json.tmp" "$DIR/ultimo.json"
  log "backup.fim $nome $bytes"
  echo "$DIR/$nome"
}

segundos_ate_a_hora() {
  local agora alvo
  agora=$(date -u +%s)
  alvo=$(date -u -d "$(date -u +%Y-%m-%d) ${HORA}:00:00" +%s 2>/dev/null ||
    date -u -D '%Y-%m-%d %H:%M:%S' -d "$(date -u +%Y-%m-%d) ${HORA}:00:00" +%s)
  if [ "$alvo" -le "$agora" ]; then alvo=$((alvo + 86400)); fi
  echo $((alvo - agora))
}

case "${1:-laco}" in
  agora) fazer_backup ;;
  listar) ls -lh "$DIR"/sinais-*.dump* 2>/dev/null || echo "nenhum backup ainda" ;;
  laco)
    log "backup.agendado hora_utc=$HORA retencao_dias=$DIAS"
    # Primeiro backup logo na subida se ainda não houver nenhum.
    if ! ls "$DIR"/sinais-*.dump* >/dev/null 2>&1; then
      until pg_isready -q; do sleep 5; done
      fazer_backup || log "backup.falhou"
    fi
    while true; do
      sleep "$(segundos_ate_a_hora)"
      fazer_backup || log "backup.falhou"
      sleep 60
    done
    ;;
  *) sed -n '2,12p' "$0"; exit 1 ;;
esac
