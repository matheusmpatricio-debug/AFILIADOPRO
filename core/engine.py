"""engine.py - orquestrador do fluxo completo do AfiliadoPro.

Ciclo: pesquisar (Shopee por config) -> pontuar -> link oficial -> arte ->
copy -> agendar -> publicar. DRY_RUN nunca publica nada.
"""
import random
from datetime import datetime

from core.database_manager import DatabaseManager
from config import SETTINGS, get_setting
from skills import (product_research, product_scoring, affiliate_links,
                    copywriter, art_creator, telegram_publisher)


class AfiliadoPro:
    def __init__(self, dry_run=None, db=None):
        self.dry_run = dry_run if dry_run is not None else SETTINGS["defaults"]["dry_run"]
        self.db = db or DatabaseManager()
        self.log("INFO", "Engine", f"Iniciando com modo {'DRY_RUN' if self.dry_run else 'REAL'}")

    def log(self, level, module, message):
        self.db.log(level, module, message)
        print(f"[{level}] {module}: {message}")

    # ---------- ciclo principal ----------
    def run_cycle(self):
        self.log("INFO", "Engine", "1. Pesquisa de produtos")
        raw = self._search()
        self.log("INFO", "Engine", f"   {len(raw)} produtos encontrados")

        self.log("INFO", "Engine", "2. Scoring")
        scored = product_scoring.score_all([dict(p) for p in raw], SETTINGS)
        approved = product_scoring.approved(scored, SETTINGS)
        self.log("INFO", "Engine", f"   {len(approved)} produtos aprovados")

        candidatos = self._candidatos(approved)
        self.log("INFO", "Engine",
                 f"   {len(candidatos)} candidatos após mix de preço e anti-repetição")
        if not candidatos:
            self.log("INFO", "Engine", "   Nenhum candidato disponível para hoje.")
            return {"cycle": "ok", "products": len(raw), "approved": len(approved),
                    "published": 0, "erro": "sem candidato disponível"}

        # criterio do ciclo: acessiveis primeiro (ate N caros no fim), cada
        # grupo por score. Ver product_scoring.rank_for_cycle.
        product = candidatos[0]
        self.log("INFO", "Engine",
                 f"   Produto escolhido: {product['title'][:50]}... (score {product['score']:.0f})")

        self.log("INFO", "Engine", "3. Link de afiliado")
        product = affiliate_links.get_link(product)
        if not product.get("affiliate_url"):
            self.log("ERROR", "Engine", "   Sem link oficial de afiliado; produto descartado.")
            return {"cycle": "ok", "products": len(raw), "approved": len(approved),
                    "published": 0, "erro": "sem link de afiliado"}
        self.db.upsert_product(product)
        product["id"] = self.db.get_product_id(product["marketplace"], product["external_id"])

        if self.db.has_post_on_date(product["id"]):
            self.log("INFO", "Engine",
                     "   Produto já postado hoje; ciclo encerrado sem duplicar.")
            return {"cycle": "ok", "products": len(raw), "approved": len(approved),
                    "published": 0, "erro": "produto já postado hoje"}

        self.log("INFO", "Engine", "4. Arte")
        try:
            feed_art = art_creator.create_feed(
                product, self.dry_run,
                outpath="assets/arts/feed_%s.png" % product["short_code"],
            )
            story_art = art_creator.create_story(
                product, self.dry_run,
                outpath="assets/arts/story_%s.png" % product["short_code"],
            )
        except art_creator.ArtError as e:
            self.log("ERROR", "Engine", f"   Sem arte (imagem indisponível): {e}")
            return {"cycle": "ok", "products": len(raw), "approved": len(approved),
                    "published": 0, "erro": f"arte: {e}"}
        self.log("INFO", "Engine", f"   Feed -> {feed_art}; Story -> {story_art}")

        self.log("INFO", "Engine", "5. Copywriting")
        copy = copywriter.generate(product)
        self.log("INFO", "Engine", f"   CTA: {copy['cta']}")

        self.log("INFO", "Engine", "6. Agendamento")
        slot = self._pick_slot()

        self.log("INFO", "Engine", "7. Publicacao")
        channel = "instagram" if SETTINGS["channels"]["instagram"]["enabled"] else "telegram"
        post = self._publish(product, copy, feed_art, channel, slot)
        self.db.save_post(post)

        self.log("INFO", "Engine", "8. Comentario simulado (para validar o responder)")
        self._simulate_comment(post, product)

        return {"cycle": "ok", "product": product["title"], "post_id": post.get("id"),
                "channel": channel, "status": post.get("status")}

    # ---------- passos internos ----------
    def _candidatos(self, approved):
        """Candidatos do ciclo: sem repetição recente e com mix de preço.

        - remove ofertas já postadas nos últimos `filters.anti_repetition_days`;
        - reordena por preço (acessíveis primeiro), limitando os "caros"
          (`price > filters.expensive_threshold`) a
          `filters.max_expensive_per_cycle` por ciclo.
        """
        dias = get_setting(SETTINGS, "filters.anti_repetition_days",
                           get_setting(SETTINGS, "defaults.anti_repetition_days", 15))
        try:
            dias = int(dias)
        except (TypeError, ValueError):
            dias = 15
        recentes = self.db.recently_posted_offers(dias)
        if recentes:
            self.log("INFO", "Engine",
                     f"   {len(recentes)} oferta(s) ignorada(s) por repetição recente")
        pool = [p for p in approved
                if (p.get("marketplace"), p.get("external_id")) not in recentes]
        return product_scoring.rank_for_cycle(pool, SETTINGS)

    def _search(self):
        """Busca o marketplace configurado (padrao Shopee, a fonte real)."""
        mk = get_setting(SETTINGS, "defaults.search_marketplace", "SHOPEE")
        return product_research.search(marketplace=mk)

    def _pick_slot(self):
        channel = "instagram" if SETTINGS["channels"]["instagram"]["enabled"] else "telegram"
        hours = SETTINGS["channels"][channel]["hours"]
        return {"channel": channel, "weekday": datetime.now().weekday(), "hour": random.choice(hours)}

    def _publish(self, product, copy, feed_art, channel, slot):
        now = datetime.now()
        scheduled = now.replace(hour=int(slot["hour"]), minute=0, second=0, microsecond=0)
        caption = copy["caption"]
        if self.dry_run:
            self.log("INFO", "Engine", f"   [DRY_RUN] Nao publicou. Legenda: {caption[:60]}...")
            return {
                "id": affiliate_links.make_post_id(product, channel),
                "product_id": product["id"],
                "channel": channel,
                "caption": caption,
                "media_path": feed_art,
                "scheduled_at": scheduled.isoformat(),
                "published_at": None,
                "external_post_id": None,
                "status": "agendado",
                "error_message": None,
            }

        # CASO REAL: usa a API do canal (Telegram/Instagram)
        try:
            if channel == "instagram":
                from skills import instagram_publisher
                post = instagram_publisher.publish(
                    product, copy["caption"], feed_art, slot,
                    alt_text=copy.get("alt_text"))
            else:
                from skills import telegram_publisher
                post = telegram_publisher.publish(product, copy["caption"], feed_art, slot)
            post["channel"] = channel
            post.setdefault("product_id", product["id"])
            post.setdefault("caption", caption)
            post.setdefault("media_path", feed_art)
            post.setdefault("scheduled_at", scheduled.isoformat())
            if post.get("status") == "publicado":
                post.setdefault("published_at", now.isoformat())
            # o id externo (message_id do Telegram / id da midia no Instagram)
            # vai em external_post_id; o id do post no banco e determinístico
            post["external_post_id"] = (post.get("external_post_id")
                                        or post.get("message_id")
                                        or post.get("id"))
            post["id"] = affiliate_links.make_post_id(product, channel)
            post.pop("message_id", None)
            self.log("INFO", "Engine", f"   Publicou no {channel} (id {post.get('id')})")
            return post
        except Exception as e:
            self.log("ERROR", "Engine", f"   Erro ao publicar: {e}")
            return {"id": None, "product_id": product["id"], "channel": channel,
                    "status": "erro", "error_message": str(e)}

    def _simulate_comment(self, post, product):
        """Simula um comentario no padrão 'QUERO' para testar o responder."""
        if self.dry_run:
            # constrói um comentario de exemplo e salva
            from skills import comment_responder
            sample = {"post_id": post["id"], "username": "comprador_teste",
                      "user_id": "12345", "text": "Quero esse produto!",
                      "keyword_detected": "QUERO", "replied": 0, "dm_sent": 0}
            comment_responder.handle(sample, product, self.dry_run)
            if sample.get("alert"):
                self.log("WARNING", "Engine",
                         f"Comentário sem link oficial: {sample['alert']} "
                         f"(produto {product.get('short_code') or product.get('external_id')})")
            self.db.save_comment(sample)
            self.log("INFO", "Engine", "   Comentario simulado registrado (teste do responder)")


if __name__ == "__main__":
    agent = AfiliadoPro(dry_run=SETTINGS["defaults"]["dry_run"])
    res = agent.run_cycle()
    agent.db.close()
    print("\nRESUMO:", res)
