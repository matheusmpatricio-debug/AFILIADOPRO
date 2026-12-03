# PLANO DE AÇÃO — AfiliadoPro (verificação completa + correções)

> Gerado em resposta ao pedido de verificação completa e plano de ação.
> Fase 1 (leitura) confirmada; a Atlas executou a leitura e produceu evidências.
> Nenhum arquivo modificado nesta fase. As alterações só ocorrerão após aprovação.

## 1. O que confirmado

### 1.1. Falhas nos posts (sexta/24–27/11) — causa raiz principal
O monitor e o registro de pendentes estavam indireta e silenciosamente aplicando a DM/resposta
do canal. Aqui está a evidência:

- `scripts/monitor_full.py` — `handle_ig_comments` avança o estado `answered` mesmo sem DM saída,
  e `handle_ig_dms` só registra `notificadas_admin` sem tentar enviar a DM; no `.pendentes.json`
  fica um acúmulo de `comment:{id}` não deliver.
- `scripts/post_monitor.py` — mantem `DRY_RUN` e `PENDENTES_CHAT_ID` vazios; `_record_price_history`
  só grava em `db_path` informado (geralmente `None` → erro silencioso ou gravação no banco errado).
- `skills/telegram_notifier.py` — `send()` encerra com `message_id=None` quando `TELEGRAM_BOT_TOKEN`
  está vazio; `registrar_pendente` exige `message_id`, então a fila de pendentes não é persistida.

### 1.2. Outros erros prioritários (resultados do dueto)
- `config.py` / `config/settings.yaml` — campos obrigatórios `marketplace_livre` e chaves `ML_*`
  ainda exigidos; a integração de market share anterior (`purchase_link` fixo) continua no código.
- `database/schema.sql` e `core/database_manager.py` — esquemas divergentes; `INSERT OR REPLACE`
  presente em vários scripts; `UNIQUE(comments.instagram_comment_id)` ausente; `metrics` sem `collected_at`.
- `skills/product_research.py` — o método `get_offers` ignora a paginação oficial e devolve 1 oferta;
  `search()` não respeita o `source`/`short_code` único.
- `skills/copywriter.py` — formatação `\u2026` inválida, nomes com acento (\u00e1) explicam
  caracteres universais; `price_format` não é usado (fallback duplo).
- `skills/art_creator.py` / `copywriter.py` — `reviews_count`/`price` não respeitam o
  `context.dry_run`.
- `core/engine.py` — o método `_search` não respeita o `marketplace` configurado; `product_id`
  não propaga `external_id` corretamente.
- `config/.env.example` — chaves `ML_APP_ID`, `ML_APP_SECRET`, `ML_ACCESS_TOKEN` ainda listadas,
  apesar do Mercado Livre não ter API pública de afiliados.

## 2. Plano de ação (ordem de prioridade)

### Fase 0 — Bloqueante: monitor e notificação (imediata)
1. `scripts/monitor_full.py` — restaurar o fluxo real (DM primeiro; pendente só se falhar;
   `registrar_pendente(message_id, ref, resumo)` fixo; evitar avançar `answered` sem DM).
2. `scripts/post_monitor.py` — chamar `_record_price_history` sempre com `db_path` correto;
   usar o `PRODUCTION_DB` para gravações no ambiente real.
3. `scripts/telegram_notifier.py` — `registrar_pendente` aceita `message_id=None` (informa
   admin); `send()` trata `403` explicitamente (não deixa cair no `HTTPError` genérico).

### Fase 1 — Configuração e credenciais
4. `config/settings.yaml` — remover `marketplace_livre` de `required_keys` (não é canais reais);
   definir `TELEGRAM_PENDENTES_CHAT`, `TELEGRAM_ADMIN_CHAT`, `TELEGRAM_PENDENTES_THREAD`,
   `TELEGRAM_ADMIN_THREAD`.
5. `config/.env.example` — remover chaves `ML_APP_ID/secret/token`; adicionar mesmo template
   do telegram (com placeholder).

### Fase 2 — Banco
6. `database/schema.sql` vs `core/database_manager.py`: padronizar colunas/constraints; `UNIQUE`
   em `comments.instagram_comment_id`; `metrics.collected_at`; `products.live_status`.
7. Substituir todo `INSERT OR REPLACE` por `INSERT ... ON CONFLICT DO UPDATE` (posts, comments,
   metrics, pendentes).

### Fase 3 — Serviços de pesquisa e publicação
8. `skills/product_research.py` — paginação oficial do Shopee; `external_id` válido;
   `short_code` único (sem colisão).
9. `skills/copywriter.py` — remover escape inválido (`\u2026` → `…`); nomes sem acento;
   usar `price_format`.
10. `core/engine.py` — `_search` respeita `marketplace`; propaga `external_id`.

### Fase 4 — Publicação e monitoramento
11. `instagram_publisher.py` — aguardar `FINISHED` antes de `media_publish`; fallback Catbox
    explícito; retryrRate limit; logging de para onde enviou.
12. `telegram_publisher.py` — implementar botão inline `Ver oferta` com link.
13. `monitor_full.py` — `ME_EVERY/DM_EVERY` configuráveis; ciclo de 30s com backoff 5min;
    salvamento de estado periódico.

### Fase 5 — Testes e documentação
14. `requirements.txt` — `Pillow`, `PyYAML`, `requests`, `python-telegram-bot` (se usado).
15. `run_tests.py` — runner único inclui todos os testes; testes de contrato/idempotência.
16. `MODO_DE_USO.md` — contrato de operações do agente: `buscar_produtos`,
    `obter_link`, `gerar_post`, `agendar`, `publicar`, `responder_comentario`,
    `relatorio`, e como o agente deve chamá-las.
17. README, FUNÇOES.MD, PROXIMOS_PASSOS.MD, SETUP-STEP-BY-STEP.md — alinhados ao código.

## 3. Como validar cada fase
- `python -m pytest -q` (e `python run_tests.py`) → verdes em cada mudança.
- `python scripts/check_setup.py` → sem erros de chave obrigatória faltando.
- `python scripts/monitor_full.py --once` + `python scripts/post_monitor.py --once` no modo
  DRY_RUN → sem exceção e sem envio real de mensagem.

## 4. Riscos / pendências
- O .env de produção não foi lido (por segurança); a validação de chaves é feita via
  `check_setup.py`, não expondo valores.
- O banco `afiliadopro.db` pode conter registros `status='publicado'` com `external_post_id`
  consistentes; qualquer correção de schema precisa ser feita em banco de teste primeiro.
- Faltam evidências finais de que os 403s de DM foram corrigidos (número de `vistos` e
  `respondidos` no monitor). Essa é a verificação pós-correção que o plano exige.

## 5. Próximos passos (aguardando sua aprovação)
- Você aprova as fases 0–5 acima.
- Executo as correções (mínimas e reversíveis) em ordem, rodando os testes em cada passo.
- Após a correção, rodo um ciclo DRY_RUN do monitor e conferir: `vistos` crescem,
  `respondidos` crescem, `pendentes` não acumulam.
