"""Q1: metrics por post (reach/saves/shares) para posts recentes + categoria."""
import os, sys, json, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
config.load_env()

API = "https://graph.facebook.com/v27.0"
TOKEN = os.getenv("META_ACCESS_TOKEN", "")
IG = os.getenv("INSTAGRAM_BUSINESS_ID", "")

def get(path, params=None):
    p = dict(params or {}); p["access_token"] = TOKEN
    url = f"{API}{path}?{urllib.parse.urlencode(p)}"
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return {"ok": True, "data": json.loads(r.read().decode())}
    except Exception as e:
        body = ""
        if hasattr(e, "read"):
            try: body = e.read().decode()[:250]
            except Exception: pass
        return {"ok": False, "erro": str(e), "body": body}

print("--- media list resumo ---")
m = get(f"/{IG}/media", {"fields": "id,media_type,like_count,comments_count,timestamp"})
rows = m.get("data", {}).get("data", []) if m.get("ok") else []
for r in rows[:20]:
    print(r["timestamp"][:16], r["media_type"], "likes", r.get("like_count"),
          "com", r.get("comments_count"), r["id"])
print("total midias listadas:", len(rows))

print("--- insights por post (primeiros 8) ---")
for r in rows[:8]:
    ins = get(f"/{r['id']}/insights",
              {"metric": "reach,likes,comments,saved,shares,total_interactions"})
    d = ins.get("data", {}).get("data", []) if ins.get("ok") else ins.get("body", "")
    vals = {x["name"]: x.get("values", [{}])[0].get("value") for x in d} if isinstance(d, list) else d
    print(r["timestamp"][:16], vals)

print("--- page categoria / sobre ---")
page = os.getenv("FACEBOOK_PAGE_ID", "")
print(json.dumps(get(f"/{page}", {"fields": "name,category,link,fan_count"}), ensure_ascii=False))
