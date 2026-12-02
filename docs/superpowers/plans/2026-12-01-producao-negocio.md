# Plano — Fase 13: produção e negócio

- **Data:** 2026-12-01 · **Branch:** `producao-negocio` · **Aprovado pelo coordenador** (seguir sem pausa)
- **Objetivo:** deixar a plataforma pronta para rodar numa VM única (Oracle Always Free ARM64 ou VPS x86) e para vender (Pix pelo Mercado Pago, autocadastro, site público, LGPD, painel de negócio, PWA).
- **Regra de convivência:** outros agentes mexem em `Terminal.tsx`, motor de sinais/liquidador/diário (PR #21, migração 0003) e na área de educação (provável 0004). Este trabalho fica em arquivos novos sempre que possível e usa a migração **0005** (hoje com `down_revision = "0002"`; ao juntar com 0003/0004, trocar para a última — ver nota na própria migração).

## Arquitetura

- Backend: pacote novo `sinais.negocio` (e-mail, cadastro, pagamentos, Mercado Pago, LGPD, métricas, saúde) com portas (`Protocol`) e dublês em memória; PostgreSQL em `persistencia/repositorio_negocio_pg.py`. Rotas novas em `api/rotas/{cadastro,pagamentos,negocio_admin,site}.py`. `Servicos` ganha o campo opcional `negocio`.
- Gravador do livro de ofertas: pacote `sinais.livro` (escritor com rotação horária gzip e teto de tamanho, puro e testado) + processo `sinais.processos.gravador_livro` (perfil `pesquisa` no compose de produção).
- Produção: `infra/producao/` (compose, Caddyfile, Dockerfiles, scripts `instalar.sh`, `atualizar.sh`, `backup.sh`, `restaurar.sh`, `admin.sh`), workflows `producao.yml` (imagens arm64+amd64 e fumaça do compose de produção atrás do Caddy) e `deploy.yml` (manual, por SSH).
- Frontend: site público (`/`, `/precos`, `/transparencia`, `/termos`, `/privacidade`, `/aviso-de-risco`), cadastro/verificação/redefinição de senha, `/checkout/[plano]`, `/minha-assinatura`, admin `negocio`, `saude`, `lgpd`; PWA (manifesto, ícones gerados por `next/og`, service worker sem cache de `/api`).

## Tarefas (TDD: teste primeiro, ver falhar, implementar, ver passar)

1. Migração 0005 (pagamentos refeitos, eventos de pagamento, cadastros, tokens de conta) + tabelas SQLAlchemy + teste de integração de subida/descida.
2. `negocio.email`: console, memória, SMTP; configuração (`SINAIS_EMAIL_*`), produção recusa console.
3. `negocio.cadastro`: autocadastro com consentimento LGPD, token de verificação (hash), reenvio, esqueci/redefinir senha, limites por IP e e-mail, sem enumeração de contas.
4. `negocio.mercadopago`: cliente httpx (criar Pix, consultar), `X-Idempotency-Key`, verificação de `x-signature` (manifesto `id:…;request-id:…;ts:…;`, HMAC-SHA256), mapa de status. Testes com respostas gravadas e vetores de assinatura.
5. `negocio.pagamentos`: checkout (reaproveita Pix pendente), consulta com polling de reserva, webhook idempotente (sempre reconsulta a API), ativação/renovação (dias restantes somados), estorno/contestação encerram a assinatura daquele pagamento, eventos auditados.
6. `negocio.lgpd`: exportação JSON e anonimização (auditadas; pagamentos mantidos por obrigação fiscal, sem dados pessoais).
7. `negocio.metricas` (assinantes ativos, MRR, cadastros, churn, pagamentos por status, conversão) e `negocio.saude` (banco, Redis, idade do último candle/análise/tick, último backup).
8. Rotas + testes de rota (CI) + snapshot OpenAPI.
9. `sinais.livro` + processo + testes de escrita/rotação/teto.
10. `infra/producao` + workflows + shellcheck.
11. Frontend (Vitest + Playwright com Mercado Pago simulado) e PWA.
12. Docs: `docs/PRODUCAO.md`, `docs/fases/fase-13-producao-negocio.md`, PROGRESSO.

## Critério de pronto

CI verde em todos os jobs (backend, integração, infra, produção multi-arch + fumaça, frontend, e2e), PR aberto para `main`, sem merge.
