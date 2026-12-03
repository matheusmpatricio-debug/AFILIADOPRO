#!/usr/bin/env python3
"""tests/test_ml.py - simula a busca no Mercado Livre (DRY_RUN)."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from skills import product_research
from config import SETTINGS


def main():
    real = "--real" in sys.argv
    dry = not real and os.getenv("DRY_RUN", "true").lower() == "true"
    print(f"[test_ml] modo: {'DRY_RUN (simulado)' if dry else 'REAL (API do Mercado Livre)'}")

    if dry:
        products = product_research.search(marketplace="ML", limit=5)
        aprovados = [p for p in products if p["rating"] >= SETTINGS["filter"]["min_rating"]]
        for p in aprovados:
            print(f"  - {p['title'][:40]}... R$ {p['price']} | ⭐{p['rating']} | {p['reviews_count']} avaliações")
        print(f"[DRY_RUN] OK - busca simulada concluida")
        return

    required = ("ML_APP_ID", "ML_CLIENT_SECRET", "ML_ACCESS_TOKEN")
    if not all(os.environ.get(k) for k in required):
        print("[ERRO] ML nao configurado. Rode com --real somente com .env completo.")
        sys.exit(1)
    results = product_research.search(marketplace="ML")
    print(f"[REAL] {len(results)} produto(s) retornado(s) pela API do Mercado Livre")
    for r in results[:3]:
        print(f"  - {r.get('title')} ({r.get('price')})")


if __name__ == "__main__":
    main()
