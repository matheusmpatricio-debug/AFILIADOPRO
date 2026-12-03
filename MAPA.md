# MAPA — AfiliadoPro

Mapa de publicações e estado operacional do AfiliadoPro.

## Publicações recentes (1–2 produtos por rodada)

| Produto | Canal | Status | Horário (BR) | Post ID | External ID |
|---|---|---|---|---|---|
| 1 — Fone TWS Bluetooth (MLB57856554) | Feed IG | ✅ Publicado | 2026-11-25 22:14 | 45272 | 18154999387514734 |
| 1 — Fone TWS Bluetooth (MLB57856554) | Story IG | ✅ Publicado | 2026-11-25 22:15 | 140904643264581 | 18131768161850517 |
| 1 — Fone TWS Bluetooth (MLB57856554) | Telegram | ✅ Publicado | 2026-11-25 22:15 | 125225499668920 | 72 |
| 5 — Smartphone Moto G86 5G (MLB57856553) | Feed IG | ✅ Publicado | 2026-11-25 22:15 | 45274 | 18185511970428936 |
| 5 — Smartphone Moto G86 5G (MLB57856553) | Story IG | ✅ Publicado | 2026-11-25 22:15 | 100683710710471 | 17947012602369843 |
| 5 — Smartphone Moto G86 5G (MLB57856553) | Telegram | ✅ Publicado | 2026-11-25 22:15 | 202130146656857 | 74 |
| Story promocional @t.me/tech_promos_br | Story IG | ✅ Publicado | 2026-11-25 22:15 | 213803100206395 | 18361553983169398 |

Relatório completo: `docs/campanha_20261125.md`.

## Pendências críticas

- `affiliate_url` dos produtos ML são placeholders (`?tag=default_tag` e
  `mltify.exemplo.com`): precisam de link real antes de novas campanhas ML.
- API do ML respondeu 403: preço/imagem oficial não revalidados.
- Duplicatas de 25/11: Telegram 71/73 apagados; 2 stories IG expiram em 24 h.
  Lock `run_campanha.lock` adicionado em `scripts/campanha_publicar.py`.

## Limites de publicação (config/settings.yaml)

| Canal | Limite |
|---|---|
| Instagram Feed | 6 posts/dia |
| Instagram Stories | 10 posts/dia |
| Telegram | 12 produtos/dia |

## Fluxo

1. `core/dispatcher` — publica a fila (`--now` ou `--due`).
2. `skills/instagram_publisher` — Graph API (feed + story).
3. `skills/telegram_publisher` — Bot API.
4. `core/database_manager` — estado no SQLite (anti-duplicata, idempotência).
