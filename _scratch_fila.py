"""Q3: le a fila de posts agendados/produzidos para montar o calendario."""
import sqlite3, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from datetime import datetime, timedelta
c = sqlite3.connect("database/afiliadopro.db")
c.row_factory = sqlite3.Row

print("=== posts por status ===")
for r in c.execute("select status, channel, count(*) n from posts group by 1,2 order by 1,2"):
    print(dict(r))

print("\n=== agendados / erro (fila) ===")
for r in c.execute("""select p.id, pr.title, p.channel, p.scheduled_at, p.status,
                             p.external_post_id, p.error_message
                      from posts p join products pr on pr.id=p.product_id
                      where p.status in ('agendado','erro') order by p.scheduled_at"""):
    d = dict(r)
    print(d["scheduled_at"], "|", d["channel"], "|", d["status"], "|",
          (d["title"] or "")[:45], "| ext:", d["external_post_id"],
          "| err:", (d["error_message"] or "")[:60])

print("\n=== proximos 7 dias: posts publicados por dia ===")
hoje = datetime.now().date()
for i in range(0, 8):
    dia = hoje + timedelta(days=i)
    n = c.execute("""select count(*) from posts
                     where substr(COALESCE(published_at, scheduled_at),1,10)=?""",
                  (dia.isoformat(),)).fetchone()[0]
    print(dia.isoformat(), dia.strftime("%a"), "->", n)

print("\n=== produtos aprovados com imagem e link (ticket 30-120) ===")
for r in c.execute("""select id, title, price, rating, affiliate_url, product_url
                      from products
                      where live_status='ativo' and price between 25 and 125
                        and coalesce(affiliate_url,'')<>''
                      order by price limit 30"""):
    d = dict(r)
    print(d["id"], "|", d["price"], "|", d["rating"], "|",
          (d["title"] or "")[:52], "|", (d["product_url"] or "")[-24:])
