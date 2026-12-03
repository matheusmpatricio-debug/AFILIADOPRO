# -*- coding: utf-8 -*-
"""Verificacao final: contadores do dia + link da midia nova + comentarios dela."""
import os, sys, sqlite3, datetime
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import config
config.load_env()
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from skills import instagram_interactions as igi
import monitor_full

DB = os.path.join(ROOT, "database", "afiliadopro.db")
c = sqlite3.connect(DB)
c.row_factory = sqlite3.Row
print("=== CONTADORES DE HOJE ===")
for r in c.execute(
    "SELECT channel, COUNT(*) n FROM posts "
    "WHERE date(published_at)=date('now','localtime') AND status='publicado' "
    "GROUP BY channel ORDER BY channel"):
    print("  ", r["channel"], r["n"])
print("=== POSTS DO 6o PRODUTO ===")
for r in c.execute(
    "SELECT p.channel,p.status,p.external_post_id,p.published_at,"
    "pr.affiliate_url FROM posts p JOIN products pr ON pr.id=p.product_id "
    "WHERE pr.external_id=? ORDER BY p.channel", ("1386775107_46555441248",)):
    print("  ", r["channel"], "|", r["status"], "| ext", r["external_post_id"],
          "|", (r["published_at"] or "")[:19], "| link", r["affiliate_url"])
c.close()

FEED = "18356034928282196"
STORY = "18345976912279983"
print("=== LINK RESOLVIDO PELO MONITOR (via banco) ===")
for label, mid in (("feed", FEED), ("story", STORY)):
    print("  ", label, mid, "->", monitor_full.link_do_post(mid))
try:
    cs = igi.get_comments(FEED)
    print("=== COMENTARIOS NA MIDIA NOVA ===", len(cs))
    for x in cs[:10]:
        print("  ", x.get("id"), "|", (x.get("text") or "")[:80])
except Exception as e:
    print("=== COMENTARIOS: erro:", e)
