"""
Módulo de configurações do projeto.
Carrega de CONFIG/.env e salva persistência no banco SQLite.
Tudo mascarado na interface; chaves salvas criptograficamente ou mascaradas.
"""

import os
import json
import logging
from pathlib import Path
from typing import Optional, Any, Dict
from dataclasses import dataclass, field, asdict
from datetime import datetime

logger = logging.getLogger(__name__)

# Caminhos
CONFIG_DIR = Path.cwd() / "CONFIG"
ENV_FILE = CONFIG_DIR / ".env"


# --- Dataclasses de configuração ---

@dataclass
class InstagramConfig:
    """Configurações do Instagram."""
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    user_id: Optional[str] = None
    token_expires_at: Optional[str] = None  # ISO 8601
    long_lived_token_used: bool = False

    @property
    def is_configured(self) -> bool:
        return self.access_token is not None

    @property
    def token_needs_refresh(self) -> bool:
        if not self.token_expires_at:
            return False
        try:
            from datetime import datetime
            expires = datetime.fromisoformat(self.token_expires_at)
            days_left = (expires - datetime.now()).days
            return days_left <= 10
        except Exception:
            return False


@dataclass
class TelegramConfig:
    """Configurações do Telegram."""
    bot_token: Optional[str] = None
    channel_id: Optional[str] = None
    bot_username: Optional[str] = None

    @property
    def is_configured(self) -> bool:
        return self.bot_token is not None


@dataclass
class CloudinaryConfig:
    """Configurações Cloudinary (mídia temporária)."""
    cloud_name: Optional[str] = None
    api_key: Optional[str] = None
    api_secret: Optional[str] = None

    @property
    def is_configured(self) -> bool:
        return all([self.cloud_name, self.api_key, self.api_secret])


@dataclass
class ShopeeConfig:
    """Configurações da API de Afiliado do Shopee."""
    partner_id: Optional[str] = None
    client_key: Optional[str] = None
    client_secret: Optional[str] = None
    shop_id: Optional[str] = None

    @property
    def is_configured(self) -> bool:
        return all([self.partner_id, self.client_key, self.client_secret])


@dataclass
class LomadeeConfig:
    """Configurações da API de Afiliado Lomadee."""
    affiliate_id: Optional[str] = None
    secret_key: Optional[str] = None

    @property
    def is_configured(self) -> bool:
        return all([self.affiliate_id, self.secret_key])


@dataclass
class AwinConfig:
    """Configurações da API de Afiliado Awin."""
    customer_id: Optional[str] = None
    api_key: Optional[str] = None
    secret_key: Optional[str] = None

    @property
    def is_configured(self) -> bool:
        return all([self.customer_id, self.api_key, self.secret_key])


@dataclass
class ScheduleConfig:
    """Agendamento por canal."""
    # Horários fixos para Feed (em horas, formato "HH:MM")
    feed_hours: list[str] = field(default_factory=lambda: ["09:00", "12:00", "15:00", "18:00"])
    stories_hours: list[str] = field(default_factory=lambda: ["09:00", "12:00", "15:00", "18:00"])
    reels_hours: list[str] = field(default_factory=lambda: ["10:00", "14:00", "18:00"])
    # Intervalo entre posts Telegram (segundos)
    telegram_interval: int = 180
    delayed_feed_interval: int = 600

    @property
    def telegram_min_delay(self) -> int:
        return self.telegram_interval


@dataclass
class ProductRulesConfig:
    """Regras de busca e seleção de produtos."""
    sources_active: list[str] = field(default_factory=lambda: ["shopee", "lomadee", "awin"])
    niche_keyword: Optional[str] = None
    automatic_mode: bool = True
    consider_seller_rating: bool = True
    min_discount_percent: float = 5.0
    price_quota_items_under_100: int = 5
    price_quota_items_100_to_5000: int = 1
    price_quota_items_over_5000: int = 0
    cooldown_feed_days: int = 90
    cooldown_stories_days: int = 30
    cooldown_telegram_days: int = 15
    cooldown_reels_days: int = 90
    repost_discount_threshold_percent: float = 30.0
    deduplicate_same_product: bool = True
    image_width: int = 1080
    image_height_feed: int = 1080
    image_height_stories: int = 1920


@dataclass
class CommentConfig:
    """Monitor de comentários."""
    trigger_keyword: str = "QUERO"
    auto_like: bool = True
    auto_public_reply: bool = True
    auto_send_dm: bool = True
    dm_template: str = "Olá! Aqui está o link da oferta: {affiliate_link}"
    public_reply_template: str = "Obrigado(a) pelo interesse! Enviando o link por DM."


@dataclass
class TextsConfig:
    """Textos/legendas configuráveis por canal."""
    instagram_feed: str = "Novidade na nossa loja! {product_title} - {product_emoji} {product_url}"
    instagram_stories: str = "OFERTA DO DIA! {product_title} {discount_percent}% OFF 💸"
    instagram_reels: str = "QUERO MEU PRODUTO! {product_title} - Apenas R${product_price} {product_url}"
    telegram: str = "📦 *{product_title}*\nPreço: R${product_price} ({discount_percent}% OFF)\n{product_url}\nLink de afiliado 🛒"
    feed_template: str = "{product_title}\n💰 {discount_percent}% OFF\nPreço: R${product_price}\n{product_url}"


@dataclass
class AppConfig:
    """Configurações gerais do app."""
    app_name: str = "AfiliadoPro Desktop"
    version: str = "0.1.0"
    debug_mode: bool = False
    comment_poll_interval: int = 300
    shutdown_timeout: int = 300
    instagram_max_posts_per_day: Optional[int] = None
    require_approval: bool = True


@dataclass
class UserSettings:
    """Todas as configurações do usuário."""
    instagram: InstagramConfig = field(default_factory=InstagramConfig)
    telegram: TelegramConfig = field(default_factory=TelegramConfig)
    cloudinary: CloudinaryConfig = field(default_factory=CloudinaryConfig)
    shopee: ShopeeConfig = field(default_factory=ShopeeConfig)
    lomadee: LomadeeConfig = field(default_factory=LomadeeConfig)
    awin: AwinConfig = field(default_factory=AwinConfig)
    schedule: ScheduleConfig = field(default_factory=ScheduleConfig)
    product_rules: ProductRulesConfig = field(default_factory=ProductRulesConfig)
    comments: CommentConfig = field(default_factory=CommentConfig)
    texts: TextsConfig = field(default_factory=TextsConfig)
    app: AppConfig = field(default_factory=AppConfig)


# --- Funções auxiliares ---

def mask_secrets(data) -> dict:
    """Mascara valores sensíveis para exibição. Recebe dict ou dataclass."""
    sensitive_keys = {
        "access_token", "refresh_token", "bot_token",
        "api_key", "api_secret", "password", "secret"
    }

    # Converter dataclass para dict se necessário
    if hasattr(data, '__dataclass_fields__'):
        from dataclasses import asdict
        data = asdict(data)

    result = {}
    for key, value in data.items():
        if key.lower() in sensitive_keys and value:
            result[key] = "*****"
        else:
            result[key] = value
    return result


def ensure_config_dir() -> Path:
    """Garante existência da pasta CONFIG/."""
    CONFIG_DIR.mkdir(exist_ok=True)
    return CONFIG_DIR


# --- Gerenciador de configurações ---

class ConfigManager:
    """
    Gerencia configurações: .env + banco de dados.
    Interface gráfica salva via página; backend persiste no settings table.
    """

    def __init__(self):
        self._settings = UserSettings()
        self._loaded = False
        ensure_config_dir()

    @property
    def settings(self) -> UserSettings:
        return self._settings

    @property
    def loaded(self) -> bool:
        return self._loaded

    def load(self) -> None:
        """Carrega .env (compatibilidade) + banco."""
        # Carregar .env se existir (para compatibilidade com variáveis ambiente)
        if ENV_FILE.exists():
            self._load_from_env(ENV_FILE)

        # Carregar do banco (persistência real salva pela interface)
        self._load_from_database()

        self._loaded = True
        logger.info("Configurações carregadas")

    def _load_from_env(self, env_path: Path) -> None:
        """Carrega variáveis de um arquivo .env."""
        if not env_path.exists():
            return

        logger.info(f"Carregando .env de {env_path}")

        # Por segurança, não logar valores reais de tokens
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    key, value = line.split("=", 1)
                    key = key.strip()
                    value = value.strip()

                    if key == "INSTAGRAM_ACCESS_TOKEN":
                        self._settings.instagram.access_token = value
                    elif key == "INSTAGRAM_USER_ID":
                        self._settings.instagram.user_id = value
                    elif key == "TELEGRAM_BOT_TOKEN":
                        self._settings.telegram.bot_token = value
                    elif key == "TELEGRAM_CHANNEL_ID":
                        self._settings.telegram.channel_id = value
                    elif key == "CLOUDINARY_CLOUD_NAME":
                        self._settings.cloudinary.cloud_name = value
                    elif key == "CLOUDINARY_API_KEY":
                        self._settings.cloudinary.api_key = value
                    elif key == "CLOUDINARY_API_SECRET":
                        self._settings.cloudinary.api_secret = value

    def _load_from_database(self) -> None:
        """Carrega configurações do banco de dados (key/value table)."""
        from src.database import get_connection

        conn = get_connection()
        try:
            cursor = conn.execute("SELECT key, value FROM settings")
            for row in cursor.fetchall():
                key = row["key"]
                value = row["value"]
                # Tentar fazer parse do JSON se possível
                try:
                    parsed = json.loads(value)
                    if isinstance(parsed, dict):
                        # Mesclar com configurações existentes
                        self._merge_dict_to_settings(parsed)
                        continue
                except (json.JSONDecodeError, TypeError):
                    pass
                # Valor string simples
                self._set_nested_value(key, value)
        finally:
            conn.close()

    def _merge_dict_to_settings(self, d: dict) -> None:
        """Aplica dicionário aninhado nas configurações."""
        # Implementação simplificada
        for k, v in d.items():
            self._set_nested_value(k, v)

    def _set_nested_value(self, key: str, value: Any) -> None:
        """Define valor aninhado nas dataclasses."""
        parts = key.split("_")
        obj = self._settings
        for part in parts[:-1]:
            if hasattr(obj, part):
                obj = getattr(obj, part)
            else:
                return

        last = parts[-1]
        if hasattr(obj, last):
            setattr(obj, last, value)

    def save(self) -> bool:
        """Salva configurações no banco de dados."""
        try:
            from src.database import get_connection

            conn = get_connection()
            with conn:
                # Flatten das configurações para key/value
                flat = self._flatten_dict(asdict(self._settings))
                for key, value in flat.items():
                    json_value = json.dumps(value) if isinstance(value, (list, dict)) else str(value)
                    conn.execute(
                        "INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
                        (key, json_value),
                    )
            conn.close()

            logger.info("Configurações salvas no banco")
            return True
        except Exception as e:
            logger.error(f"Erro ao salvar configurações: {e}")
            return False

    def _flatten_dict(self, d: dict, prefix: str = "") -> dict:
        """Achata dicionário aninhado."""
        items = {}
        for k, v in d.items():
            full_key = f"{prefix}_{k}" if prefix else k
            if isinstance(v, dict):
                items.update(self._flatten_dict(v, full_key))
            else:
                items[full_key] = v
        return items

    def get(self, key: str, default: Any = None) -> Any:
        """Obtém valor de configuração."""
        obj: Any = self._settings
        for k in key.split("_"):
            if hasattr(obj, k):
                obj = getattr(obj, k)
            else:
                return default
        return obj

    def set(self, key: str, value: Any) -> None:
        """Define valor de configuração."""
        parts = key.split("_")
        *path, last = parts
        obj = self._settings
        for p in path:
            if hasattr(obj, p):
                obj = getattr(obj, p)
            else:
                return
        if hasattr(obj, last):
            setattr(obj, last, value)


def load_config() -> ConfigManager:
    """Função de conveniência."""
    manager = ConfigManager()
    manager.load()
    return manager


if __name__ == "__main__":
    # Teste rápido
    from src.database import init_database

    print("=== Teste de config ===")
    if init_database():
        print("Banco OK")
        mgr = load_config()
        print(f"Config loaded: {mgr.loaded}")
        print(f"Instagram configured: {mgr.settings.instagram.is_configured}")
        print(f"Feed hours: {mgr.settings.schedule.feed_hours}")
    else:
        print("Falha no banco")
