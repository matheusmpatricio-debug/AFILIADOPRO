#!/usr/bin/env python3
"""check_setup.py - verifica quais variaveis de API estao preenchidas no .env.

Uso:
    python scripts/check_setup.py

Mostra, por variavel, se esta preenchida (OK) ou vazia (VAZIO).
Saida 0 apenas se todas estiverem preenchidas.
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(BASE_DIR, "config", ".env")

if not os.path.exists(ENV_PATH):
    print(f"[ERRO] {ENV_PATH} nao existe. Execute: cp config/.env.example .env")
    sys.exit(1)

# (variavel, categoria) - ordem de exibicao
REQUIRED = [
    ("DRY_RUN", "Modo"),
    ("LOG_LEVEL", "Modo"),
    ("APPROVAL_MODE", "Aprovacao"),
    ("APPROVAL_EXPIRY_MINUTES", "Aprovacao"),
    ("ML_APP_ID", "Mercado Livre"),
    ("ML_CLIENT_SECRET", "Mercado Livre"),
    ("ML_ACCESS_TOKEN", "Mercado Livre"),
    ("ML_AFFILIATE_TAG", "Mercado Livre"),
    ("SHOPEE_APP_ID", "Shopee"),
    ("SHOPEE_SECRET", "Shopee"),
    ("TELEGRAM_BOT_TOKEN", "Telegram"),
    ("TELEGRAM_CHANNEL_ID", "Telegram"),
    ("TELEGRAM_ADMIN_CHAT_ID", "Telegram"),
    ("TELEGRAM_CHANNEL_INVITE_URL", "Telegram (stories)"),
    ("TELEGRAM_CHANNEL_USERNAME", "Telegram (stories)"),
    ("CHANNEL_PROMO_ENABLED", "Telegram (stories)"),
    ("META_APP_ID", "Meta/Instagram"),
    ("META_APP_SECRET", "Meta/Instagram"),
    ("META_ACCESS_TOKEN", "Meta/Instagram"),
    ("META_VERIFY_TOKEN", "Meta/Instagram"),
    ("INSTAGRAM_BUSINESS_ID", "Meta/Instagram"),
    ("WHATSAPP_ENABLED", "WhatsApp"),
    ("WHATSAPP_TOKEN", "WhatsApp"),
    ("WHATSAPP_PHONE_ID", "WhatsApp"),
    ("LLM_API_KEY", "Infraestrutura"),
]

def _load_env(path=ENV_PATH):
    """Carrega as variaveis de um .env (sem usar environ)."""
    vals = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


ENV_VALS = _load_env()

print("AfiliadoPro - verificacao de variaveis de configuracao")
print("=" * 60)
missing = []
for key, section in REQUIRED:
    val = ENV_VALS.get(key, "").strip()
    ok = bool(val)
    if not ok:
        missing.append(key)
    print(f"  [{'OK  ' if ok else 'VAZIO'}] {key:<34} ({section})")

print("-" * 60)
if missing:
    print(f"FALTAM {len(missing)} variavel(ns): {', '.join(missing)}")
    print("\nPreencha config/.env e tente novamente.")
    sys.exit(1)

print("TODAS AS VARIAVEIS PREENCHIDAS")
sys.exit(0)
