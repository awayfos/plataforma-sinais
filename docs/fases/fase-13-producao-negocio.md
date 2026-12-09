# Fase 13 — Produção e negócio

- **Data:** 2026-12-01 · **Branch:** `producao-negocio` (sobre `main` depois do PR #21) · **Plano:**
  `docs/superpowers/plans/2026-12-01-producao-negocio.md`
- **Objetivo:** rodar em produção numa VM única e vender: deploy, HTTPS, backups, autocadastro, Pix, site público,
  LGPD, painel de negócio e PWA.
- **Guia do cliente:** `docs/PRODUCAO.md`.

## O que foi construído

### 1. Kit de produção (`infra/producao/`)

- `docker-compose.prod.yml`: Caddy (único com portas, 80/443 TCP e 443 UDP), frontend em contêiner de produção
  (servidor standalone do Next, o mesmo do `next start`, com o build feito na plataforma de quem constrói e o
  runtime na arquitetura alvo), API, coletor, ticks, motor de análise, motor de sinais, liquidador, TimescaleDB,
  Redis sem persistência, backup e o gravador do livro (perfil `pesquisa`). Limites de memória por variável,
  `restart: unless-stopped`, healthchecks (banco, Redis, API por `/api/saude`, frontend, Caddy), rotação de logs
  (10 MB × 5). Rede interna com IP fixo do Caddy: só ele é proxy confiável (`SINAIS_PROXIES_CONFIAVEIS`).
- `Caddyfile`: HTTPS automático (Let's Encrypt/ZeroSSL) para o domínio ou para o endereço grátis `<ip>.sslip.io`;
  certificado interno para testes; `/api/*` e `/api/ws` direto para a API; HSTS, CSP, X-Frame-Options,
  nosniff, Referrer-Policy, Permissions-Policy (sem sobrescrever os da API), `Server` removido.
- `instalar.sh` (idempotente): Docker, firewall (inclusive a regra REJECT das imagens Ubuntu da Oracle, persistida
  com `netfilter-persistent`; ufw nos demais), swap, usuário `sinais`, clone se preciso, `.env.producao` com
  segredos aleatórios (`openssl rand`), `SINAIS_AMBIENTE=prod`, origens e URL pública a partir do domínio,
  perfil de memória pela RAM, subida e conferência por HTTPS. `--admin` cria o admin no fim.
- `atualizar.sh`: backup → código → imagens novas com o sistema no ar → migrações → troca serviço a serviço
  esperando cada um ficar saudável; `--voltar`.
- `backup.sh`/`backup.Dockerfile`: `pg_dump -Fc` diário, retenção em dias, opção sem dados de mercado, cópia
  externa por rclone (ex.: Object Storage da Oracle, cifrado com `crypt`), status lido pela página de saúde.
  `restaurar.sh`: `timescaledb_pre_restore` → `pg_restore` → `timescaledb_post_restore`, com os serviços parados.
- `admin.sh`: admin com 2FA e QR code no terminal.
- Workflows: `producao.yml` (shellcheck, `.env.producao` gerado duas vezes sem diferença, `compose config`,
  `caddy validate` nos dois modos, imagens backend/frontend/backup em **linux/amd64 + linux/arm64** com buildx e
  QEMU, e a fumaça `fumaca-producao.sh`) e `deploy.yml` (manual, por SSH, com os segredos
  `SINAIS_SSH_HOST`, `SINAIS_SSH_USUARIO`, `SINAIS_SSH_CHAVE`, `SINAIS_SSH_KNOWN_HOSTS`, `SINAIS_SSH_PORTA`; o
  código vai pelo workflow, a VM não precisa de acesso ao repositório; ambiente `producao` para exigir aprovação).

A fumaça sobe o compose de produção com certificado interno para `sinais.test` e confere **pelo Caddy**:
redirecionamento http→https, cabeçalhos de segurança, página inicial, manifesto, service worker, robots,
`/api/saude`, login do admin com 2FA, IP real do cliente no registro de acesso (não o do Caddy), cookie
HttpOnly, saúde do admin, **WebSocket** (upgrade, dados do canal `candles:BTCUSDT:1m` e recusa de origem estranha
com 4403), backup, restauração (login de novo depois) e o gravador do livro gravando.

### 2. Gravador do livro de ofertas (`sinais.livro`)

Streams `depth20@100ms` do spot e dos futuros USDⓈ-M (mesmo consumidor com reconexão e renovação do coletor),
fotografias REST de 1000 níveis a cada 15 min, arquivos `livro-AAAAMMDDTHH-*.jsonl.gz` por hora (finalização
atômica: `.parcial` → nome final), recuperação de `.parcial` depois de queda (leitura tolera gzip truncado), teto
de tamanho apagando os mais antigos. Testes: escrita, rotação na virada da hora, teto, recuperação, arquivos
alheios preservados, mensagens inválidas descartadas.

### 3. Pagamentos Pix (Mercado Pago, sem SDK)

- `ClienteMercadoPago` (httpx): `POST /v1/payments` com `payment_method_id=pix`, `X-Idempotency-Key` = nossa
  referência, expiração de 30 min em horário de Brasília, `notification_url` só se https; `GET /v1/payments/{id}`
  com id validado. Falhas de rede/HTTP viram `ErroProvedor`.
- Webhook: `x-signature` (`ts`, `v1`) com HMAC-SHA256 do manifesto `id:{data.id};request-id:{x-request-id};ts:{ts};`
  (partes ausentes saem; id alfanumérico em minúsculas), comparação em tempo constante. Vetor fixo calculado fora
  do código (`openssl dgst`). O status **sempre** vem da API; o corpo da notificação não é confiado.
- `ServicoPagamentos`: exige e-mail verificado e plano à venda; reaproveita Pix pendente; limite de 10 cobranças
  por hora; aprovação ativa/renova numa transação (`SELECT … FOR UPDATE`, uma assinatura por pagamento mesmo com
  notificações simultâneas — provado no PostgreSQL real); dias restantes somados; estorno/contestação encerram só a
  assinatura daquele pagamento; valor ou referência divergentes não ativam (evento `divergencia`); consulta de
  reserva pela tela (no máximo a cada 10 s). Todos os passos em `eventos_pagamento`.
- Sem credenciais: pagamentos desligados, planos sem botão de compra e aviso no painel do admin. Credenciais
  `TEST-…`: aviso "modo de teste" no site e no admin.

### 4. Autocadastro e e-mail

E-mail plugável (`console` no desenvolvimento, `smtp` em produção — produção recusa `console`; sem backend, o
cadastro fica desligado). Cadastro com consentimento (versões dos textos, instante, IP), sem enumeração de contas
(e-mail existente recebe aviso), limites por IP e e-mail, verificação por token (hash no banco, 48 h, uso único),
reenvio, esqueci/redefinir senha (1 h, revoga sessões; nunca para admin). Tokens no fragmento do link.

### 5. Site público, SEO e PWA

`/` (landing no estilo do terminal: análise ao vivo, gráfico tick a tick idêntico à Binance, diário, gestão de
risco, cursos; "sinais só quando comprovados"; preços; perguntas), `/precos`, `/transparencia` (mostra "Ainda sem
sinais públicos" enquanto não houver), `/termos`, `/privacidade` (LGPD: controlador, encarregado, dados,
finalidades e bases legais, compartilhamento, retenção, direitos, segurança, cookies) e `/aviso-de-risco` — os três
como **rascunho — revisar com advogado**, posicionando o produto como análise de mercado e educação em
criptoativos, sem recomendação e sem links de corretora. Metadados, `metadataBase`, sitemap, robots (área logada
fora), imagem Open Graph e ícones gerados com `next/og`. PWA: manifesto, ícones 192/512/maskable, apple-icon,
service worker que **nunca** guarda `/api` (só `/_next/static` e uma página offline), dica "Adicionar à tela
inicial" (Android pelo `beforeinstallprompt`, iPhone com instruções). Login com links de cadastro e senha
esquecida e ajuste de espaçamento no celular; teste de "sem rolagem lateral" a 390 px em `/`, `/login` e
`/cadastro`.

#### Landing RAVORA (design aprovado, 2026-12-08)

Fonte: `docs/design/2026-12-08-landing-ravora.html` (layout, copy, cores #f5b400/#07090d, Anton + Inter + JetBrains
Mono, logotipo). `/` agora vive no grupo de rotas `(landing)` (cabeçalho e rodapé próprios do design); o restante do
site público continua em `(site)`. Estilo em `components/landing/landing.css`, escopado em `.rv` (fixa tokens escuros e
o ouro da marca, também no login). Mantido do site anterior: preços da API (`/api/publico/planos` e `/config`), links de
cadastro (`/cadastro`) e checkout (`/checkout/{id}`), link para `/transparencia`, rodapé com os textos legais em
rascunho, metadados/OG/sitemap.

- **Preços**: onde o design tem `[SEU PREÇO]` aparecem os planos ativos da API (nome, preço, período, itens derivados
  dos recursos; melhor custo mensal destacado). Sem planos: "Em breve". Nenhum preço no código.
- **Gráfico do herói**: o endpoint de velas (`/api/candles`) exige login, então é uma **ilustração estática** em SVG,
  rotulada "Ilustração" e com nota "não é preço nem dado ao vivo"; sem preço e sem "ao vivo". Os painéis de exemplo
  da seção de recursos levam "Exemplo ilustrativo".
- **FAQ** com `<details>`; layout responsivo (celular primeiro), fontes via `next/font`, alturas reservadas (gráfico e
  área de planos) para evitar deslocamento de layout.
- **Login**: layout dividido no mesmo visual (logotipo, "O mercado fala. A RAVORA traduz." e 3 pontos à esquerda,
  formulário com TOTP à direita; "Criar conta" e "Esqueci minha senha" mantidos).
- **Testes**: Vitest `tests/landing/planos.test.tsx` (planos da API, destaque, vazio "Em breve", erro, sem
  pagamentos); Playwright `e2e/landing.spec.ts` (seções, CTAs para cadastro/checkout, vazio, login, capturas desktop
  e celular em `capturas/`) e o `e2e/login.spec.ts` existente.

### 6. Conta do cliente e admin

`/checkout/[plano]` (QR, copia e cola, contagem até expirar, atualização automática até aprovar),
`/minha-assinatura` (situação, pagamentos, baixar os próprios dados). Admin: **Negócio** (assinantes ativos, MRR,
receita, cadastros, churn, conversão, pagamentos por status, últimos pagamentos, avisos de configuração),
**Saúde da plataforma** e **LGPD** (exportar JSON; anonimizar com confirmação pelo e-mail; auditadas sem dado
pessoal). A exportação inclui o diário de operações (PR #21) e a anonimização o apaga; pagamentos e assinaturas
ficam (obrigação fiscal) sem QR codes.

### 7. Banco

Migração **0008** (`down_revision = "0007"`): `pagamentos` refeita (a da 0002 nunca foi usada), `eventos_pagamento`,
`cadastros`, `tokens_conta`. O teste `test_alembic_tem_uma_head` garante uma única head.

## Decisões (rulings)

- **Oracle Always Free mudou:** desde 15/06/2026 o Ampere A1 gratuito é de 2 OCPU e 12 GB (antes 4/24), e contas só
  gratuitas têm máquinas ociosas recuperadas. Os perfis: `pequeno` (< 3 GB, ex.: VPS de 1 GB), `medio` (3–16 GB,
  inclui a Oracle gratuita atual; banco com 1/4 da RAM) e `grande` (≥ 16 GB, ajustado para 4 OCPU/24 GB). O guia
  recomenda upgrade para Pay-As-You-Go (sem custo dentro dos limites).
- **Frontend standalone** em vez de `next start` com `node_modules` completo: mesmo servidor de produção, imagem
  menor e build sem emulação para arm64 (o `next.config.ts` só liga `output: "standalone"` com `SINAIS_STANDALONE=1`,
  então desenvolvimento e e2e continuam iguais).
- **Imagens construídas na própria VM** (nativas na arquitetura dela); o CI prova que as duas arquiteturas
  constroem. Publicar em registro (GHCR) fica para depois.
- **E-mail não verificado** não impede o login; impede só a compra (assim não foi preciso mexer no login).
- **Sem renovação automática** (Pix avulso por período); renovar soma os dias restantes; trocar de plano vale a
  partir do pagamento.
- **Anonimização em vez de exclusão física**: pagamentos são guardados por obrigação fiscal.
- **Webhook sem janela de tempo do `ts`:** reenvios são inofensivos porque o processamento é idempotente e sempre
  relê a API.

## Adiado

- Publicar imagens no GHCR e deploy sem build na VM; CAPTCHA no cadastro (só limites por IP/e-mail hoje).
- Assinatura recorrente (débito automático) e cartão; nota fiscal.
- Exclusão automática de cadastros nunca confirmados.
- Métricas em SQL (hoje lê as tabelas inteiras; ok para milhares de clientes).
- Textos jurídicos finais (advogado) e dados da empresa (razão social, CNPJ, encarregado).

## Evidência do CI

Ver o PR da fase (jobs `CI`, `Frontend` e `Produção`, todos verdes no último commit).
