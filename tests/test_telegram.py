#!/usr/bin/env python3
"""tests/test_telegram.py - publica no Telegram (simulado)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# carrega o .env (expõe TELEGRAM_BOT_TOKEN, TELEGRAM_CHANNEL_ID etc.)
from config import SETTINGS
from skills import telegram_publisher


def main():
    real = "--real" in sys.argv
    if real:
        # carrega as credenciais do .env para rodar o teste real
        _env_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "config", ".env",
        )
        with open(_env_path, "r", encoding="utf-8") as _f:
            for _line in _f:
                _line = _line.strip()
                if _line.startswith("TELEGRAM_BOT_TOKEN="):
                    os.environ["TELEGRAM_BOT_TOKEN"] = _line.split("=", 1)[1]
                if _line.startswith("TELEGRAM_CHANNEL_ID="):
                    os.environ["TELEGRAM_CHANNEL_ID"] = _line.split("=", 1)[1]
    real = "--real" in sys.argv
    if real:
        os.environ["DRY_RUN"] = "false"
    dry = not real and os.getenv("DRY_RUN", "true").lower() == "true"
    print(f"[test_telegram] modo: {'DRY_RUN (simulado)' if dry else 'REAL (Bot API)'}")

    if dry:
        product = {
            "title": "Teste",
            "short_code": "TESTE",
            "affiliate_url": "https://tst.link/xyz",
        }
        result = telegram_publisher.publish(
            product,
            caption="Legenda de teste",
            media_path="assets/arts/demo_feed.png",
            slot={"channel": "telegram", "hour": 8, "weekday": 0},
        )
        print(f"[DRY_RUN] Telegram: {result}")
        print("[DRY_RUN] OK - publicacao Telegram simulada")
        return

    required = ("TELEGRAM_BOT_TOKEN",)
    if not os.environ.get("TELEGRAM_BOT_TOKEN"):
        print("[ERRO] TELEGRAM_BOT_TOKEN nao configurado. Rode com --real somente com .env completo.")
        sys.exit(1)
    product = {
        "title": "Teste",
        "short_code": "TESTE",
        "affiliate_url": "https://tst.link/xyz",
    }
    result = telegram_publisher.publish(
        product,
        caption="Legenda de teste",
        media_path="assets/arts/demo_feed.png",
        slot={"channel": "telegram", "hour": 8, "weekday": 0},
    )
    print(f"[REAL] status={result.get('status')}")
    if result.get("status") == "publicado":
        print("  (publicacao real confirmada pelo Bot API)")
    elif result.get("status") == "erro":
        print(f"  [ERRO] {result.get('error_message')}")


if __name__ == "__main__":
    main()
