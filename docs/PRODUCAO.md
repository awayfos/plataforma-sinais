# Colocar a RAVORA no ar (produção)

Guia passo a passo para quem não é técnico. No fim você terá o site em `https://seu-endereco`, com HTTPS,
backup diário, cadastro de clientes e pagamento por Pix. Reserve umas 2 horas na primeira vez.

> **Antes de vender:** o design do projeto exige o **parecer jurídico** (CVM e defesa do consumidor) antes de
> cobrar de clientes. Os Termos de Uso, a Política de Privacidade e o Aviso de Risco estão no site como
> **rascunho — revisar com advogado**. Preencha os itens entre colchetes com o advogado antes do lançamento.

## Sumário

1. [O que vai rodar e quanto custa](#1-o-que-vai-rodar-e-quanto-custa)
2. [Criar a conta na Oracle Cloud](#2-criar-a-conta-na-oracle-cloud)
3. [Criar a máquina virtual (VM)](#3-criar-a-maquina-virtual-vm)
4. [Abrir as portas 80 e 443](#4-abrir-as-portas-80-e-443)
5. [Endereço do site: domínio próprio ou grátis](#5-endereco-do-site-dominio-proprio-ou-gratis)
6. [Instalar](#6-instalar)
7. [Criar o administrador (2FA)](#7-criar-o-administrador-2fa)
8. [E-mail (cadastro de clientes)](#8-e-mail-cadastro-de-clientes)
9. [Mercado Pago (Pix)](#9-mercado-pago-pix)
10. [Planos](#10-planos)
11. [Atualizar o sistema](#11-atualizar-o-sistema)
12. [Backups e restauração](#12-backups-e-restauracao)
13. [Saúde e monitoramento](#13-saude-e-monitoramento)
14. [Gravador do livro de ofertas (opcional)](#14-gravador-do-livro-de-ofertas-opcional)
15. [Problemas comuns](#15-problemas-comuns)
16. [Referência: segredos e arquivos](#16-referencia-segredos-e-arquivos)

## 1. O que vai rodar e quanto custa

Tudo roda numa única máquina virtual, em contêineres Docker:

| Peça | Para quê |
|---|---|
| Caddy | Porta de entrada: HTTPS automático (certificado grátis), redireciona http→https, protege com cabeçalhos de segurança. Só ele fica exposto (portas 80 e 443). |
| Site (Next.js) | Páginas públicas, cadastro, checkout, terminal, admin. |
| API (FastAPI) | Contas, pagamentos, dados de mercado, WebSocket ao vivo. |
| Coletor, ticks, motor de análise, motor de sinais, trader da IA (sombra, só admin), liquidador | Dados da Binance, análise, modo sombra e liquidação. |
| PostgreSQL + TimescaleDB, Redis | Banco de dados e mensagens internas. |
| Backup | `pg_dump` diário com 14 dias de retenção e cópia externa opcional. |

**Custos (valores de 01/12/2026, confira no site da Oracle):**

- **Oracle Cloud Always Free:** R$ 0. Desde junho de 2026 o gratuito de máquinas Arm (Ampere A1) é de
  **2 OCPUs e 12 GB de RAM** no total (antes eram 4 e 24). Também grátis: 200 GB de disco, 20 GB de Object
  Storage (para a cópia externa dos backups) e 10 TB de tráfego por mês.
  - **Atenção:** em contas só gratuitas a Oracle pode **recuperar (desligar) máquinas ociosas** (CPU, rede e
    memória abaixo de 20% por 7 dias). Esta plataforma trabalha pouco fora dos picos e pode cair nessa regra.
    Recomendação: depois de criar a conta, faça o **upgrade para Pay-As-You-Go** (Faturamento → Upgrade). Você
    continua sem pagar nada dentro dos limites gratuitos, a máquina não é recuperada por ociosidade e (segundo
    relatos do suporte da Oracle em junho de 2026) as contas Pay-As-You-Go mantêm 4 OCPUs e 24 GB grátis.
    Configure um **alerta de orçamento** de R$ 1 (Faturamento → Orçamentos) para ser avisado de qualquer cobrança.
- **Domínio próprio (opcional):** a partir de ~R$ 40/ano (`.com.br` no registro.br). Sem domínio, use o
  endereço grátis `<ip>.sslip.io`.
- **E-mail transacional:** Brevo grátis (300 e-mails/dia) ou outro SMTP.
- **Mercado Pago:** tarifa por Pix recebido, conforme o seu contrato com o Mercado Pago.

Qualquer outro servidor Linux (VPS x86-64 ou Arm, Ubuntu 22.04/24.04 ou Debian 12) também serve. Mínimo: 1 GB de
RAM com o perfil "pequeno" (o instalador cria memória de troca); recomendado: 4 GB ou mais.

## 2. Criar a conta na Oracle Cloud

1. Acesse **cloud.oracle.com** → **Sign up** (Inscrever-se).
2. Preencha nome, e-mail e país (**Brasil**).
3. **Home Region (região principal):** escolha **Brazil East (São Paulo)** ou **Brazil Southeast (Vinhedo)**.
   Essa escolha é **definitiva** e as máquinas grátis só podem ser criadas nela. Regiões dos EUA não servem: a
   Binance bloqueia acessos de lá.
4. Informe um cartão de crédito (só para verificar a identidade; nada é cobrado no gratuito).
5. Espere o e-mail "Your account is ready" (de minutos a algumas horas).
6. (Recomendado) Faça o upgrade para Pay-As-You-Go e crie o alerta de orçamento (seção 1).

## 3. Criar a máquina virtual (VM)

1. No painel da Oracle: **☰ → Compute → Instances → Create instance**.
2. **Name:** `plataforma-sinais`.
3. **Image and shape → Edit:**
   - **Image:** *Change image* → **Ubuntu** → **Canonical Ubuntu 24.04** (a versão "aarch64"/Arm aparece sozinha
     ao escolher o shape Ampere).
   - **Shape:** *Change shape* → **Ampere** → **VM.Standard.A1.Flex** → **2 OCPUs** e **12 GB** de memória (ou o
     máximo que a sua conta permitir).
4. **Networking:** deixe criar uma VCN nova com sub-rede pública e marque **Assign a public IPv4 address**.
5. **Add SSH keys:** *Generate a key pair for me* → **Save private key** (guarde esse arquivo `.key`: é a chave
   para entrar na máquina e para o deploy pelo GitHub).
6. **Boot volume:** *Specify a custom boot volume size* → **100 GB** (cabe no gratuito de 200 GB).
7. **Create**. Quando ficar "Running", anote o **Public IP address**.

Se aparecer **"Out of host capacity"**, tente outro *Availability Domain* ou tente de novo mais tarde.

## 4. Abrir as portas 80 e 443

São **dois** firewalls: o da Oracle (no painel) e o da própria máquina (o instalador cuida deste).

No painel: **☰ → Networking → Virtual cloud networks →** a sua VCN **→ Security Lists → Default Security List
→ Add Ingress Rules**, e adicione três regras com **Source CIDR** `0.0.0.0/0`:

| IP Protocol | Destination Port Range |
|---|---|
| TCP | 80 |
| TCP | 443 |
| UDP | 443 |

(A porta 22, do SSH, já vem aberta.)

## 5. Endereço do site: domínio próprio ou grátis

- **Com domínio próprio:** no painel do seu domínio (ex.: registro.br → DNS), crie um registro **A** apontando
  o nome (ex.: `sinais.seudominio.com.br` ou o próprio `seudominio.com.br`) para o **IP público** da VM. Espere
  alguns minutos até propagar.
- **Sem domínio:** não faça nada. O instalador usa `https://<ip-com-tracos>.sslip.io` (ex.: IP `150.230.10.20`
  vira `https://150-230-10-20.sslip.io`), que já aponta para a sua VM e recebe certificado HTTPS normal. Dá para
  trocar por um domínio depois (seção 15, "Trocar o endereço").

## 6. Instalar

Escolha **um** dos caminhos.

### Caminho A (recomendado): pelo GitHub, sem digitar comandos na VM

1. No GitHub do repositório: **Settings → Secrets and variables → Actions → New repository secret** e crie:

   | Nome | Valor |
   |---|---|
   | `SINAIS_SSH_HOST` | IP público da VM |
   | `SINAIS_SSH_USUARIO` | `ubuntu` |
   | `SINAIS_SSH_CHAVE` | o conteúdo inteiro do arquivo `.key` baixado na seção 3 (abra no Bloco de Notas e cole tudo, das linhas `-----BEGIN` até `-----END`) |
   | `SINAIS_SSH_KNOWN_HOSTS` | (obrigatório para atualizar; ver abaixo) |

   Para `SINAIS_SSH_KNOWN_HOSTS`, num computador com terminal rode `ssh-keyscan <IP-da-VM>` e cole a saída. Sem
   ele só a primeira instalação funciona (confia na máquina nessa conexão, com aviso amarelo); a ação
   *atualizar* recusa rodar sem ele.
2. (Opcional, recomendado) **Settings → Environments → New environment** `producao` e marque *Required
   reviewers* com o seu usuário: todo deploy pedirá a sua aprovação.
3. **Actions → Deploy (produção) → Run workflow**:
   - **acao:** `instalar`
   - **dominio:** o seu domínio (ou vazio para usar o sslip.io)
   - **email:** o seu e-mail (avisos do certificado HTTPS)
4. Espere ficar verde (10 a 25 minutos na primeira vez). O resumo do job mostra o endereço do site.

O código vai do GitHub para a VM pelo próprio workflow: a VM não precisa de acesso ao repositório privado.

### Caminho B: pela linha de comando

1. Entre na VM: `ssh -i caminho/da/chave.key ubuntu@<IP>` (no Windows, use o PowerShell ou o PuTTY).
2. Traga o código. Como o repositório é privado, crie no GitHub um **token** de leitura (Settings → Developer
   settings → Fine-grained tokens → acesso só a este repositório, permissão *Contents: Read-only*) e rode:

   ```bash
   sudo git clone https://<TOKEN>@github.com/awayfos/plataforma-sinais.git /opt/plataforma-sinais
   sudo git -C /opt/plataforma-sinais remote set-url origin https://github.com/awayfos/plataforma-sinais.git
   ```

   (A segunda linha tira o token do disco. Para os próximos `git pull`, use o caminho A ou uma *deploy key*.)
3. Instale:

   ```bash
   cd /opt/plataforma-sinais
   sudo infra/producao/instalar.sh --email voce@exemplo.com                 # endereço grátis sslip.io
   sudo infra/producao/instalar.sh --dominio sinais.seudominio.com.br --email voce@exemplo.com
   ```

### O que o instalador faz (e pode ser rodado de novo sem perder nada)

Instala Docker e utilitários; abre 80/443 no firewall da máquina (inclusive a regra especial das imagens Ubuntu
da Oracle, que bloqueiam tudo menos SSH); cria memória de troca; cria o usuário `sinais`; gera o
`.env.producao` com **senhas e chaves aleatórias fortes** (nunca as troca depois de criadas); escolhe o perfil de
memória pela RAM (`pequeno` < 3 GB, `medio` até 16 GB — o caso da Oracle gratuita —, `grande` acima); configura a
rotação de logs; constrói e sobe tudo; confere o HTTPS.

O arquivo `/opt/plataforma-sinais/.env.producao` tem as senhas do banco e a chave de cifra. **Não envie a
ninguém, não coloque no Git.** Guarde uma cópia num cofre de senhas: sem a `SINAIS_CHAVE_CIFRA`, o 2FA dos
administradores não abre num backup restaurado em outra máquina.

## 7. Criar o administrador (2FA)

Na VM (SSH):

```bash
sudo /opt/plataforma-sinais/infra/producao/admin.sh voce@exemplo.com "Seu Nome"
```

Ele pede a senha (mínimo de 10 caracteres) e mostra um **QR code** no terminal: escaneie com o Google
Authenticator, Microsoft Authenticator, Authy ou 1Password. Depois entre em `https://seu-endereco/login` com
e-mail, senha e o código de 6 dígitos. Rodar de novo para o mesmo e-mail redefine senha e 2FA.

## 8. E-mail (cadastro de clientes)

Sem e-mail configurado, o autocadastro fica **desligado** (o painel do admin avisa) e só o admin cria contas. Para
ligar, use um provedor SMTP. Exemplo com o **Brevo** (grátis até 300 e-mails/dia):

1. Crie a conta em brevo.com, valide o remetente (ou o domínio) e gere uma chave SMTP em
   **SMTP & API → SMTP**.
2. Na VM, edite o arquivo: `sudo nano /opt/plataforma-sinais/.env.producao` e preencha:

   ```
   SINAIS_EMAIL_BACKEND=smtp
   SINAIS_SMTP_HOST=smtp-relay.brevo.com
   SINAIS_SMTP_PORTA=587
   SINAIS_SMTP_USUARIO=<login SMTP do Brevo>
   SINAIS_SMTP_SENHA=<chave SMTP do Brevo>
   SINAIS_SMTP_REMETENTE=RAVORA <nao-responda@seudominio.com.br>
   SINAIS_SMTP_SEGURANCA=starttls
   ```
3. Aplique: `sudo /opt/plataforma-sinais/infra/producao/atualizar.sh --sem-git`.

Os e-mails enviados: confirmação de cadastro (link válido por 48 h), redefinição de senha (1 h) e aviso de
"tentativa de cadastro" quando alguém usa um e-mail que já tem conta.

## 9. Mercado Pago (Pix)

Sem as credenciais, os planos aparecem no site **sem botão de compra** e o painel do admin avisa. Comece **sempre
pelas credenciais de teste**.

1. Entre em **mercadopago.com.br/developers** → **Suas integrações → Criar aplicação** (tipo: pagamentos online,
   *Checkout Transparente*/API de pagamentos).
2. **Credenciais de teste → Access Token** (começa com `TEST-`). Copie.
3. **Webhooks → Configurar notificações:**
   - **URL** (modo de teste e de produção): `https://seu-endereco/api/pagamentos/webhook/mercadopago`
   - **Eventos:** marque **Pagamentos**.
   - Salve e copie a **assinatura secreta** (chave secreta do webhook).
4. No `.env.producao`:

   ```
   SINAIS_MP_ACCESS_TOKEN=TEST-...
   SINAIS_MP_WEBHOOK_SEGREDO=<assinatura secreta>
   ```

   e rode `sudo /opt/plataforma-sinais/infra/producao/atualizar.sh --sem-git`. O site mostra "Pagamentos em modo
   de teste".
5. Teste: crie uma conta no site, confirme o e-mail, escolha um plano, gere o Pix. Use **Simular notificação** no
   painel de webhooks do Mercado Pago para conferir que a URL responde (a plataforma recusa notificações sem
   assinatura válida e sempre confere o status direto na API do Mercado Pago).
6. **Produção:** cadastre uma **chave Pix** na conta do Mercado Pago, troque para as **Credenciais de produção**
   (Access Token `APP_USR-...`) e, se o painel mostrar uma assinatura secreta diferente para produção, atualize
   `SINAIS_MP_WEBHOOK_SEGREDO`. Rode `atualizar.sh --sem-git` de novo.

Como funciona: o cliente paga o período (sem renovação automática); a aprovação libera o acesso em segundos;
renovar soma os dias que faltavam; **estorno ou contestação** encerram o período pago por aquele Pix. Tudo fica
registrado (painel **Admin → Negócio**).

## 10. Planos

**Admin → Planos → Novo plano** (nome, duração em dias, preço, ativos, expirações, modo avançado, cursos). Planos
**ativos com preço maior que zero** aparecem na página de preços; planos grátis (ex.: demonstração) não. Para
tirar um plano da venda, desmarque "ativo" (quem já pagou continua até o vencimento).

## 11. Atualizar o sistema

- **Pelo GitHub (recomendado):** Actions → **Deploy (produção)** → Run workflow → `atualizar`.
- **Pela VM:** `sudo /opt/plataforma-sinais/infra/producao/atualizar.sh` (faz `git pull`; precisa de acesso ao
  repositório) ou `--sem-git` (só reaplica a configuração).

A atualização faz um backup, constrói as imagens novas **com o sistema no ar**, aplica as migrações do banco e
troca um serviço por vez, esperando cada um ficar saudável (a interrupção é de poucos segundos).

**Voltar à versão anterior:** `sudo /opt/plataforma-sinais/infra/producao/atualizar.sh --voltar` (as migrações do
banco não são desfeitas; se a versão nova mudou o banco, prefira restaurar o backup feito antes da atualização).

## 12. Backups e restauração

- Todo dia às 03:00 (horário de Brasília; `SINAIS_BACKUP_HORA_UTC=6`) sai um backup completo do banco, guardado por
  14 dias (`SINAIS_BACKUP_DIAS`). Também sai um antes de cada atualização.
- Ver os backups: `sudo /opt/plataforma-sinais/infra/producao/restaurar.sh` (sem argumentos, só lista).
- **Restaurar** (apaga o banco atual!):

  ```bash
  sudo /opt/plataforma-sinais/infra/producao/restaurar.sh sinais-20261201-060000.dump.enc
  ```
- Fazer um backup agora:
  `sudo docker compose -f /opt/plataforma-sinais/infra/producao/docker-compose.prod.yml --env-file /opt/plataforma-sinais/.env.producao exec backup backup.sh agora`

### Cópia externa dos backups (recomendado)

Um backup na mesma máquina não protege contra a perda da máquina. Para mandar cada backup também para o **Object
Storage da Oracle** (20 GB grátis):

1. Painel da Oracle: **Storage → Buckets → Create bucket** `sinais-backups` (privado).
2. **Perfil (canto superior direito) → Customer secret keys → Generate secret key**. Anote a *Access key* e a
   *Secret*.
3. Descubra o *namespace* (Perfil → Tenancy → Object storage namespace) e a região (ex.: `sa-saopaulo-1`).
4. Na VM, crie `/opt/plataforma-sinais/infra/producao/rclone/rclone.conf` (este arquivo nunca vai para o Git):

   ```ini
   [oci]
   type = s3
   provider = Other
   access_key_id = <Access key>
   secret_access_key = <Secret>
   endpoint = https://<namespace>.compat.objectstorage.<região>.oraclecloud.com
   region = <região>
   acl = private

   [oci-cifrado]
   type = crypt
   remote = oci:sinais-backups
   password = <gere com: docker run --rm rclone/rclone obscure "UMA-SENHA-LONGA">
   ```
5. No `.env.producao`: `SINAIS_BACKUP_RCLONE_DESTINO=oci-cifrado:` e rode `atualizar.sh --sem-git`.
   Os backups vão cifrados; a mesma retenção (14 dias) vale para a cópia externa. Guarde a senha do `crypt` no
   cofre de senhas, junto com o `.env.producao`.

Para restaurar a partir da cópia externa numa máquina nova: instale, copie o `rclone.conf`, baixe o arquivo com
`rclone copy oci-cifrado:sinais-XXXX.dump.enc .`, coloque-o no contêiner de backup (comando no topo do
`restaurar.sh`) e restaure.

**Cifra dos backups:** cada arquivo `sinais-*.dump.enc` é cifrado (AES-256, PBKDF2) com a `SINAIS_BACKUP_SENHA` do
`.env.producao` (o `instalar.sh` gera; o dump nunca fica em claro no disco). **Sem essa senha o backup não abre:**
guarde-a no cofre de senhas, fora da VM. O `restaurar.sh` decifra sozinho. Para abrir à mão numa máquina nova:
`openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -in sinais-XXXX.dump.enc -out banco.dump` (pede a senha) e depois
`pg_restore --no-owner -d sinais banco.dump`. Apague o `banco.dump` ao terminar. Em instalações antigas, rode
`instalar.sh --somente-env` para gerar a senha; backups antigos `.dump` (sem cifra) continuam restauráveis.

## 13. Saúde e monitoramento

- **Admin → Saúde da plataforma:** banco, Redis, idade do último candle, dos ticks e da análise, último backup,
  espaço em disco e versão no ar.
- **Admin → Negócio:** assinantes ativos, MRR, receita, cadastros, churn, conversão e últimos pagamentos.
- **Monitor externo grátis:** crie um monitor HTTP no UptimeRobot (ou similar) para
  `https://seu-endereco/api/saude` (responde `{"status":"ok"}`; 503 se banco ou Redis caírem).
- Logs: `sudo docker compose -f /opt/plataforma-sinais/infra/producao/docker-compose.prod.yml --env-file /opt/plataforma-sinais/.env.producao logs -f --tail=100 api`
  (os logs giram sozinhos: 5 arquivos de 10 MB por serviço).

## 14. Gravador do livro de ofertas (opcional)

Para pesquisa futura, grava a profundidade (20 níveis a cada 100 ms) do spot e dos futuros da Binance para
BTCUSDT e ETHUSDT, mais uma fotografia de 1000 níveis a cada 15 min, em arquivos `.jsonl.gz` por hora, com teto de
espaço (`SINAIS_LIVRO_LIMITE_GB`, padrão do perfil: 2/20/50 GB; os mais antigos são apagados). Uso estimado: perto
de 1 GB por dia.

```bash
cd /opt/plataforma-sinais
sudo docker compose -f infra/producao/docker-compose.prod.yml --env-file .env.producao --profile pesquisa up -d gravador_livro
```

## 15. Problemas comuns

- **O site não abre / certificado inválido:** confira as regras da Security List (seção 4); com domínio próprio,
  confira se o registro A aponta para o IP certo (`nslookup seu-dominio`). O Caddy tenta de novo sozinho; veja
  `... logs caddy`.
- **"Out of host capacity" ao criar a VM:** tente outro Availability Domain ou outro horário.
- **A VM foi desligada pela Oracle:** ociosidade em conta só gratuita (seção 1). Faça o upgrade para
  Pay-As-You-Go e ligue a máquina de novo (Compute → Instances → Start); os dados ficam.
- **Coletor com erro 451 da Binance:** a região da VM é bloqueada pela Binance (ex.: EUA). Use uma região do
  Brasil.
- **Cadastro não envia e-mail:** confira a seção 8 e `... logs api | grep email`.
- **Pix não aprova sozinho:** confira a URL e o evento "Pagamentos" do webhook (seção 9). Mesmo sem webhook, a tela
  do checkout consulta o Mercado Pago a cada poucos segundos e libera o acesso.
- **Trocar o endereço (ex.: de sslip.io para domínio):** no `.env.producao`, troque `SINAIS_DOMINIO`,
  `SINAIS_URL_PUBLICA` e `SINAIS_ORIGENS_PERMITIDAS` e rode `atualizar.sh --sem-git`. Atualize também a URL do
  webhook no Mercado Pago.
- **Esqueci a senha do admin / perdi o celular do 2FA:** rode o `admin.sh` de novo para o mesmo e-mail.

## 16. Referência: segredos e arquivos

| Onde | O quê | Quem cria |
|---|---|---|
| GitHub → Secrets: `SINAIS_SSH_HOST`, `SINAIS_SSH_USUARIO`, `SINAIS_SSH_CHAVE`, `SINAIS_SSH_KNOWN_HOSTS` (obrigatório para atualizar), `SINAIS_SSH_PORTA` (opcional) | Acesso do deploy à VM | Você (seção 6) |
| VM: `/opt/plataforma-sinais/.env.producao` | Senha do banco, chave de cifra, domínio, Mercado Pago, SMTP, perfil de memória | `instalar.sh` + você (seções 8 e 9) |
| VM: `infra/producao/rclone/rclone.conf` | Cópia externa dos backups | Você (seção 12) |

Nenhum segredo da aplicação fica no GitHub. Arquivos do kit: `infra/producao/` (`docker-compose.prod.yml`,
`Caddyfile`, `instalar.sh`, `atualizar.sh`, `restaurar.sh`, `admin.sh`, `backup.sh`). Detalhes técnicos e
evidência de testes: `docs/fases/fase-13-producao-negocio.md`.
