# MODO DE USO — AfiliadoPro

> Manual operacional do agente de IA que opera o AfiliadoPro. Leia antes de operar.

---

## 1. O que o sistema faz

1. Busca ofertas reais na **Shopee** (Open API, GraphQL + SHA256).
2. Pontua e filtra (nota, comissão, categorias proibidas; reviews quando o marketplace expõe).
3. Monta o link de afiliado **oficial** (`offerLink`).
4. Gera arte (feed 4:5 / story 9:16) e legenda (com aviso de afiliado).
5. Agenda e publica no **Instagram** e no **Telegram**.
6. Responde comentários: **DM primeiro**, depois curtir + responder.
7. Monitora comentários/DMs e avisa o admin no Telegram.

Configuração atual (`config/.env`): `DRY_RUN=false` e `APPROVAL_MODE=false`
(publicação real habilitada). Para simular, use `--dry-run` ou troque o flag
no `.env` — nunca publique sem conferir esses dois valores antes.

### Filtros de seleção (preço, mix e repetição)

Configurados em `config/settings.yaml` (`filters`) e aplicados pelo motor:

| Regra | Config | Comportamento |
|---|---|---|
| Teto eliminatório | `filters.max_price` (8000) | `product_scoring.should_pass` reprova `price > max_price` |
| Preferência por acessível | `filters.expensive_threshold` (1500) | candidatos ordenados por preço; acessíveis primeiro |
| Limite de caros | `filters.max_expensive_per_cycle` (2) | no máximo 2 produtos acima do limiar por ciclo/seleção |
| Anti-repetição | `filters.anti_repetition_days` (15) | oferta postada nos últimos N dias não volta |
| Um post por dia | — | o mesmo `product_id` não é postado 2× no mesmo dia |

- A seleção do ciclo é `product_scoring.rank_for_cycle()` (acessíveis por score,
  depois até 2 caros por score).
- `AfiliadoPro._candidatos()` remove do pool as ofertas já postadas na janela e
  depois aplica o mix.
- Antes de agendar, `DatabaseManager.has_post_on_date()` impede duplicidade no dia.
- Arte só é gerada com imagem real; sem foto, o ciclo registra erro e **não** agenda.

---

## 1.1 Checklist pré-postagem

Rode mentalmente antes de agendar/publicar qualquer post. Se algum item
falhar, **não publique** — corrija a origem (o motor já bloqueia arte sem foto
e link ausente; os demais itens são verificação operacional).

| # | Item | Onde conferir / quem garante |
|---|---|---|
| 1 | Produto vinculado ao post (`posts.product_id`) | banco; `affiliate_url_for_post()` resolve pelo `external_post_id` |
| 2 | `affiliate_url` oficial preenchido (vindo do `offerLink`/API) | `products.affiliate_url`; sem link → **nunca** link manual |
| 3 | Arte com foto real (`image_path`/`image_url`) | `art_creator.ensure_image()`; sem foto → `ArtError` e post não agenda |
| 4 | `spec` real ou seção omitida | `copywriter._spec_bullets()`; nunca spec de outra categoria |
| 5 | Preço ≤ teto (`filters.max_price`) | `product_scoring.should_pass()` |
| 6 | Desconto calculado (original vs price), **sem** `priceDiscountRate` | `art_creator._desconto_real()`; sem desconto real → sem selo |
| 7 | Story gerada junto com o feed | `art_creator.create_story()` no ciclo |
| 8 | Anti-repetição respeitada (`filters.anti_repetition_days`) e 1 post/dia | `DatabaseManager.recently_posted_offers()` / `has_post_on_date()` |
| 9 | `media_path` preenchido antes de agendar | `posts.media_path`; sem arte o post não é criado |

Vale repetir: **sem link oficial, não se envia link** — nem no comentário, nem
no DM, nem no Telegram. Nesses casos a resposta é genérica ("confira as
ofertas fixadas no perfil") e o admin recebe alerta.

---

## 2. Como rodar

```bash
python -m pip install -r requirements.txt
python scripts/check_setup.py          # conferir variáveis (não imprime valores)

python scripts/run_dry_run.py          # ciclo completo em DRY_RUN
python -m skills.monitor --once --dry-run --no-telegram   # um ciclo do monitor
python -m skills.monitor --duration 3600                   # monitor por 60 min
```

O monitor tem **um entrypoint único** (`skills/monitor.py`, com lock por pid).
Os scripts antigos (`monitor_dms.py`, `watch_and_respond.py`,
`watch_instagram_comments.py`, `monitor_routine.py`) foram descontinuados e
apenas delegam ao entrypoint único.

### Dispatcher automático (publicar a fila)

Publica os posts com status `agendado` pelo publisher do canal, com intervalo
entre posts (padrão 10 min) e idempotente (quem já tem `external_post_id` ou
status `publicado` não sai de novo).

```bash
python -m core.dispatcher --now --intervalo 600                 # publica a fila toda
python -m core.dispatcher --now --ids 11162270216187,33242703800221   # só alguns
python -m core.dispatcher --due                                 # só os vencidos (cron)
python -m core.dispatcher --now --dry-run                       # simula sem publicar
```

- `--now`: publica todos os agendados (ordenados por `scheduled_at`).
- `--due`: publica apenas `scheduled_at <= agora` — use em cron periódico.
- O intervalo é aplicado **entre** posts, nunca após o último.
- Respeita `DRY_RUN` (`SETTINGS["defaults"]["dry_run"]`); com `--dry-run` não
  chama o publisher nem grava `external_post_id`.
- Em erro, registra `status='erro'` + `error_message` e segue para o próximo.

**Agendar no cron do Hermes** (sugestão, validar antes de ativar):

```
# a cada 5-10 min, publica o que estiver vencido
*/5 * * * *  cd /d/HERMES/PROJETOS/afiliadopro && python -m core.dispatcher --due
```

Cuidados: manter `max_posts_per_day` e o intervalo de 10 min; não rodar dois
dispatchers ao mesmo tempo (o banco é SQLite); rodar `--now` apenas sob demanda.

---

## 3. Comandos do Telegram (somente o admin)

| Comando | Ação |
|---|---|
| `/parar` | para o agente |
| `/pausar` | pausa novas postagens |
| `/retomar` | retoma |
| `/testar [api]` | testa a API de fato (`ml`, `shopee`, `telegram`, `instagram`) |
| `/pendente` | mostra a postagem pendente de aprovação |
| `/aprovar` | aprova a postagem pendente |
| `/rejeitar` | rejeita a postagem pendente |

Quem não for o `TELEGRAM_ADMIN_CHAT_ID` recebe "sem permissão".

---

## 4. Contrato de operações para o agente de IA

O agente **não** deve tocar o banco nem implementar regra de negócio. Chame a
camada Python:

| Operação | Como chamar | Entrada | Saída |
|---|---|---|---|
| `buscar_produtos` | `product_research.search(marketplace, limit=)` | `marketplace`, `limit` | lista com `external_id`, `title`, `price`, `rating`, `affiliate_url`, `short_code` |
| `obter_link` | `affiliate_links.get_link(produto)` | produto | produto com `affiliate_url` oficial |
| `gerar_post` | `copywriter.generate(produto)` + `art_creator.create_feed/create_story` | produto | `caption`, `telegram`, `hooks`, caminho da arte |
| `agendar` | `AfiliadoPro._pick_slot()` | — | `{channel, weekday, hour}` |
| `publicar` | `AfiliadoPro.run_cycle()` / `*_publisher.publish()` | produto, copy, arte, slot | `{status, id/message_id, external_post_id}` |
| `responder_comentario` | `comment_responder.handle(comment, produto, dry_run)` | comment (`comment_id`, `text`, `username`), produto | comment com `replied`/`dm_sent` |
| `relatorio` | `skills.reporting.generate_report(period)` | `daily`/`weekly`/`monthly` | dict com stats e top produtos |

Regras de uso:
- **Sem link oficial, não publique nem envie link.** `get_link()` devolve `None`
  quando a API não fornece o link (ex.: Mercado Livre).
- `DRY_RUN=true` nunca publica/envia nada; use para validar.
- O monitor responde **uma vez por `comment_id`** (anti-duplicata).
- Nunca rode dois monitores ao mesmo tempo (o lock avisa).

---

## 5. Variáveis de ambiente

Ver `config/.env.example` (nunca commitar o `.env`).

- **Shopee:** `SHOPEE_APP_ID`, `SHOPEE_SECRET`
- **Instagram:** `META_APP_ID`, `META_APP_SECRET`, `META_ACCESS_TOKEN`,
  `INSTAGRAM_BUSINESS_ID`, `FACEBOOK_PAGE_ID`
- **Telegram:** `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHANNEL_ID`,
  `TELEGRAM_ADMIN_CHAT_ID`, `TELEGRAM_PENDENTES_CHAT`, `TELEGRAM_PENDENTES_THREAD`
- **Modo:** `DRY_RUN`, `APPROVAL_MODE`

---

## 6. Instagram

Publicação: `POST /{ig-id}/media` (image_url pública) → `GET /{container}?fields=status_code`
até `FINISHED` → `POST /{ig-id}/media_publish`.

Comentário (regra do usuário):
1. DM (private reply) com o link **primeiro**;
2. se a DM sair → curtir + responder publicamente;
3. se a DM falhar → **pendente** (sem curtir/responder);
4. comentário antigo (`too_old`) → curtir e concluir.

Permissões necessárias: `instagram_basic`, `instagram_content_publish`,
`instagram_manage_comments`, `instagram_manage_engagement`,
`instagram_manage_messages`, `pages_messaging`, `pages_read_engagement`.
**Limites do Instagram (`config/settings.yaml`):** 6 posts de feed/dia e 10
stories/dia, contados separadamente por `channel` no dispatcher. O limite
antigo (`max_posts_per_day: 20`, feed+stories juntos) foi reduzido.

### Legenda e hashtags (política Q2)

A legenda é gerada por `skills/copywriter.py` (`generate()`) e obedece a:

| Regra | Como é aplicada |
|---|---|
| Abre com **2–4 palavras-chave** descritivas | `_palavras_chave()` deriva do próprio título (nada inventado) |
| Fecha com **3–5 hashtags de nicho** | `_hashtags()` escolhe por pilar: `tecnologia`, `casa` ou `geral` |
| Hashtags genéricas removidas | `#Ofertas`, `#Promocoes`, `#Compras`, `#MelhorPreco`, `#Vantagem` não são usadas |
| Aviso de afiliado obrigatório | mantido, sempre que há link |
| CTA "COMENTE 'QUERO'" | mantido no fim, antes das hashtags |

A tabela de hashtags fica em `config/settings.yaml` (`copy.hashtags_por_pilar`),
com o total em `copy.hashtags` (padrão 5). `config.py`/`core/constants.py` têm os
mesmos defaults.

**Alt text (texto alternativo):** a Graph v27 aceita o campo `alt_text` no
`POST /{ig-id}/media` **somente para posts de imagem no feed**. O texto é gerado
por `copywriter.alt_text(product)` (`Foto de {produto}, com etiqueta de preço de R$ …`).
**Limitação:** Stories e Reels **não aceitam** `alt_text` nessa API — o story e o
reel seguem sem texto alternativo. Para esses formatos, a acessibilidade depende
do conteúdo visual/legendado.

### Preço mudou depois da publicação

O post do Instagram **não pode ter a legenda editada** depois de publicado
(a Graph API só permite editar em janela curta e não corrige arte/legenda de
feed de forma confiável). Por isso o comportamento é:

1. `post_monitor` revalida o produto (preço/disponibilidade) e sinaliza a
   divergência: grava `price_history`, atualiza `products.live_status`
   (`preco_alterado`) e manda alerta no Telegram.
2. Ação é **comment/aviso ou aceitar**: se o preço caiu, o consumidor paga
   menos (aceita-se e o post vira candidato a republicação); se subiu acima
   do teto, pausa-se o envio de link nos comentários/DMs e o admin decide.
3. **Não alterar o post automaticamente.** A correção é remover/avisar
   manualmente ou republicar com o preço novo.

Na prática, quem envia link é o monitor, e ele usa o `affiliate_url` oficial
do produto vinculado ao post — nunca um link fixo.

### Campanha de 25/11 (produtos 1 e 5)

```bash
python scripts/gera_artes_campanha.py    # artes limpas feed/story
python scripts/campanha_publicar.py --dry-run
python scripts/campanha_publicar.py      # publica de verdade (lock)
```

- Posts antigos `encerrado` e nunca publicados (45272/45274) são **reabertos**
  como `agendado` — o dispatcher ignora `encerrado`, por isso é preciso reagendar.
- `instagram_story` agora é um canal habilitado no settings e usa
  `publish_story()` (media_type=STORIES).
- **Nunca rode duas instâncias**: o dispatcher só fica idempotente *depois* de
  gravar o `external_post_id`. Duas execuções concorrentes em 25/11 publicaram
  duplicatas (Telegram 71/73 apagadas; 2 stories IG expiram em 24 h — a Graph
  API não apaga). O script agora cria `run_campanha.lock`.
- Relatório completo: `docs/campanha_20261125.md`.

---

## 7. Banco de dados

- Schema em `database/schema.sql` e em `core/migrations.py` (fonte única).
- `DatabaseManager` aplica as migrações automaticamente (idempotentes).
- **Nunca** use `INSERT OR REPLACE` no núcleo; use `ON CONFLICT DO UPDATE`.
- Testes usam banco temporário (`tests/conftest.py`), nunca o banco real.

---

## 8. Segurança

- Nunca commitar `.env` nem tokens.
- Token longo do Meta expira em 60 dias → renovar.
- Não expor tokens/secret no chat ou nos logs.

---

## 9. Testes

```bash
python run_tests.py                    # suíte completa (pytest)
python -m pytest tests -q              # equivalente
python scripts/check_setup.py          # variáveis
```
