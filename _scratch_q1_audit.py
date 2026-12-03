"""Auditoria Q1: estado da conta IG, bio, categoria, seguidores e insights de horario."""
import os
import sys
import json
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
config.load_env()

API = "https://graph.facebook.com/v27.0"
TOKEN = os.getenv("META_ACCESS_TOKEN", "")
IG = os.getenv("INSTAGRAM_BUSINESS_ID", "")


def get(path, params=None):
    p = dict(params or {})
    p["access_token"] = TOKEN
    url = f"{API}{path}?{urllib.parse.urlencode(p)}"
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return {"ok": True, "data": json.loads(r.read().decode())}
    except Exception as e:
        body = ""
        if hasattr(e, "read"):
            try:
                body = e.read().decode()[:300]
            except Exception:
                pass
        return {"ok": False, "erro": str(e), "body": body}


def main():
    print("IG:", IG)
    print("--- conta (campos validos) ---")
    campos = ("id,username,name,biography,followers_count,follows_count,"
              "media_count,website,profile_picture_url")
    print(json.dumps(get(f"/{IG}", {"fields": campos}), ensure_ascii=False, indent=2))

    print("--- midias (recentes) + reach/impressions/saves ---")
    m = get(f"/{IG}/media", {"fields": "id,caption,media_type,like_count,"
                                    "comments_count,timestamp,permalink"})
    print(json.dumps(m, ensure_ascii=False)[:2500])

    print("--- insights por dia (30d): reach + follower_count ---")
    import time
    now = int(time.time())
    ins = get(f"/{IG}/insights", {
        "metric": "reach,follower_count",
        "period": "day", "since": str(now - 30 * 86400), "until": str(now)})
    print(json.dumps(ins, ensure_ascii=False)[:2000])

    print("--- profile_views (total_value, 30d) ---")
    print(json.dumps(get(f"/{IG}/insights", {
        "metric": "profile_views,website_clicks",
        "metric_type": "total_value", "period": "day",
        "since": str(now - 30 * 86400), "until": str(now)}),
        ensure_ascii=False)[:1500])

    print("--- audiencia online (pico de horario) ---")
    print(json.dumps(get(f"/{IG}/insights",
                         {"metric": "online_followers", "period": "lifetime"}),
                     ensure_ascii=False)[:1500])


if __name__ == "__main__":
    main()
