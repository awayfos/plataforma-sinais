# Produção (VM única)

Guia para o cliente, passo a passo: **`docs/PRODUCAO.md`**.

| Arquivo | O que faz |
|---|---|
| `docker-compose.prod.yml` | Pilha de produção: Caddy (só 80/443), frontend standalone, API, coletor, ticks, motores, ia_trader, liquidador, PostgreSQL/TimescaleDB, Redis, backup; `gravador_livro` no perfil `pesquisa`. Limites de memória pelo `.env.producao`, logs com rotação, healthchecks, `restart: unless-stopped`. |
| `Caddyfile` | HTTPS automático (`SINAIS_TLS_MODO=auto`) ou certificado interno (`interno`, testes); http→https; `/api/*` (inclusive WebSocket) direto para a API; cabeçalhos de segurança. |
| `instalar.sh` | Idempotente: Docker, firewall (inclusive a regra das imagens Ubuntu da Oracle), swap, usuário `sinais`, `.env.producao` com segredos aleatórios, perfil de memória, subida e conferência. `--somente-env` gera só o arquivo (CI). |
| `atualizar.sh` | Backup → `git pull` (ou `--sem-git`) → imagens novas com o sistema no ar → migrações → troca serviço a serviço. `--voltar` volta às imagens anteriores. |
| `backup.sh` / `backup.Dockerfile` | `pg_dump` diário, retenção, cópia externa opcional (rclone), status em `/backups/ultimo.json` (página de saúde). |
| `restaurar.sh` | Lista ou restaura um backup (procedimento TimescaleDB `pre_restore`/`post_restore`). |
| `admin.sh` | Cria/redefine o admin e mostra o QR do 2FA. |
| `fumaca-producao.sh` | Teste do CI (workflow `producao.yml`): tudo pelo Caddy com certificado interno. |

O IP do Caddy na rede interna é fixo (`SINAIS_IP_CADDY`, padrão `10.213.77.10`): só ele está em
`SINAIS_PROXIES_CONFIAVEIS`, então o IP real do cliente (limites de login, registros de acesso) vem do
`X-Forwarded-For` que ele escreve.
