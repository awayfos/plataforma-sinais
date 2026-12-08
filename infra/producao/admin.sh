#!/usr/bin/env bash
# Cria (ou redefine) o administrador com 2FA e mostra o QR code para o aplicativo autenticador.
#
#   sudo infra/producao/admin.sh voce@exemplo.com ["Seu Nome"]
#
# A senha é pedida no terminal (ou vem de SINAIS_ADMIN_SENHA). Rodar de novo para o mesmo e-mail
# redefine a senha e o 2FA (o autenticador antigo deixa de valer).
set -euo pipefail
# shellcheck source=infra/producao/comum.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/comum.sh"
exigir_env
email=${1:-}
nome=${2:-Administrador}
[ -n "$email" ] || erro "uso: $0 EMAIL [NOME]"
if [ -z "${SINAIS_ADMIN_SENHA:-}" ]; then
  read -r -s -p "Senha do admin (mínimo 10 caracteres): " SINAIS_ADMIN_SENHA
  echo
  read -r -s -p "Repita a senha: " repetida
  echo
  [ "$SINAIS_ADMIN_SENHA" = "$repetida" ] || erro "as senhas não conferem"
fi
uri=$("${COMPOSE[@]}" exec -T -e SINAIS_ADMIN_SENHA="$SINAIS_ADMIN_SENHA" api \
  python -m sinais.processos.criar_admin --email "$email" --nome "$nome")
case "$uri" in otpauth://totp/*) ;; *) erro "não consegui criar o admin: $uri" ;; esac
if [ -t 1 ]; then
  echo
  echo "Escaneie com o aplicativo autenticador (Google Authenticator, Microsoft Authenticator, Authy…):"
  if command -v qrencode >/dev/null 2>&1; then qrencode -t ANSIUTF8 "$uri"; fi
  echo "Se não conseguir escanear, digite esta chave no aplicativo: $(printf '%s' "$uri" | sed -E 's/.*secret=([A-Z2-7]+).*/\1/')"
  echo "Não compartilhe este QR code nem a chave."
else
  echo "$uri"
fi
