# -*- coding: utf-8 -*-
"""Pre-flight seguro: so booleanos/contagens, nenhum segredo impresso."""
import os, sys, sqlite3, datetime
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import config
config.load_env()

def flag(k):
    return os.environ.get(k, "(unset)").lower()

print("DRY_RUN       =", flag("DRY_RUN"))
print("APPROVAL_MODE =", flag("APPROVAL_MODE"))
for k in ("TELEGRAM_CHANNEL_USERNAME", "TELEGRAM_CHANNEL_ID",
          "INSTAGRAM_BUSINESS_ID", "FACEBOOK_PAGE_ID"):
    print(k, "=", os.environ.get(k, "(unset)"))
for k in ("META_ACCESS_TOKEN", "TELEGRAM_BOT_TOKEN",
          "SHOPEE_APP_ID", "SHOPEE_SECRET"):
    v = os.environ.get(k, "")
    print(k, "presente=", bool(v), "len=", len(v))

DB = os.path.join(ROOT, "database", "afiliadopro.db")
print("DB existe =", os.path.exists(DB), DB)
if os.path.exists(DB):
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    hoje = datetime.date.today().isoformat()
    print("HOJE =", hoje)
    rows = c.execute(
        "SELECT channel, status, COUNT(*) n FROM posts "
        "WHERE date(published_at)>=? GROUP BY channel,status", (hoje,)).fetchall()
    print("posts hoje por canal/status:", [dict(r) for r in rows])
    pub = c.execute(
        "SELECT id,channel,product_id,external_post_id,published_at,status "
        "FROM posts WHERE date(published_at)>=? ORDER BY published_at", (hoje,)).fetchall()
    for r in pub:
        print("  ", r["channel"], "|", r["status"],
              "| ext=", (r["external_post_id"] or "")[:45],
              "|", r["published_at"], "|", str(r["id"])[:55])
    print("total publicados hoje =", c.execute(
        "SELECT COUNT(*) FROM posts WHERE date(published_at)>=? "
        "AND status='publicado'", (hoje,)).fetchone()[0])
    prods = c.execute(
        "SELECT external_id,title,price,rating,affiliate_url "
        "FROM products ORDER BY created_at DESC LIMIT 14").fetchall()
    for r in prods:
        print("  PROD", r["external_id"], "|", (r["title"] or "")[:45],
              "| R$", r["price"], "| nota", r["rating"],
              "| link", (r["affiliate_url"] or "")[:38])
    c.close()
for lf in ("run.lock", "run_campanha_20261126.lock"):
    p = os.path.join(ROOT, lf)
    print("LOCK", lf, "existe=", os.path.exists(p))
