#!/usr/bin/env python3
"""tests/test_shopee.py - simula geração de link de afiliado no Shopee."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.constants import MOCK_PRODUCTS
from skills import affiliate_links, product_research


def main():
    real = "--real" in sys.argv
    if real:
        _env_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "config", ".env",
        )
        with open(_env_path, "r", encoding="utf-8") as _f:
            for _line in _f:
                _line = _line.strip()
                if _line.startswith("SHOPEE_APP_ID="):
                    os.environ["SHOPEE_APP_ID"] = _line.split("=", 1)[1]
                if _line.startswith("SHOPEE_SECRET="):
                    os.environ["SHOPEE_SECRET"] = _line.split("=", 1)[1]
    dry = not real and os.getenv("DRY_RUN", "true").lower() == "true"
    print(f"[test_shopee] modo: {'DRY_RUN (simulado)' if dry else 'REAL (API do Shopee)'}")

    if dry:
        for p in MOCK_PRODUCTS[:2]:
            print(f"  - {p['title']} (simulado, rating {p['rating']})")
        print("  (modo DRY_RUN: nao chamou a API)")
        return

    required = ("SHOPEE_APP_ID", "SHOPEE_SECRET")
    if not all(os.environ.get(k) for k in required):
        print("[ERRO] Shopee nao configurado. Rode com --real somente com .env completo.")
        sys.exit(1)
    results = product_research.search(marketplace="SHOPEE")
    print(f"[REAL] {len(results)} oferta(s) retornada(s) pela Open API do Shopee")
    for r in results[:5]:
        print(f"  - R$ {r.get('price')} | comissao {r.get('commission_rate')} "
              f"({r.get('commission')}) | {r.get('affiliate_url')}")


if __name__ == "__main__":
    main()
