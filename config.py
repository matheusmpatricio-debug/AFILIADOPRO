"""config.py - carregamento de configuração, variáveis de ambiente e defaults."""
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config", "settings.yaml")
ENV_EXAMPLE_PATH = os.path.join(BASE_DIR, "config", ".env.example")
ENV_PATH = os.path.join(BASE_DIR, "config", ".env")

DEFAULTS = {
    "defaults": {
        "dry_run": True,
        "log_level": "INFO",
        "timezone": "America/Sao_Paulo",
        "language": "pt-BR",
        "min_message_interval_minutes": 30,
        # Instagram FEED por dia (stories tem limite proprio em channels).
        "max_posts_per_day": 6,
        "anti_repetition_days": 15,
        "search_marketplace": "SHOPEE",
    },
    "scoring": {"weights": {"rating": 25, "reviews": 15, "sales": 15, "seller": 20, "price": 15, "shipping": 5, "commission": 5},
                "approval_threshold": 40,
                "max_products_per_cycle": 15,
                "min_products_per_cycle": 8},
    "channels": {"telegram": {"enabled": True, "hours": [8, 12, 18.5, 21], "max_products_per_day": 12},
                 "whatsapp": {"enabled": False, "hours": [8, 12, 18.5, 21]},
                 "instagram": {"enabled": True, "max_age_days": 7,
                               "max_posts_per_day": 6, "max_stories_per_day": 10,
                               "hours": [7, 8, 9, 12, 13, 14, 19, 20, 21, 22]},
                 "instagram_story": {"enabled": True, "max_stories_per_day": 10,
                                     "hours": [9, 20]}},
    "filter": {"min_rating": 4.5, "min_reviews_to_pass": 20,
               "min_seller_reputation_ml": "Gold",
               "max_price": 8000, "expensive_threshold": 1500,
               "max_expensive_per_cycle": 2,
               "anti_repetition_days": 15,
               "prohibited_categories": [
                   "armas", "medicamentos",
                   "suplementos_com_promessa_milagrosa", "conteudo_adulto"]},
    "links": {"shorten_enabled": False, "tracking": True},
    "reports": {"daily_hours": [7, 15, 23],
                "weekly_day": 0, "weekly_hour": 8,
                "monthly_day": 1, "monthly_hour": 8,
                "channels": {"telegram": True, "email": False}},
    # Politica Q2 de legenda: hook de palavras-chave + 3-5 hashtags de nicho
    # por pilar (settings.yaml pode sobrescrever a tabela).
    "copy": {"cta": "COMENTE 'QUERO' que eu te envio o link no direct",
             "approved_keyword": "QUERO",
             "hashtags": 5,
             "hashtags_por_pilar": {
                 "tecnologia": ["#achadinhostech", "#ofertasdetecnologia",
                                "#gadgetshoje", "#tecnologiabarata",
                                "#achadinhoshopee"],
                 "casa": ["#achadinhosdecasa", "#ofertasdecozinha",
                          "#casaeutilidades", "#achadinhoshopee",
                          "#organizacao"],
                 "geral": ["#achadinhoshopee", "#ofertasdodia",
                           "#comprasbaratas", "#presentebarato",
                           "#achadinhos"]}},
}

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False


def load_env(path=None):
    """Carrega variaveis de .env (se existir) para o environ."""
    if path is None:
        path = ENV_PATH if os.path.exists(ENV_PATH) else ENV_EXAMPLE_PATH
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and not os.environ.get(key):
                os.environ[key] = val


def check_required_keys():
    """Checa quais chaves de API estao no .env.

    Retorna {modulo: [chaves_faltando]} apenas para modulos com falta.
    """
    required = {
        "mercado_livre": ("ML_APP_ID", "ML_CLIENT_SECRET", "ML_ACCESS_TOKEN", "ML_AFFILIATE_TAG"),
        "shopee": ("SHOPEE_APP_ID", "SHOPEE_SECRET"),
        "telegram": ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHANNEL_ID", "TELEGRAM_ADMIN_CHAT_ID"),
        "instagram": ("META_ACCESS_TOKEN", "INSTAGRAM_BUSINESS_ID"),
    }
    missing = {}
    for mod, keys in required.items():
        miss = [k for k in keys if not os.environ.get(k)]
        if miss:
            missing[mod] = miss
    return missing


def load_settings(path=CONFIG_PATH):
    """Carrega settings.yaml. Retorna um dicionario com defaults preenchidos.

    O merge e recursivo: listas e sub-dicionarios do yaml substituem/acrescentam
    sobre os defaults, sem perder chaves que o yaml nao define.
    """
    cfg = {}
    if os.path.exists(path) and HAS_YAML:
        try:
            with open(path, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f) or {}
        except Exception as e:
            print(f"AVISO: nao foi possivel carregar settings.yaml ({e}). Usando defaults.", file=sys.stderr)
    return deep_merge(DEFAULTS, cfg)


def deep_merge(base, override):
    """Merge recursivo: `override` vence, mas chaves ausentes mantem o default."""
    out = dict(base or {})
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        elif isinstance(v, list) and isinstance(out.get(k), list):
            # listas de horas/ids: a do yaml substitui a default
            out[k] = v
        else:
            out[k] = v
    return out


def get_setting(settings, dotted, default=None):
    """Acelera `settings.filter.min_rating` via string 'filter.min_rating'."""
    cur = settings
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur


# Carrega os defaults agora
load_env()
SETTINGS = load_settings()

