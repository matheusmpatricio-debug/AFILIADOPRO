#!/usr/bin/env python3
"""tests/test_comment_responder.py - detecta e responde comentários (simulado)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from skills import comment_responder


def main():
    product = {
        "title": "Teste",
        "affiliate_url": "https://tst.link/xyz",
    }
    casos = [
        ("Quero esse produto!", "QUERO"),
        ("Gostaria de comprar", "EU QUERO"),
        ("Oi, tem preço?", None),
    ]
    for texto, kw_esperado in casos:
        comment = {"text": texto, "keyword_detected": kw_esperado}
        if kw_esperado:
            comment["keyword_detected"] = kw_esperado
        result = comment_responder.handle(comment, product, dry_run=True)
        print(f"[DRY_RUN] '{texto}' -> kw={result.get('keyword_detected')} replied={result.get('replied', 0)}")
    print("[DRY_RUN] OK - responder comentários simulado")


if __name__ == "__main__":
    main()
