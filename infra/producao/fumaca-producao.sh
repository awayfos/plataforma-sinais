#!/usr/bin/env bash
# Fumaça da produção (CI): sobe o compose de produção com certificado interno do Caddy para
# sinais.test e confere, sempre PELO CADDY: redirecionamento http→https, cabeçalhos de segurança,
# site, /api/saude, login de admin com 2FA, IP real do cliente (X-Forwarded-For só do Caddy),
# WebSocket (upgrade, dados ao vivo e recusa de origem estranha), saúde do admin, backup,
# restauração e o gravador do livro de ofertas.
#
# Precisa de: Docker, sudo (para /etc/hosts), python3 com "websockets" e curl.
set -euo pipefail
cd "$(dirname "$0")/../.."
export ENV_FILE=$PWD/.env.producao
# shellcheck source=infra/producao/comum.sh
source infra/producao/comum.sh
DOM=sinais.test
URL=https://$DOM
TMP=$(mktemp -d)
CA=$TMP/raiz.crt

rm -f "$ENV_FILE"
SINAIS_TLS_MODO=interno infra/producao/instalar.sh --somente-env --dominio "$DOM" \
  --email ci@exemplo.com --perfil medio
sed -i 's/^SINAIS_HISTORICO_DIAS=.*/SINAIS_HISTORICO_DIAS=1/' "$ENV_FILE"
echo "SINAIS_HISTORICO_DIAS_1S=1" >>"$ENV_FILE"
echo "SINAIS_LIVRO_FUTUROS=0" >>"$ENV_FILE"  # fstream.binance.com recusa IPs dos EUA (runner)
grep -q " $DOM\$" /etc/hosts || echo "127.0.0.1 $DOM" | sudo tee -a /etc/hosts >/dev/null

falha() { echo "FALHOU: $*"; "${COMPOSE[@]}" ps; "${COMPOSE[@]}" logs --tail=80 api caddy frontend backup; exit 1; }

"${COMPOSE[@]}" up -d --build
esperar_saudavel api 600
esperar_saudavel frontend 300
esperar_saudavel caddy 120
for _ in $(seq 1 60); do
  "${COMPOSE[@]}" cp caddy:/data/caddy/pki/authorities/local/root.crt "$CA" >/dev/null 2>&1 && break
  curl -sk "$URL/" >/dev/null 2>&1 || true
  sleep 1
done
[ -s "$CA" ] || falha "sem a raiz do certificado interno do Caddy"
C=(curl -sS --cacert "$CA")

echo "== http → https"
r=$(curl -sS -o /dev/null -w '%{http_code} %{redirect_url}' "http://$DOM/precos")
case "$r" in 30[178]\ https://$DOM/precos) echo "redireciona: $r" ;; *) falha "redirecionamento ($r)" ;; esac

echo "== site e cabeçalhos de segurança"
for _ in $(seq 1 30); do "${C[@]}" -o /dev/null "$URL/" && break; sleep 2; done
"${C[@]}" -D "$TMP/cab" -o "$TMP/pagina" "$URL/"
grep -qi '^HTTP/[0-9.]* 200' "$TMP/cab" || falha "página inicial não respondeu 200"
for h in strict-transport-security content-security-policy x-frame-options x-content-type-options referrer-policy; do
  grep -qi "^$h:" "$TMP/cab" || falha "falta o cabeçalho $h"
done
grep -qi '^server:' "$TMP/cab" && falha "cabeçalho Server exposto"
grep -q "RAVORA" "$TMP/pagina" || falha "página inicial sem a marca"
"${C[@]}" -f -o /dev/null "$URL/manifest.webmanifest" || falha "manifesto PWA"
"${C[@]}" -f -o /dev/null "$URL/sw.js" || falha "service worker"
"${C[@]}" -f "$URL/robots.txt" | grep -q "Sitemap:" || falha "robots.txt"
echo "site ok"

echo "== API pelo Caddy"
[ "$("${C[@]}" "$URL/api/saude")" = '{"status":"ok"}' ] || falha "/api/saude"
"${C[@]}" "$URL/api/publico/config"; echo
"${C[@]}" -f "$URL/api/publico/planos" >/dev/null || falha "/api/publico/planos"

echo "== admin com 2FA"
SENHA="fumaca-$(openssl rand -hex 8)"
uri=$(SINAIS_ADMIN_SENHA="$SENHA" infra/producao/admin.sh admin@fumaca.local "Fumaça")
case "$uri" in otpauth://totp/*) ;; *) falha "admin.sh ($uri)" ;; esac
segredo=$(printf '%s' "$uri" | sed -E 's/.*secret=([A-Z2-7]+).*/\1/')
entrar() {
  local codigo
  codigo=$("${COMPOSE[@]}" exec -T api python -c "import pyotp,sys; print(pyotp.TOTP(sys.argv[1]).now())" "$segredo")
  "${C[@]}" -c "$TMP/jar" -o "$TMP/login" -w '%{http_code}' -H 'Content-Type: application/json' \
    -d '{"email":"admin@fumaca.local","senha":"'"$SENHA"'","totp":"'"$codigo"'"}' "$URL/api/auth/login"
}
st=$(entrar)
[ "$st" = 200 ] || falha "login do admin pelo Caddy ($st: $(cat "$TMP/login"))"
ip=$("${COMPOSE[@]}" exec -T db psql -U sinais -d sinais -tAc \
  "SELECT ip FROM registros_acesso WHERE evento = 'login' ORDER BY id DESC LIMIT 1" | tr -d '[:space:]')
echo "IP registrado no login: $ip"
{ [ -n "$ip" ] && [ "$ip" != "$(valor_env SINAIS_IP_CADDY)" ]; } || falha "IP do cliente virou o do Caddy ($ip)"
sessao=$(awk '$6 == "sinais_sessao" {print $7}' "$TMP/jar")
[ -n "$sessao" ] || falha "cookie de sessão ausente"
grep -q "#HttpOnly_$DOM" "$TMP/jar" || falha "cookie de sessão sem HttpOnly"

"${C[@]}" -b "$TMP/jar" "$URL/api/admin/saude" >"$TMP/saude"
jq -e '.componentes.banco.ok and .componentes.redis.ok' "$TMP/saude" >/dev/null || falha "saúde do admin: $(cat "$TMP/saude")"
echo "saúde do admin: $(jq -c '{status, versao}' "$TMP/saude")"

echo "== WebSocket pelo Caddy"
python3 - "$URL" "$CA" "$sessao" <<'PY'
import asyncio, json, ssl, sys
import websockets

url, ca, sessao = sys.argv[1], sys.argv[2], sys.argv[3]
ws_url = url.replace("https://", "wss://") + "/api/ws"
ctx = ssl.create_default_context(cafile=ca)

async def principal() -> None:
    cab = {"Cookie": f"sinais_sessao={sessao}"}
    async with websockets.connect(ws_url, ssl=ctx, origin=url, additional_headers=cab) as ws:
        await ws.send(json.dumps({"acao": "assinar", "canal": "candles:BTCUSDT:1m"}))
        msg = json.loads(await asyncio.wait_for(ws.recv(), 60))
        assert msg.get("canal") == "candles:BTCUSDT:1m", msg
        print("WebSocket ok:", str(msg)[:160])
    try:
        async with websockets.connect(
            ws_url, ssl=ctx, origin="https://intruso.exemplo", additional_headers=cab
        ) as ws:
            await asyncio.wait_for(ws.recv(), 10)
        raise SystemExit("origem estranha deveria ser recusada")
    except websockets.ConnectionClosed as e:
        assert e.rcvd is not None and e.rcvd.code == 4403, e
        print("origem estranha recusada com 4403")
    except websockets.InvalidStatus as e:
        print("origem estranha recusada no handshake:", e.response.status_code)

asyncio.run(principal())
PY

echo "== backup e restauração"
arquivo=$("${COMPOSE[@]}" exec -T backup /usr/local/bin/backup.sh agora | tail -n1)
echo "backup: $arquivo"
case "$arquivo" in *.dump.enc) ;; *) falha "backup sem a extensão .enc (cifra)" ;; esac
# shellcheck disable=SC2016  # $1 expande dentro do contêiner
"${COMPOSE[@]}" exec -T backup sh -c 'head -c 5 "$1" | grep -q PGDMP' _ "$arquivo" && falha "backup em claro (PGDMP)"
"${COMPOSE[@]}" exec -T backup cat /backups/ultimo.json
infra/producao/restaurar.sh "$(basename "$arquivo")" --sim
st=$(entrar)
[ "$st" = 200 ] || falha "login depois da restauração ($st)"
echo "login depois da restauração ok"

echo "== gravador do livro de ofertas (perfil pesquisa)"
"${COMPOSE[@]}" --profile pesquisa up -d gravador_livro
for _ in $(seq 1 60); do
  n=$("${COMPOSE[@]}" --profile pesquisa exec -T gravador_livro find /dados/livro -name 'livro-*' -size +4k | wc -l)
  [ "$n" -gt 0 ] && break
  sleep 2
done
[ "${n:-0}" -gt 0 ] || { "${COMPOSE[@]}" --profile pesquisa logs --tail=40 gravador_livro; falha "gravador sem dados"; }
"${COMPOSE[@]}" --profile pesquisa exec -T gravador_livro ls -l /dados/livro
echo "Fumaça da produção OK"
