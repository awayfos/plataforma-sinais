#!/usr/bin/env bash
# Atualiza a produção com o mínimo de interrupção:
#   1. backup do banco;  2. código novo (git pull, salvo --sem-git);  3. imagens novas
#   construídas com o sistema ainda no ar;  4. migrações;  5. troca serviço a serviço,
#   esperando cada um ficar saudável (a interrupção fica em poucos segundos).
#
#   sudo infra/producao/atualizar.sh            atualiza pelo Git
#   sudo infra/producao/atualizar.sh --sem-git  só reaplica (código já copiado ou .env mudou)
#   sudo infra/producao/atualizar.sh --voltar   volta às imagens anteriores (NÃO desfaz migrações)
set -euo pipefail
# shellcheck source=infra/producao/comum.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/comum.sh"
exigir_env
GIT=1 VOLTAR=0
for a in "$@"; do
  case "$a" in
    --sem-git) GIT=0 ;;
    --voltar) VOLTAR=1 ;;
    -h | --help) sed -n '2,10p' "$0"; exit 0 ;;
    *) erro "opção desconhecida: $a" ;;
  esac
done
IMAGENS=(backend frontend backup)

trocar() {
  info "Trocando serviços"
  "${COMPOSE[@]}" up -d --no-deps db redis
  esperar_saudavel db 300
  "${COMPOSE[@]}" run --rm migracoes
  "${COMPOSE[@]}" up -d --no-deps coletor ticks motor_analise motor_sinais ia_trader liquidador telegram_bot
  "${COMPOSE[@]}" up -d --no-deps api
  esperar_saudavel api 300
  "${COMPOSE[@]}" up -d --no-deps frontend
  esperar_saudavel frontend 300
  "${COMPOSE[@]}" up -d --no-deps caddy backup
  "${COMPOSE[@]}" exec -T caddy caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1 || true
  if [ -n "$("${COMPOSE[@]}" --profile pesquisa ps -q gravador_livro 2>/dev/null)" ]; then
    "${COMPOSE[@]}" --profile pesquisa up -d --no-deps gravador_livro
  fi
  ok "serviços atualizados"
}

if [ "$VOLTAR" = 1 ]; then
  for i in "${IMAGENS[@]}"; do
    docker image inspect "plataforma-sinais/$i:anterior" >/dev/null 2>&1 ||
      erro "não há imagem anterior de $i"
    docker image tag "plataforma-sinais/$i:anterior" "plataforma-sinais/$i:atual"
  done
  trocar
  echo "Voltou às imagens anteriores. As migrações do banco NÃO foram desfeitas."
  exit 0
fi

info "Backup antes de atualizar"
if [ -n "$("${COMPOSE[@]}" ps -q backup 2>/dev/null)" ]; then
  "${COMPOSE[@]}" exec -T backup /usr/local/bin/backup.sh agora
else
  echo "(serviço de backup parado: pulando)"
fi

if [ "$GIT" = 1 ]; then
  info "Código novo (git pull)"
  if git -C "$RAIZ" rev-parse --is-inside-work-tree >/dev/null 2>&1 && git -C "$RAIZ" remote get-url origin >/dev/null 2>&1; then
    sudo -u sinais git -C "$RAIZ" pull --ff-only || git -C "$RAIZ" pull --ff-only
  else
    erro "sem repositório Git com 'origin' em $RAIZ: use o deploy pelo GitHub Actions ou --sem-git"
  fi
fi

versao=$(git -C "$RAIZ" rev-parse --short HEAD 2>/dev/null || echo desconhecida)
sed -i "/^SINAIS_VERSAO=/d" "$ENV_FILE"
echo "SINAIS_VERSAO=$versao" >>"$ENV_FILE"

info "Guardando as imagens atuais como 'anterior'"
for i in "${IMAGENS[@]}"; do
  if docker image inspect "plataforma-sinais/$i:atual" >/dev/null 2>&1; then
    docker image tag "plataforma-sinais/$i:atual" "plataforma-sinais/$i:anterior"
  fi
done

info "Construindo imagens novas (o sistema continua no ar)"
"${COMPOSE[@]}" build --pull
trocar
docker image prune -f >/dev/null 2>&1 || true
ok "versão $versao no ar"
