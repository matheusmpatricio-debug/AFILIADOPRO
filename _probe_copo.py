# -*- coding: utf-8 -*-
import os, sys, sqlite3, json
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import config
config.load_env()
from skills.affiliate_links import make_post_id

p = {"marketplace": "SHOPEE", "external_id": "315997535_58257922705"}
for canal in ("instagram", "instagram_story", "telegram"):
    print("ID", canal, "=", make_post_id(p, canal))

DB = os.path.join(ROOT, "database", "afiliadopro.db")
c = sqlite3.connect(DB)
c.row_factory = sqlite3.Row
prod = c.execute("SELECT id,external_id,title,price,rating,affiliate_url,created_at,updated_at "
                 "FROM products WHERE external_id=?", (p["external_id"],)).fetchall()
print("PROD linhas:", [dict(x) for x in prod])
for canal in ("instagram", "instagram_story", "telegram"):
    pid = make_post_id(p, canal)
    row = c.execute("SELECT id,product_id,channel,status,external_post_id,published_at,"
                    "scheduled_at,error_message,substr(caption,1,120) cap FROM posts WHERE id=?", (pid,)).fetchone()
    print("POST", canal, dict(row) if row else None)
print("--- todos posts product do copo ---")
for r in c.execute("SELECT id,channel,status,external_post_id,published_at FROM posts "
                   "WHERE product_id IN (SELECT id FROM products WHERE external_id=?)",
                   (p["external_id"],)):
    print(" ", dict(r))
print("--- contagem hoje por canal ---")
for r in c.execute("SELECT channel,status,COUNT(*) n FROM posts "
                   "WHERE date(published_at)=date('now','localtime') GROUP BY channel,status"):
    print(" ", dict(r))
c.close()
