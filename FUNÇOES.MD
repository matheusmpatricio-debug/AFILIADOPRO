# FUNÇOES.MD — AfiliadoPro

> Tudo o que o sistema consegue fazer, com o arquivo/função real.

---

## 1. Busca e pontuação

| Função | Onde | Descrição |
|---|---|---|
| `search()` / `_shopee_search()` | `skills/product_research.py` | Busca ofertas reais da Shopee (Open API GraphQL+SHA256), paginada. |
| `node_to_product()` | `skills/product_research.py` | Converte o node da API para o formato interno (`external_id`, `short_code`, `affiliate_url`). |
| `list_offers()` / `list_offers_paginated()` | `skills/shopee_api.py` | Chamada à Open API (uma página / paginada e deduplicada). |
| `generate_short_link()` | `skills/shopee_api.py` | `generateShortLink` (fallback de link). |
| `score_product()` / `approved()` | `skills/product_scoring.py` | Pontuação 0–100 e aprovação (pesos/threshold de `SETTINGS["scoring"]`). |
| `should_pass()` | `skills/product_scoring.py` | Filtros eliminatórios (nota, reputação, teto de preço, categorias proibidas). |
| `rank_for_cycle()` | `skills/product_scoring.py` | Ordena candidatos: acessíveis primeiro, máximo de 2 caros. |
| `max_price()` / `expensive_threshold()` / `max_expensive_per_cycle()` | `skills/product_scoring.py` | Leitura dos limites de preço do mix. |
| `_candidatos()` | `core/engine.py` | Remove repetição recente e aplica o mix de preço no ciclo. |
| `recently_posted_offers()` / `has_post_on_date()` | `core/database_manager.py` | Anti-repetição (janela em dias) e 1 post/produto/dia. |

## 2. Link de afiliado

| Função | Onde | Descrição |
|---|---|---|
| `get_link()` / `generate_affiliate_url()` | `skills/affiliate_links.py` | Devolve o link **oficial** (`offerLink`/`generateShortLink`). Sem link → `None`. ML não tem API pública: devolve `None`. |
| `make_post_id()` | `skills/affiliate_links.py` | id de post determinístico (marketplace:external_id:canal). |
| `affiliate_url_for_post()` | `core/database_manager.py` | Mapa post → produto: `posts.external_post_id` → `products.affiliate_url`. Sem post/produto/link → `None`. |

## 3. Conteúdo e arte

| Função | Onde | Descrição |
|---|---|---|
| `generate()` | `skills/copywriter.py` | Legenda (R$, aviso de afiliado), mensagem de Telegram, ganchos A/B. |
| `_spec_bullets()` | `skills/copywriter.py` | "O que você leva" só com `spec` real; sem spec, seção omitida. |
| `create_feed()` / `create_story()` | `skills/art_creator.py` | Template único 4:5 e 9:16 (moldura, foto real, preço em caixa, CTA). |
| `_desconto_real()` / `_selo_desconto()` | `skills/art_creator.py` | Desconto do selo = `(original_price - price) / original_price`; ignora `discount_pct` da API; sem desconto real → sem selo. |
| `ensure_image()` / `ArtError` | `skills/art_creator.py` | Baixa `image_url` para `assets/raw_images/`; sem imagem, erro claro. |

## 4. Publicação

| Canal | Função | Onde |
|---|---|---|
| Instagram (feed) | `publish_feed()` | `skills/instagram_publisher.py` |
| Instagram (story) | `publish_story()` | `skills/instagram_publisher.py` |
| Telegram | `publish()` | `skills/telegram_publisher.py` |
| WhatsApp | `publish()` | `skills/whatsapp_publisher.py` (stub desativado) |

O `publish()` do Instagram garante `FINISHED` antes de `media_publish`.

### Dispatcher (fila de publicação)

| Função | Onde | Descrição |
|---|---|---|
| `Dispatcher.publicar_fila()` / `run_due()` | `core/dispatcher.py` | Publica posts `agendado`/`erro` pelo publisher do canal; idempotente por `external_post_id`. |
| `Dispatcher.publicar_um()` | `core/dispatcher.py` | Escolhe `publish_story()` para `instagram_story` e `publish()` para os demais; grava `status`, `external_post_id`, `published_at`. |
| `Dispatcher._contar_publicados_hoje()` / `_tem_capacidade()` | `core/dispatcher.py` | Conta publicações do dia **por canal** (feed e stories separados) e bloqueia ao atingir o limite. |
| `Dispatcher._ig_limit()` | `core/dispatcher.py` | Lê `channels.instagram.max_posts_per_day` (6) e `max_stories_per_day` (10) do settings. |

### Scripts de campanha

| Arquivo | O que faz |
|---|---|
| `scripts/gera_artes_campanha.py` | Gera feed 1080×1350 e story 1080×1920 com dados do banco, CTA e aviso de afiliado. Usa ícone ilustrativo quando não há imagem oficial. |
| `scripts/campanha_publicar.py` | Estagia e publica produtos 1 e 5 (feed, story, Telegram) + story promocional do canal. Lock de arquivo `run_campanha.lock` impede dupla execução. |

## 5. Interação

| Função | Onde | Descrição |
|---|---|---|
| `handle()` | `skills/comment_responder.py` | DM-first; curte+responde só com DM confirmada; pendente se falhar. Sem `affiliate_url` → DM genérica + `alert`. |
| `private_reply()` | `skills/instagram_interactions.py` | DM vinculada ao comentário (usa Page token). |
| `like_comment()` / `reply_comment()` / `get_comments()` | `skills/instagram_interactions.py` | Curtir, responder e ler comentários (`ordered_comments`). |
| `link_do_post()` / `alertar_sem_link()` | `scripts/monitor_full.py` | Link da DM sai do post (`external_post_id`); sem link oficial → mensagem genérica + alerta admin. Nunca link manual fixo. |

## 6. Monitoramento

| Função | Onde | Descrição |
|---|---|---|
| `main()` | `skills/monitor.py` | **Entrypoint único** (lock por pid) → `monitor_full.main()`. |
| `handle_ig_comments()` / `handle_ig_dms()` / `handle_telegram()` | `scripts/monitor_full.py` | Varrem todos os canais; estado único. |
| `is_product_request()` | `scripts/monitor_full.py` | Detecção restrita de pedido de produto. |

## 7. Telegram / aprovação

| Função | Onde | Descrição |
|---|---|---|
| `handle_command()` | `skills/telegram_commands.py` | `/parar` `/pausar` `/retomar` `/testar` `/pendente` `/aprovar` `/rejeitar` (só admin). |
| `criar_pendente()` | `skills/telegram_commands.py` | Cria `pending_post` para aprovação manual. |
| `send()` / `flush_queue()` | `scripts/telegram_notifier.py` | Notificação com escape HTML e fila idempotente. |

## 8. Dados e relatórios

| Função | Onde | Descrição |
|---|---|---|
| `DatabaseManager` | `core/database_manager.py` | UPSERT com `ON CONFLICT DO UPDATE`; aplica migrações. |
| `run_migrations()` | `core/migrations.py` | Migrações idempotentes (baseline + criação + conversão). |
| `generate_report()` | `skills/reporting.py` | Relatório diário/semanal/mensal. |
| `daily_summary()` | `skills/analytics.py` | Métricas por canal (janela correta). |

## 9. Limitações conhecidas

- **Instagram:** não é possível apagar/arquivar posts do feed pela Graph API.
- **Stories:** sem sticker de link → usar "Link na bio".
- **Mercado Livre:** sem API pública de afiliados → o agente não monta link artificial. Os links ML no banco (ids 1 e 5) são placeholders e precisam ser substituídos pelo admin.
- **API de itens do ML:** respondeu `403` neste ambiente → não foi possível revalidar preço/estoque nem baixar imagem oficial; as artes da campanha usam ícone ilustrativo (nunca foto falsa).
- **Instagram stories duplicadas:** a Graph API não permite apagar; expiram em 24 h (incidente de 25/11).
- **Shopee:** a Open API não expõe número de avaliações nem histórico de preço.

---

## 10. Checklist pré-postagem

Lista completa em `MODO_DE_USO.md` §1.1. Resumo dos pontos que o código já
bloqueia ou que o operador confere antes de agendar:

- produto vinculado ao post (`posts.product_id`) e `affiliate_url` oficial;
- arte com foto real + story gerada (`media_path` preenchido);
- `spec` real ou seção omitida; preço ≤ teto (`filters.max_price`);
- desconto calculado por `_desconto_real()` (nunca `priceDiscountRate`);
- anti-repetição (`filters.anti_repetition_days`) e 1 post/produto/dia.

**Sem link oficial, nada de link**: resposta genérica + alerta no admin.

---

## 11. Publicações recentes (25/11/2026)

Postagens concluídas (status `publicado` no banco, IDs confirmados na Graph API):

| Produto | Canal | Post ID | External ID | Status |
|---|---|---|---|---|
| 1 — Fone TWS (MLB57856554) | Feed IG | 45272 | 18154999387514734 | ✅ publicado |
| 1 — Fone TWS (MLB57856554) | Story IG | 140904643264581 | 18131768161850517 | ✅ publicado |
| 1 — Fone TWS (MLB57856554) | Telegram | 125225499668920 | 72 | ✅ publicado |
| 5 — Moto G86 5G (MLB57856553) | Feed IG | 45274 | 18185511970428936 | ✅ publicado |
| 5 — Moto G86 5G (MLB57856553) | Story IG | 100683710710471 | 17947012602369843 | ✅ publicado |
| 5 — Moto G86 5G (MLB57856553) | Telegram | 202130146656857 | 74 | ✅ publicado |
| Story promocional @t.me/tech_promos_br | Story IG | 213803100206395 | 18361553983169398 | ✅ publicado |

> Duas execuções concorrentes da campanha geraram duplicatas: mensagens Telegram
> 71 e 73 foram apagadas; duas stories IG duplicadas não podem ser apagadas via
> API e expiram em 24 h. Lock `run_campanha.lock` adicionado ao script.
> Relatório: `docs/campanha_20261125.md`.

## 10. Publicações recentes e verificações

| Produto | Canal | Post ID | Status |
|---|---|---|---|
| 1 — Fone TWS (MLB57856554) | Feed IG | 45272 | ✅ publicado |
| 1 — Fone TWS (MLB57856554) | Story IG | 140904643264581 | ✅ publicado |
| 1 — Fone TWS (MLB57856554) | Telegram | 125225499668920 | ✅ publicado |
| 5 — Moto G86 5G (MLB57856553) | Feed IG | 45274 | ✅ publicado |
| 5 — Moto G86 5G (MLB57856553) | Story IG | 100683710710471 | ✅ publicado |
| 5 — Moto G86 5G (MLB57856553) | Telegram | 202130146656857 | ✅ publicado |
| Story promocional @t.me/tech_promos_br | Story IG | 213803100206395 | ✅ publicado |

### Verificações realizadas
- **Imagens:** as artes publicadas (feed_FONEBTWS_v2.jpg, feed_MOTOG86_v2.jpg) são **ilustrações genéricas**, não fotos reais do produto. Causa: produto ML sem `image_path`/`image_url` cadastrados no banco (busca ML = mock), gerando arte a partir do template. Ação necessária: registrar fotos reais dos produtos.
- **Descontos:** corretos. Prod 1: 129,90→89,90 = 30,79% ≈ 31%. Prod 5: 2.999,00→2.096,00 = 30,11% ≈ 30%.
- **Legenda:** alterado para formato `de: R$2.999,00 / PARA: R$2.096,00` (skills/copywriter.py).

## 11. Próximos passos

- Métricas de publicação (cliques/vendas) reais.
- Reprocessar as artes com fotos reais dos produtos 1 e 5.
- Reels (FFmpeg) integrados ao ciclo.
- Análise de perfis de referência.
