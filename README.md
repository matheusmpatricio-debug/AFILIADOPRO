# AfiliadoPro

Autônomo de marketing de afiliados para **Shopee** (Open API real) e, futuramente,
Mercado Livre. Ele encontra ofertas, monta o **link de afiliado oficial**, gera arte e
legenda, publica em Telegram / Instagram e responde comentários (DM primeiro).

> **Status:** busca real do Shopee funcionando; link de afiliado oficial; monitor unificado;
> suíte de testes verde (`python run_tests.py`). `DRY_RUN=false` e
> `APPROVAL_MODE=false` em `config/.env` (publicação real habilitada).

---

## 1. Estrutura do projeto

```
afiliadopro/
├── config/
│   ├── .env.example            # variáveis de API (vazias)
│   ├── settings.yaml           # filtros, horários, pesos, threshold
│   └── prompts/                # templates de copy
├── core/
│   ├── engine.py               # fluxo: search → score → link → arte → copy → publish
│   ├── dispatcher.py           # publica a fila; 6 feed + 10 stories/dia (IG)
│   ├── migrations.py           # schema/migrações idempotentes (fonte única)
│   ├── database_manager.py     # SQLite com UPSERT (ON CONFLICT DO UPDATE)
│   └── constants.py            # paleta e produtos mockados (DRY_RUN)
├── skills/
│   ├── monitor.py              # entrypoint único do monitor (lock + estado único)
│   ├── product_research.py     # busca Shopee (paginada) e formatação do produto
│   ├── shopee_api.py           # Open API GraphQL + SHA256
│   ├── product_scoring.py      # pontuação e filtros (settings)
│   ├── affiliate_links.py      # link oficial (offerLink / generateShortLink)
│   ├── copywriter.py           # legenda R$ + aviso de afiliado
│   ├── art_creator.py          # feed 1080×1350 e story 1080×1920
│   ├── telegram_publisher.py   # Bot API (foto + legenda + botão "Ver oferta")
│   ├── instagram_publisher.py  # Graph API (container → FINISHED → publish)
│   ├── comment_responder.py    # DM-first, like + reply, pendente se falhar
│   ├── telegram_commands.py    # /parar /pausar /retomar /testar /aprovar /rejeitar
│   ├── telegram_notifier.py (scripts/) # notificação com escape HTML e fila
│   ├── analytics.py, reporting.py, post_monitor.py, channel_stories.py
│   └── ...
├── scripts/
│   ├── monitor_full.py         # lógica dos canais do monitor
│   ├── run_dry_run.py          # ciclo completo em DRY_RUN
│   ├── campanha_publicar.py    # publica campanha (feed+story+Telegram) com lock
│   ├── gera_artes_campanha.py  # artes limpas 1080x1350 / 1080x1920
│   └── check_setup.py          # confere variáveis (sem imprimir valores)
├── database/
│   ├── schema.sql              # schema (espelha core/migrations.py)
│   ├── init_schema.py          # aplica migrações
│   └── afiliadopro.db          # banco gerado
├── tests/                      # pytest (banco temporário, nunca o real)
├── requirements.txt
├── run_tests.py                # runner único
└── README.md
```

---

## 2. Pré-requisitos

- Python 3.10+
- `python -m pip install -r requirements.txt`

---

## 3. Configuração

```bash
cp config/.env.example config/.env   # preencha as chaves
python scripts/check_setup.py         # confere (não imprime valores)
```

| Variável | Uso |
|---|---|
| `SHOPEE_APP_ID`, `SHOPEE_SECRET` | Open API do Shopee (obrigatório para buscar de verdade) |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHANNEL_ID`, `TELEGRAM_ADMIN_CHAT_ID` | Bot e canal |
| `TELEGRAM_PENDENTES_CHAT`, `TELEGRAM_PENDENTES_THREAD` | Tópico de pendentes (/2) |
| `META_ACCESS_TOKEN`, `INSTAGRAM_BUSINESS_ID`, `FACEBOOK_PAGE_ID` | Instagram (Graph API) |
| `DRY_RUN` | `true` = não publica nada (padrão) |
| `APPROVAL_MODE` | `true` = aprovação manual no Telegram |

---

## 4. Como rodar

```bash
python scripts/run_dry_run.py                              # ciclo em DRY_RUN
python scripts/campanha_publicar.py --dry-run              # simula a campanha
python scripts/campanha_publicar.py                        # publica de verdade
python -m core.dispatcher --now --ids 45272,45274          # só esses posts
python -m skills.monitor --once --dry-run --no-telegram    # 1 ciclo do monitor
python -m skills.monitor --duration 3600                   # monitor por 60 min
python run_tests.py                                        # suíte completa
```

O `campanha_publicar.py` tem **lock de arquivo** (`run_campanha.lock`): duas
execuções concorrentes fariam o dispatcher publicar duplicatas antes de gravar
o `external_post_id`. Não rode duas instâncias.

O monitor tem **um entrypoint único**; os scripts antigos delegam a ele.

---

## 5. Shopee Open API

- Endpoint: `https://open-api.affiliate.shopee.com.br/graphql` (POST, JSON).
- Auth: header `Authorization: SHA256 Credential={AppId}, Timestamp={segundos}, Signature=SHA256(AppId+ts+payload+secret)`.
- Query: `productOfferV2(listType:0, sortType:2, page, limit)` → `productName, imageUrl, ratingStar, shopId, shopName, commissionRate, commission, price, productLink, offerLink`.
- Link curto: `mutation generateShortLink(input:{originUrl})`.
- A API **não expõe** `reviewCount` nem histórico de preço — não inventar esses números.

---

## 6. Contrato para o agente de IA

A operações e o contrato estão em `MODO_DE_USO.md` (seção 4) e em `FUNÇOES.MD`.
Regra de ouro: **sem link oficial, não publique nem envie link**.

---

## 7. Instagram

Publicação: `POST /{ig-id}/media` (image_url pública) → `GET /{container}?fields=status_code`
até `FINISHED` → `POST /{ig-id}/media_publish`.

Comentário: DM (private reply) primeiro; se a DM sair → curtir + responder; se falhar →
**pendente**; comentário antigo (`too_old`) → curtir e concluir.

Permissões: `instagram_basic`, `instagram_content_publish`, `instagram_manage_comments`,
`instagram_manage_engagement`, `instagram_manage_messages`, `pages_messaging`,
`pages_read_engagement`.

---

## 8. Banco de dados

- Schema em `database/schema.sql` e `core/migrations.py` (fonte única, idempotente).
- `DatabaseManager` aplica as migrações ao abrir; **nunca** use `INSERT OR REPLACE`.
- Testes usam banco temporário (`tests/conftest.py`).

---

## 9. Testes

```bash
python run_tests.py         # 37 testes
python -m pytest tests -q
```

---

## 10. Status

- [x] Busca real do Shopee (Open API) com paginação
- [x] Link de afiliado oficial (`offerLink`) e `generateShortLink`
- [x] Scoring/filtros com threshold de `settings.yaml`
- [x] Arte + legenda (R$, aviso de afiliado)
- [x] Telegram com botão "Ver oferta"
- [x] Instagram com `FINISHED` garantido
- [x] Monitor unificado com lock e anti-duplicata
- [x] `/testar` real, `/aprovar` `/rejeitar` funcionais
- [x] Postagens Feed + Story IG + Telegram dos produtos 1 e 5 publicados
  (IDs: feed 18154999387514734 / 18185511970428936; Telegram 72 / 74;
  stories 18131768161850517 e 17947012602369843)
- [x] Story promocional do canal publicada (IG: 18361553983169398)
- [x] Limites de publicação ajustados: IG = 6 Feed + 10 Stories/dia
- [x] Dispatcher publica `instagram_story` (media_type=STORIES)
- [ ] Links de afiliado ML reais (os atuais são placeholders — ver §13)
- [ ] Busca real do Mercado Livre (sem API pública)
- [ ] Métricas de cliques/vendas

Para operar no dia a dia, leia `MODO_DE_USO.md`.

---

## 11. Inicialização automática (Windows)

`start_afiliadopro.ps1` / `.bat` rodam o agente no logon, com lock de PID.
Registro no Agendador de Tarefas (admin):

```
schtasks /create /tn AfiliadoPro /tr "powershell.exe -NoProfile -ExecutionPolicy Bypass -File D:/HERMES/PROJETOS/afiliadopro/start_afiliadopro.ps1" /sc onlogon /ru mathe /f
```

Sem admin: importe `start_afiliadopro.reg` (chave Run do usuário).

---

## 12. Monitoramento de posts e stories

- `post_monitor.py` revalida preço/estoque e grava `price_history`/`alertas`.
- `channel_stories.py` gera 2 stories/dia (desativado até o canal existir).

---

## 13. Segurança e conformidade

- Nunca commitar `.env` nem tokens.
- Sempre incluir o aviso de afiliado nas legendas.
- Respeitar anti-repetição (15 dias) e rate limits.
- Escalar spam/ofertas fora do ar para o admin.
- **Pendência aberta (25/11):** `products.affiliate_url` dos itens ML (ids 1 e 5)
  são placeholders — `?tag=default_tag` e `mltify.exemplo.com`. A publicação da
  campanha usou esses campos conforme o briefing, mas **não geram comissão** e um
  deles leva a domínio inexistente. Suspender novas campanhas ML até o admin
  informar as tags/links reais. Ver `docs/campanha_20261125.md`.
- A API do ML respondeu **403** neste ambiente: não foi possível revalidar preço,
  estoque nem baixar imagem oficial dos itens ML (as artes usam ícone ilustrativo).

---

## 14. Documentos

- `MODO_DE_USO.md` — manual operacional + contrato do agente.
- `FUNÇOES.MD` — funções reais por módulo.
- `docs/campanha_20261125.md` — relatório da campanha dos produtos 1 e 5.
- `SETUP-STEP-BY-STEP.md` — configuração passo a passo.
- `PROXIMOS_PASSOS.MD` — backlog.

