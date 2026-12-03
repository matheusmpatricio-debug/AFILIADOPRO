import os, sys

# Neutralizacao: este script publique DEVE ser executado explicitamente com
# --force. Sem essa flag, ele so garante que a configuracao e os requisitos
# estao presentes (dry-run), nao publicando nada.
if "--force" not in sys.argv:
    print("POST DE TESTE DESABILITADO: rode com --force para publicar qualquer post.")
    sys.exit(0)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import SETTINGS
from skills import product_research, art_creator, instagram_publisher

p = product_research.search(marketplace="SHOPEE", limit=1)[0]
print("produto:", p["title"][:60], "| R$", p["price"])
art = art_creator.create_feed(p, dry_run=False, outpath="assets/arts/feed_ig_full.png")
caption = (
    f"{p['title']}\n\n"
    f"R$ {p['price']:.2f} | comissão {p['commission_rate']}\n\n"
    "Comente \"hermes\" que eu te mando o link no direct! \U0001F49C\n\n"
    "Posso receber comissão pelas compras feitas pelos links."
)
res = instagram_publisher.publish_feed(p, caption, art, {})
print("RESULT:", res)
