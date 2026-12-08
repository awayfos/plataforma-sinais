# Fase 19: integração com o Telegram

## O que foi feito

- **Serviço `telegram_bot`** (`sinais.processos.telegram_bot`): long polling (padrão) ou webhook (a API valida `X-Telegram-Bot-Api-Secret-Token` e repassa pelo Redis `telegram:updates`; a API não conhece o token). Sem `SINAIS_TELEGRAM_TOKEN` fica desligado e publica `{"ativo": false}` em `telegram:status` (a página Admin → Telegram mostra o aviso).
- **Cliente** (`telegram/cliente.py`): Bot API oficial sobre httpx, sem SDK; o token nunca aparece em erros ou logs.
- **Ligação de conta** (`telegram/ligacao.py`): token de uso único, 10 min, guardado em SHA-256; deep link `https://t.me/<bot>?start=<token>`. Desvincular pelo Perfil (`DELETE /api/telegram`) e pelo bot (`/desvincular`). O bot nunca pede senha.
- **Comandos** (`telegram/comandos.py`): /start, /status, /alertas (liga/desliga por botão), /relatorio, /sinais (usa as mesmas regras de `/api/sinais`; ESPERAR mostra o motivo), /preferencias, /parar, /ajuda, /desvincular. Limite de 20 comandos por minuto por chat.
- **Fila de saída** (`telegram/fila.py`): Redis (ZSET por horário devido); 25 msg/s no total (Telegram: ~30), 1 msg/s por chat, pausa global em 429 (`retry_after`), backoff exponencial até 6 tentativas, fila de mortas, 403 desvincula o chat. Entrega "no máximo uma vez".
- **Notificações** (`telegram/notificacoes.py`): alertas (preço, região forte, rompimento, situação; porte de `alertas.ts`), sinais públicos com janela e vencimento, resultado WIN/LOSS só para quem recebeu o sinal, relatório semanal (segunda 09:00 America/Sao_Paulo), assinatura vencendo em 3 dias, pagamento confirmado. Gating de plano igual ao do app. Preferências por tipo, pausa e horário de silêncio (alertas e sinais ao vivo são descartados no silêncio; o resto espera o fim). Deduplicação persistente (`telegram_envios`).
- **Canal** (`telegram/canal.py`): resumo diário 08:00 (Leitura da IA, "não é sinal"), resultados dos sinais públicos 21:00 (só se existirem), estatísticas de transparência na segunda 10:00, lições novas (stream Redis `educacao.licoes`, campos `titulo`, `resumo`, `url`). Admin compõe, pré-visualiza e agenda posts em Admin → Telegram; todo post leva o rodapé de risco.
- **Admin** (`telegram/avisos_admin.py`): DMs só para `SINAIS_TELEGRAM_ADMIN_CHAT_ID`: trades da Mente da IA, alertas do modo sombra (desligamento automático) e saúde (ticks, candles, redis, banco, análise), uma mensagem por mudança de estado.
- **LGPD**: telefone opcional com consentimento explícito para WhatsApp/Telegram (`/api/eu/contato`), data do consentimento e da revogação; opt-out apaga o telefone. Entram na exportação (`telegram_vinculo`, `contato_mensagens`) e saem na anonimização.
- **Marca**: `docs/design/telegram/` (PNG 512 e 640 gerados do SVG, textos do BotFather).

## Invariantes de honestidade (testados)

- Sinal em modo sombra, sinal não validado e trades da Mente da IA nunca vão a usuário ou canal (`test_notificacoes.py`, `test_canal_admin.py`). A única fonte de sinais para usuários e canal é `somente_publicos` (modo `publico`).
- Resultado só WIN/LOSS; FORA_DA_TOLERANCIA, empate e SEM_DADO não são enviados.
- Nenhum texto promete lucro; /start, sinais, canal e BotFather levam o aviso de risco.

## Banco

Migração `0019_telegram` (revisão anterior: 0008): `telegram_vinculos`, `telegram_tokens`, `telegram_posts`, `telegram_envios`, `telegram_estado`, `contatos_usuario`. Se outra branch criar outra migração depois da 0008, aponte a `down_revision` da 0019 para a head atual (o teste `test_alembic_tem_uma_head` acusa).

## Testes

`backend/tests/unit/telegram/` (respostas gravadas em `gravados/`, sem rede), `tests/integracao/test_telegram_pg_redis.py` (PostgreSQL e Redis reais), fumaça em `infra/fumaca.sh` (serviço desligado sobe e publica o estado).

## Pendências

- Enviar WhatsApp: só o campo e o consentimento existem; não há integração.
- Lições: a fonte é o stream `educacao.licoes`; o módulo de educação precisa publicá-lo.
- Passo manual do cliente: `docs/TELEGRAM.md`.
