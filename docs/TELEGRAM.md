# Telegram da RAVORA: guia passo a passo

Tempo: uns 15 minutos. Você precisa do Telegram no celular e acesso ao arquivo `.env.producao` do servidor.
Sem estes passos nada quebra: o serviço fica desligado e a página **Admin → Telegram** mostra o aviso.

## 1. Criar o bot com o @BotFather

1. No Telegram, procure por **@BotFather** (tem o selo azul de verificado) e toque em **Iniciar**.
2. Envie `/newbot`.
3. Quando ele pedir o nome, envie: `RAVORA`
4. Quando ele pedir o username, envie `ravora_sinais_bot` (se estiver ocupado, `ravora_oficial_bot`). Precisa terminar em `bot`.
5. O BotFather responde com uma linha assim: `Use this token to access the HTTP API: 123456789:AAH...`. Esse é o **token**. Copie e guarde. Quem tem o token controla o bot: não envie em grupos, e-mail ou prints.
6. Envie `/setuserpic`, escolha o bot e mande o arquivo `docs/design/telegram/bot-avatar-512.png`.
7. Envie `/setabouttext` e `/setdescription` e cole os textos de `docs/design/telegram/botfather.md`. Os comandos (`/setcommands`) o bot registra sozinho.

## 2. Criar o canal e adicionar o bot

1. No Telegram: menu → **Novo canal**. Nome `RAVORA`, descrição de `botfather.md`, foto `docs/design/telegram/canal-foto-640.png`.
2. Escolha público ou privado.
3. Abra o canal → toque no nome → **Administradores** → **Adicionar administrador** → procure o bot (`@ravora_sinais_bot`) → deixe marcada **Publicar mensagens** → **Salvar**.

## 3. Descobrir o id do canal e o seu id

**Seu id (chat do admin, recebe os avisos internos):**
1. Procure **@userinfobot**, toque em **Iniciar**. Ele responde com `Id: 123456789`. Esse número é o `SINAIS_TELEGRAM_ADMIN_CHAT_ID`.
2. Abra o seu bot da RAVORA e envie `/start` uma vez (o Telegram só deixa um bot escrever para quem já falou com ele).

**Id do canal:**
1. Publique qualquer mensagem no canal e encaminhe essa mensagem para o **@userinfobot** (ou para o **@RawDataBot**).
2. Ele mostra `Forwarded from chat: ... id: -1001234567890`. Esse número começa com `-100` e é o `SINAIS_TELEGRAM_CANAL_ID`.
   Se o canal for público, também funciona usar `@nomedocanal`.

## 4. Colocar no servidor e reiniciar

1. Edite `.env.producao` (na pasta do projeto no servidor) e preencha:

```
SINAIS_TELEGRAM_TOKEN=123456789:AAH...seu-token
SINAIS_TELEGRAM_CANAL_ID=-1001234567890
SINAIS_TELEGRAM_ADMIN_CHAT_ID=123456789
```

2. Reinicie: `infra/producao/atualizar.sh --sem-git` (ou `docker compose -f infra/producao/docker-compose.prod.yml --env-file .env.producao up -d telegram_bot api`).
3. Entre na RAVORA como admin → **Admin → Telegram**. Deve aparecer **Ativo**, o nome do bot e "Canal configurado".

## 5. Como o cliente conecta a conta

Perfil → **Conectar Telegram** → abre o bot com um código de uso único (vale 10 minutos). Para desconectar: botão **Desconectar** no Perfil ou `/desvincular` no bot. O bot nunca pede senha.

## O que é enviado, e para quem

- **Cada usuário conectado:** seus próprios alertas; sinais **públicos aprovados** (com janela de entrada e vencimento) e o resultado WIN/LOSS depois; relatório semanal (segunda, 09:00 de Brasília); aviso de assinatura vencendo (3 dias) e pagamento confirmado. Cada tipo pode ser desligado, e há horário de silêncio.
- **Canal:** resumo diário (leitura descritiva, "não é sinal"), resultados dos sinais públicos, estatísticas de transparência (segundas) e lições novas. Mais os posts que você compor em **Admin → Telegram**.
- **Só você (admin):** resumos da Mente da IA, alertas do modo sombra (ex.: desligamento automático de estratégia) e problemas de coletor/ticks. **Nada disso vai a usuários nem ao canal.**
- Nenhuma mensagem promete lucro; todas levam o aviso de risco.

## Webhook (opcional)

Por padrão o bot usa *long polling* (não precisa abrir nada). Para usar webhook: defina `SINAIS_TELEGRAM_WEBHOOK_URL=https://SEU-DOMINIO/api/telegram/webhook` e `SINAIS_TELEGRAM_WEBHOOK_SEGREDO=<texto aleatório de 32+ caracteres>` e reinicie `telegram_bot` e `api`. O Caddy já repassa `/api/*`; a API recusa chamadas sem o cabeçalho `X-Telegram-Bot-Api-Secret-Token` correto.

## Problemas comuns

- **Admin → Telegram diz "desligado":** `SINAIS_TELEGRAM_TOKEN` vazio ou serviço não reiniciado.
- **"não respondeu":** o contêiner `telegram_bot` está parado: `docker compose ... logs telegram_bot`.
- **Canal não recebe:** o bot não é administrador com "Publicar mensagens", ou o id está sem o `-100`.
- **Trocou o token:** gere outro com `/revoke` no BotFather, atualize `.env.producao` e reinicie.
