# Setup passo a passo — AfiliadoPro

> Ordem recomendada (cada etapa é testável antes de avançar).
> Este guia complementa o `README.md` (seção "Setup da noite").

---

## 1. Telegram Bot

### Onde criar
- Abra o Telegram e envie `/newbot` ao **BotFather**.
- Escolha um nome (ex.: `AfiliadoPro`) e copie o `TELEGRAM_BOT_TOKEN`.

### Permissões do bot (no canal)
O bot precisa ser **administrador** do canal com, no mínimo:
- **Postar mensagens** (para enviar a oferta no canal)
- **Editar mensagens** (exibir novo preço se o produto mudar)
- **Apagar mensagens** (a partir de `bot_token` + `message_id`, para `Oferta encerrada`)
- **Adicionar reações** e **comentários** (se você usar respostas automáticas)

No Telegram, nas Configurações do canal → Administradores → Adicionar bot.
Não marque "comentários do canal não são mais suportados" se o bot deve
responder comentários (`pages_manage_comments` no Meta é separado; o bot
Telegram responde via `sendMessage`/`replyKeyboard`).

### Variáveis do `.env`
```bash
TELEGRAM_BOT_TOKEN=<token do BotFather, ex.: 123456:ABC-DEF...>
TELEGRAM_CHANNEL_ID=-1001234567890          # ID do canal (começa com -100)
TELEGRAM_ADMIN_CHAT_ID=<seu chat privado>   # o admin que recebe /parar, /pausar, etc.
TELEGRAM_CHANNEL_INVITE_URL=                # vazio até o canal existir
TELEGRAM_CHANNEL_USERNAME=                  # vazio até o canal existir
```

### Como testar
```bash
python scripts/check_setup.py          # verifica se a variavel ta preenchida
python -m pytest tests -q              # suíte (DRY_RUN)
```

---

## 2. Mercado Livre (afiliados)

### Onde criar
- Acesse https://www.mercadolivre.com.br/affiliados
- **Configurações → API de afiliados**
- Gere `ML_APP_ID` e `ML_CLIENT_SECRET`
- Obtenha `ML_ACCESS_TOKEN` via POST `https://api.mercadolivre.com.br/oauth/token`
  (credencial basic auth com `ML_CLIENT_SECRET`, body `grant_type=client_credentials`)
- Copie `ML_AFFILIATE_TAG`

### Permissões / escopos
- Leitura de itens (`/items/search`, `/seller/items`, `/affiliatte/items`) — **leitura**
- O affiliate usa apenas `read` (não precisa de publish). Token server-to-server.

### Variáveis do `.env`
```bash
ML_APP_ID=<id da app>
ML_CLIENT_SECRET=<segredo da app>
ML_ACCESS_TOKEN=<token de acesso obtido acima>
ML_AFFILIATE_TAG=<tag de rastreamento>
```

### Como testar
```bash
python -m pytest tests -q              # suíte (DRY_RUN)
python -m skills.monitor --once --dry-run --no-telegram   # monitor em DRY_RUN
```

---

## 3. Shopee (afiliados)

### Onde criar
- Visite o **Shopee Partner** → programa de afiliados
- **App & Credentials** → gere `SHOPEE_APP_ID` e `SHOPEE_SECRET`

### Permissões / escopos
- Gere links de afiliado via **Shopee Affiliate Open API** (GraphQL), com
  `subId` por canal. Token de acesso via `client_credentials`.

### Variáveis do `.env`
```bash
SHOPEE_APP_ID=<id da app>
SHOPEE_SECRET=<segredo da app>
```

### Como testar
```bash
python -m pytest tests -q              # suíte (DRY_RUN)
python -m skills.monitor --once --dry-run --no-telegram
```

---

## 4. Meta / Instagram (Graph API)

### Onde criar
1. Crie uma **Página do Facebook** e vincule à conta de negócios do Instagram.
2. No **Meta Developer** (developers.facebook.com):
   - Crie um App (Consumer ou Business).
   - Adicione **Product**: Instagram Graph.
   - Adicione escopos: `pages_read_engagement`, `pages_show_list`,
     `instagram_basic`, `instagram_manage_insights`,
     `pages_manage_comments`, `instagram_content_publish`.
   - Gere `META_APP_ID` e `META_APP_SECRET`.
   - Execute a concessão via OAuth (`/oauth/access_token`) com
     `client_id`, `client_secret`, `grant_type=authorization_code`,
     `redirect_uri`, `code` → obtenha `META_ACCESS_TOKEN`.
   - Preencha `INSTAGRAM_BUSINESS_ID` (ID da Página vinculada).
   - `META_VERIFY_TOKEN`: token que você escolhe (usado para validar webhook).

### Permissões / escopos
- `pages_read_engagement`, `pages_show_list`, `instagram_basic`,
  `instagram_manage_insights`, `pages_manage_comments`,
  `instagram_content_publish`
- Publicação: **Create Media Container** → aguarde processamento →
  **Publish** → salvar `media_id`.

### Variáveis do `.env`
```bash
META_APP_ID=<id da app>
META_APP_SECRET=<segredo da app>
META_ACCESS_TOKEN=<token de acesso>
META_VERIFY_TOKEN=<token chose para webhook>
INSTAGRAM_BUSINESS_ID=<id da pagina de negocios>
```

### Como testar
```bash
python -m pytest tests -q              # suíte (DRY_RUN)
python -m skills.monitor --once --dry-run --no-telegram
```

---

## 5. Webhook (opcional)

### Quando usar
- O agente atual usa **polling** (não depende de webhook). O webhook é
  opcional — use se quiser receber eventos de conteudo do Instagram em tempo
  real.

### Como configurar
1. No Meta Developer → seu App → **Webhooks** → Configure:
   - **Callback URL**: `https://seu-servidor.com/webhook`
   - **Verify Token**: `META_VERIFY_TOKEN`
2. Subscreva: `instagram.content_publish`, `instagram.media_deleted`
   (ou `instagram.insights` se usar insights).
3. Meta envia um `SUBSCRIBE` POST → seu servidor responde `200` e confirma
   o `hub.verify_token`.
4. Nota: o webhook do Instagram exige HTTPS válido (certificado ssl).

### Variáveis do `.env`
```bash
META_VERIFY_TOKEN=<token usado acima>
```

### Como testar
- Configure no Meta Developer e feche o fluxo `hub.challenge` com o seu
  servidor; sem servidor, o agente ignora o webhook e usa polling.

---

## Resumo rápido das variaveis

| Variavel                 | API            | Obrigatória | Uso                              |
|--------------------------|----------------|-------------|----------------------------------|
| ML_APP_ID / SECRET       | Mercado Livre  | sim         | app + app_secret para token      |
| ML_ACCESS_TOKEN          | Mercado Livre  | sim         | buscar produtos                  |
| ML_AFFILIATE_TAG         | Mercado Livre  | sim         | rastreamento de vendas           |
| SHOPEE_APP_ID / SECRET   | Shopee         | sim         | app + app_secret para token      |
| TELEGRAM_BOT_TOKEN       | Telegram       | sim         | envio de publicacoes             |
| TELEGRAM_CHANNEL_ID      | Telegram       | sim         | canal de publicacoes             |
| TELEGRAM_ADMIN_CHAT_ID   | Telegram       | sim         | admin que recebe comandos        |
| META_APP_ID / SECRET     | Instagram      | sim         | app + app_secret para token      |
| META_ACCESS_TOKEN        | Instagram      | sim         | publicar mídias                  |
| META_VERIFY_TOKEN        | Instagram/Web  | necessario  | validar webhook (opcional)       |
| INSTAGRAM_BUSINESS_ID    | Instagram      | sim         | conta de negocios                |
| WHATSAPP_ENABLED/token   | WhatsApp       | opcional    | canal extra (desativado por padrao) |
