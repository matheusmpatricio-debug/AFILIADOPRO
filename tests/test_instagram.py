#!/usr/bin/env python3
"""tests/test_instagram.py - publica no Instagram (simulado)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from skills import instagram_publisher


def main():
    real = "--real" in sys.argv
    dry = not real and os.getenv("DRY_RUN", "true").lower() == "true"
    print(f"[test_instagram] modo: {'DRY_RUN (simulado)' if dry else 'REAL (Graph API)'}")

    product = {"title": "Teste", "short_code": "TESTE", "affiliate_url": "https://tst.link/xyz"}

    if dry:
        feed = instagram_publisher.publish_feed(
            product, "Legenda", "assets/arts/feed_fake.png",
            {"channel": "instagram", "hour": 8},
        )
        print(f"  {feed}")
        print("[DRY_RUN] OK - Instagram simulado")
        return

    required = ("META_ACCESS_TOKEN", "INSTAGRAM_BUSINESS_ID")
    if not all(os.environ.get(k) for k in required):
        print("[ERRO] Meta/Instagram nao configurado. Rode com --real somente com .env completo.")
        sys.exit(1)
    res = instagram_publisher.publish(
        product, "Legenda", "assets/arts/story_fake.png",
        {"channel": "instagram", "hour": 8},
    )
    print(f"[REAL] status={res.get('status')}")
    if res.get("status") == "publicado":
        print("  (publicacao real confirmada pelo Graph API)")
    elif res.get("status") == "erro":
        print(f"  [ERRO] {res.get('error_message')}")


if __name__ == "__main__":
    main()
