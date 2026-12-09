#!/usr/bin/env bash
# Instala (ou reinstala, sem perder dados) a RAVORA numa VM Ubuntu/Debian.
# Funciona em ARM64 (Oracle Cloud Always Free, Ampere A1) e x86-64. Pode rodar quantas vezes
# quiser: cada passo confere o que já foi feito.
#
#   sudo infra/producao/instalar.sh [opções]
#
# Opções:
#   --dominio exemplo.com.br   domínio já apontado para o IP da VM (sem ele: <ip>.sslip.io)
#   --email voce@exemplo.com   e-mail para o certificado HTTPS (avisos do Let's Encrypt)
#   --perfil auto|pequeno|medio|grande   memória dos serviços (auto: pela RAM da máquina)
#   --admin voce@exemplo.com   cria o administrador no final (pede a senha e mostra o QR do 2FA)
#   --repo URL                 clona deste endereço se o script não estiver dentro do repositório
#   --dir /opt/plataforma-sinais   pasta da instalação quando precisar clonar
#   --somente-env              só gera/completa o .env.producao (testes e CI)
#   --sem-subir                prepara tudo, mas não sobe os contêineres
#
# Passo a passo para quem não é técnico: docs/PRODUCAO.md.
set -euo pipefail

ARGS=("$@")
DOMINIO="" EMAIL="" PERFIL=auto ADMIN="" REPO="git@github.com:awayfos/plataforma-sinais.git"
DIR=/opt/plataforma-sinais SOMENTE_ENV=0 SUBIR=1 TLS_MODO=${SINAIS_TLS_MODO:-auto}
while [ $# -gt 0 ]; do
  case "$1" in
    --dominio) DOMINIO=$2; shift 2 ;;
    --email) EMAIL=$2; shift 2 ;;
    --perfil) PERFIL=$2; shift 2 ;;
    --admin) ADMIN=$2; shift 2 ;;
    --repo) REPO=$2; shift 2 ;;
    --dir) DIR=$2; shift 2 ;;
    --somente-env) SOMENTE_ENV=1; shift ;;
    --sem-subir) SUBIR=0; shift ;;
    -h | --help) sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "opção desconhecida: $1" >&2; exit 1 ;;
  esac
done

AQUI=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=infra/producao/comum.sh
source "$AQUI/comum.sh"

# ------------------------------------------------------------------ pacotes
passo_pacotes() {
  info "Pacotes do sistema"
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y -qq ca-certificates curl git jq openssl qrencode rsync >/dev/null
  ok "pacotes"
}

passo_docker() {
  info "Docker"
  if ! command -v docker >/dev/null 2>&1; then
    curl -fsSL https://get.docker.com | sh
  fi
  systemctl enable --now docker >/dev/null 2>&1 || true
  docker compose version >/dev/null || erro "Docker Compose v2 não encontrado"
  # Rotação dos logs de todos os contêineres (10 MB × 5 por contêiner).
  if [ ! -f /etc/docker/daemon.json ]; then
    printf '{\n  "log-driver": "json-file",\n  "log-opts": {"max-size": "10m", "max-file": "5"}\n}\n' \
      >/etc/docker/daemon.json
    systemctl restart docker
  fi
  ok "docker $(docker --version | awk '{print $3}' | tr -d ,)"
}

# ----------------------------------------------------------------- firewall
passo_firewall() {
  info "Firewall (portas 80 e 443)"
  # Oracle Cloud: a imagem Ubuntu vem com regras iptables que REJEITAM tudo que não for SSH
  # (/etc/iptables/rules.v4). Abrir a "Security List" no painel não basta: as regras abaixo
  # entram antes do REJECT e são salvas para sobreviver ao reinício.
  if [ -f /etc/iptables/rules.v4 ] && grep -q -- "-j REJECT" /etc/iptables/rules.v4; then
    local regra proto porta
    for regra in "tcp 80" "tcp 443" "udp 443"; do
      read -r proto porta <<<"$regra"
      if ! iptables -C INPUT -p "$proto" -m state --state NEW --dport "$porta" -j ACCEPT 2>/dev/null; then
        iptables -I INPUT 5 -p "$proto" -m state --state NEW --dport "$porta" -j ACCEPT
      fi
    done
    if command -v netfilter-persistent >/dev/null 2>&1; then
      netfilter-persistent save >/dev/null 2>&1 || true
    else
      iptables-save >/etc/iptables/rules.v4
    fi
    ok "iptables (estilo Oracle) liberado para 80/443"
  elif command -v ufw >/dev/null 2>&1 && ufw status | grep -q "Status: active"; then
    ufw allow OpenSSH >/dev/null
    ufw allow 80/tcp >/dev/null
    ufw allow 443/tcp >/dev/null
    ufw allow 443/udp >/dev/null
    ok "ufw liberado para 80/443"
  else
    ok "sem firewall local ativo (confira o firewall do provedor)"
  fi
}

# --------------------------------------------------------------------- swap
passo_swap() {
  info "Memória de troca (swap)"
  if [ -n "$(swapon --show --noheadings)" ]; then
    ok "swap já existe"
    return
  fi
  local ram_mb tamanho
  ram_mb=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
  if [ "$ram_mb" -le 2048 ]; then tamanho=2G; else tamanho=4G; fi
  fallocate -l "$tamanho" /swapfile || dd if=/dev/zero of=/swapfile bs=1M count=$((${tamanho%G} * 1024))
  chmod 600 /swapfile
  mkswap /swapfile >/dev/null
  swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >>/etc/fstab
  echo 'vm.swappiness=10' >/etc/sysctl.d/99-plataforma-sinais.conf
  sysctl -q -p /etc/sysctl.d/99-plataforma-sinais.conf || true
  ok "swap de $tamanho"
}

# ------------------------------------------------------------ usuário/código
passo_usuario() {
  info "Usuário de serviço 'sinais'"
  id sinais >/dev/null 2>&1 || useradd --system --create-home --shell /bin/bash sinais
  usermod -aG docker sinais
  if [ -n "${SUDO_USER:-}" ] && [ "$SUDO_USER" != root ]; then usermod -aG docker "$SUDO_USER"; fi
  ok "usuário sinais (grupo docker)"
}

passo_codigo() {
  info "Código"
  if git -C "$RAIZ" rev-parse --is-inside-work-tree >/dev/null 2>&1 || [ -f "$RAIZ/backend/pyproject.toml" ]; then
    ok "usando $RAIZ"
  else
    if [ ! -d "$DIR/.git" ]; then
      git clone "$REPO" "$DIR" || erro "não consegui clonar $REPO (repositório privado: veja docs/PRODUCAO.md, 'acesso ao código')"
    fi
    exec "$DIR/infra/producao/instalar.sh" "${ARGS[@]}"
  fi
  chown -R sinais:sinais "$RAIZ"
  git config --system --add safe.directory "$RAIZ" 2>/dev/null || true
}

# -------------------------------------------------------------------- .env
ip_publico() {
  curl -fsS --max-time 5 https://api.ipify.org 2>/dev/null ||
    curl -fsS --max-time 5 https://ifconfig.me 2>/dev/null ||
    hostname -I | awk '{print $1}'
}

perfil_memoria() {
  local ram_mb=$1
  case "$PERFIL" in
    auto)
      if [ "$ram_mb" -lt 3000 ]; then echo pequeno
      elif [ "$ram_mb" -lt 16000 ]; then echo medio
      else echo grande; fi ;;
    pequeno | medio | grande) echo "$PERFIL" ;;
    *) erro "perfil inválido: $PERFIL" ;;
  esac
}

# Acrescenta CHAVE=valor só se a chave ainda não existir (nunca troca segredo já gerado).
definir() {
  grep -qE "^$1=" "$ENV_FILE" 2>/dev/null || printf '%s=%s\n' "$1" "$2" >>"$ENV_FILE"
}

passo_env() {
  info "Configuração ($ENV_FILE)"
  local novo=0
  [ -f "$ENV_FILE" ] || { novo=1; (umask 077; : >"$ENV_FILE"); }
  chmod 600 "$ENV_FILE"
  if [ -z "$DOMINIO" ]; then
    DOMINIO=$(valor_env SINAIS_DOMINIO)
  fi
  if [ -z "$DOMINIO" ]; then
    local ip
    ip=$(ip_publico)
    [ -n "$ip" ] || erro "não descobri o IP público; use --dominio"
    DOMINIO="${ip//./-}.sslip.io"
    info "Sem domínio: usando o endereço grátis https://$DOMINIO"
  fi
  [ -n "$EMAIL" ] || EMAIL=$(valor_env SINAIS_ACME_EMAIL)
  [ -n "$EMAIL" ] || EMAIL=${ADMIN:-}
  [ -n "$EMAIL" ] || erro "informe --email (para os avisos do certificado HTTPS)"

  local ram_mb perfil
  ram_mb=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
  perfil=$(perfil_memoria "$ram_mb")
  local cpus
  cpus=$(nproc)

  {
    if [ "$novo" = 1 ]; then
      echo "# Produção da RAVORA. Gerado por infra/producao/instalar.sh em $(date -u +%F)."
      echo "# NUNCA envie este arquivo para o Git nem por mensagem: ele tem as senhas do banco e a chave de cifra."
    fi
  } >>"$ENV_FILE"
  definir SINAIS_AMBIENTE prod
  definir SINAIS_DOMINIO "$DOMINIO"
  definir SINAIS_URL_PUBLICA "https://$DOMINIO"
  definir SINAIS_ORIGENS_PERMITIDAS "https://$DOMINIO"
  definir SINAIS_ACME_EMAIL "$EMAIL"
  definir SINAIS_TLS_MODO "$TLS_MODO"
  definir SINAIS_IP_CADDY 10.213.77.10
  definir SINAIS_SUBREDE 10.213.77.0/24
  definir SINAIS_FAIXA_DINAMICA 10.213.77.128/25
  definir POSTGRES_DB sinais
  definir POSTGRES_USER sinais
  definir POSTGRES_PASSWORD "$(openssl rand -hex 24)"
  definir SINAIS_CHAVE_CIFRA "$(openssl rand -base64 32 | tr '+/' '-_')"
  definir SINAIS_BACKUP_SENHA "$(openssl rand -hex 32)"
  definir SINAIS_BINANCE_REST_URL https://data-api.binance.vision
  definir SINAIS_BINANCE_WS_URL wss://data-stream.binance.vision
  definir SINAIS_SESSOES_SIMULTANEAS 1
  definir SINAIS_PERFIL "$perfil"
  case "$perfil" in
    pequeno)
      definir SINAIS_HISTORICO_DIAS 180
      definir SINAIS_DB_TUNE_MEMORIA 256MB
      definir SINAIS_DB_SHM 128m
      definir SINAIS_MEM_DB 448m
      definir SINAIS_REDIS_MAXMEMORY 64mb
      definir SINAIS_MEM_REDIS 96m
      definir SINAIS_MEM_API 320m
      definir SINAIS_MEM_COLETOR 320m
      definir SINAIS_MEM_MOTOR 320m
      definir SINAIS_MEM_TICKS 160m
      definir SINAIS_MEM_FRONTEND 192m
      definir SINAIS_MEM_CADDY 64m
      definir SINAIS_MEM_BACKUP 128m
      definir SINAIS_MEM_LIVRO 160m
      definir SINAIS_MEM_LIQUIDADOR 192m
      definir SINAIS_LIVRO_LIMITE_GB 2
      ;;
    medio)
      # Oracle Always Free atual (desde 06/2026): 2 OCPU e 12 GB; também VPS de 3 a 16 GB.
      # O banco recebe 1/4 da RAM (o resto dos limites é teto, não reserva).
      definir SINAIS_HISTORICO_DIAS 730
      definir SINAIS_DB_TUNE_MEMORIA "$((ram_mb / 4))MB"
      definir SINAIS_DB_SHM 512m
      definir SINAIS_MEM_DB "$((ram_mb / 4 + 768))m"
      definir SINAIS_REDIS_MAXMEMORY 256mb
      definir SINAIS_MEM_REDIS 384m
      definir SINAIS_MEM_API 768m
      definir SINAIS_MEM_COLETOR 768m
      definir SINAIS_MEM_MOTOR 1g
      definir SINAIS_MEM_TICKS 256m
      definir SINAIS_MEM_FRONTEND 512m
      definir SINAIS_MEM_CADDY 128m
      definir SINAIS_MEM_BACKUP 384m
      definir SINAIS_MEM_LIVRO 384m
      definir SINAIS_MEM_LIQUIDADOR 384m
      definir SINAIS_LIVRO_LIMITE_GB 20
      ;;
    grande)
      # 4 OCPU e 24 GB (Oracle Ampere A1 em conta Pay-As-You-Go, ou VPS grande).
      definir SINAIS_HISTORICO_DIAS 730
      definir SINAIS_DB_TUNE_MEMORIA 6GB
      definir SINAIS_DB_SHM 1g
      definir SINAIS_MEM_DB 8g
      definir SINAIS_REDIS_MAXMEMORY 512mb
      definir SINAIS_MEM_REDIS 768m
      definir SINAIS_MEM_API 2g
      definir SINAIS_MEM_COLETOR 1g
      definir SINAIS_MEM_MOTOR 2g
      definir SINAIS_MEM_TICKS 512m
      definir SINAIS_MEM_FRONTEND 1g
      definir SINAIS_MEM_CADDY 256m
      definir SINAIS_MEM_BACKUP 512m
      definir SINAIS_MEM_LIVRO 512m
      definir SINAIS_MEM_LIQUIDADOR 512m
      definir SINAIS_LIVRO_LIMITE_GB 50
      ;;
  esac
  definir SINAIS_DB_CPUS "$cpus"
  definir SINAIS_BACKUP_HORA_UTC 6
  definir SINAIS_BACKUP_DIAS 14
  definir SINAIS_BACKUP_SEM_MERCADO 0
  definir SINAIS_BACKUP_RCLONE_DESTINO ""
  # E-mail (autocadastro): smtp para ligar. Sem ele, só o admin cria contas.
  definir SINAIS_EMAIL_BACKEND desligado
  definir SINAIS_SMTP_HOST ""
  definir SINAIS_SMTP_PORTA 587
  definir SINAIS_SMTP_USUARIO ""
  definir SINAIS_SMTP_SENHA ""
  definir SINAIS_SMTP_REMETENTE ""
  definir SINAIS_SMTP_SEGURANCA starttls
  # Mercado Pago (Pix). Vazio = pagamentos desligados (aviso no painel do admin).
  definir SINAIS_MP_ACCESS_TOKEN ""
  definir SINAIS_MP_WEBHOOK_SEGREDO ""
  # Telegram (Fase 19). Vazio = desligado (aviso na página Telegram do admin). Veja docs/TELEGRAM.md.
  definir SINAIS_TELEGRAM_TOKEN ""
  definir SINAIS_TELEGRAM_CANAL_ID ""
  definir SINAIS_TELEGRAM_ADMIN_CHAT_ID ""
  definir SINAIS_TELEGRAM_WEBHOOK_URL ""
  definir SINAIS_TELEGRAM_WEBHOOK_SEGREDO ""
  chown sinais:sinais "$ENV_FILE" 2>/dev/null || true
  ok "domínio https://$DOMINIO · perfil $perfil (${ram_mb} MB de RAM, $cpus CPUs)"
}

# -------------------------------------------------------------------- subir
passo_subir() {
  info "Construindo e subindo (a primeira vez leva de 5 a 20 minutos)"
  local versao
  versao=$(git -C "$RAIZ" rev-parse --short HEAD 2>/dev/null || echo desconhecida)
  sed -i "/^SINAIS_VERSAO=/d" "$ENV_FILE"
  echo "SINAIS_VERSAO=$versao" >>"$ENV_FILE"
  "${COMPOSE[@]}" build --pull
  "${COMPOSE[@]}" up -d
  esperar_saudavel api 600
  esperar_saudavel frontend 300
  esperar_saudavel caddy 120
  ok "serviços no ar"
  local dominio
  dominio=$(valor_env SINAIS_DOMINIO)
  info "Conferindo https://$dominio (o certificado pode levar 1 a 2 minutos na primeira vez)"
  for _ in $(seq 1 60); do
    if curl -fsS --max-time 5 "https://$dominio/api/saude" >/dev/null 2>&1; then
      ok "https://$dominio respondendo com HTTPS válido"
      return
    fi
    sleep 5
  done
  echo "Aviso: https://$dominio ainda não respondeu. Confira o DNS do domínio e as portas 80/443"
  echo "na Security List da Oracle (docs/PRODUCAO.md, 'Problemas comuns')."
}

final() {
  local dominio
  dominio=$(valor_env SINAIS_DOMINIO)
  if [ -n "$ADMIN" ] && [ -t 0 ]; then
    "$AQUI/admin.sh" "$ADMIN"
  fi
  cat <<TEXTO

Pronto. Endereço: https://$dominio

Próximos passos:
  1. Administrador (2FA):  sudo $AQUI/admin.sh voce@exemplo.com
  2. Mercado Pago e e-mail: edite $ENV_FILE e rode sudo $AQUI/atualizar.sh --sem-git
  3. Atualizar o sistema:  sudo $AQUI/atualizar.sh
Guia completo: docs/PRODUCAO.md
TEXTO
}

if [ "$SOMENTE_ENV" = 1 ]; then
  passo_env
  exit 0
fi
exigir_root
passo_pacotes
passo_docker
passo_firewall
passo_swap
passo_usuario
passo_codigo
passo_env
if [ "$SUBIR" = 1 ]; then passo_subir; fi
final
