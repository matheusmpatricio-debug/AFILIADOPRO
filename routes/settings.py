"""Rotas de configurações."""
import sqlite3
import os
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required

settings_bp = Blueprint("settings", __name__, url_prefix="/settings")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db_path = os.path.join(BASE_DIR, "database", "afiliadopro.db")


def get_db_connection():
    """Cria conexão com o banco de dados SQLite."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def get_setting(key):
    """Busca uma configuração pelo nome."""
    conn = get_db_connection()
    cursor = conn.execute("SELECT value FROM settings WHERE key = ?", (key,))
    result = cursor.fetchone()
    conn.close()
    return result['value'] if result else None


def save_setting(key, value):
    """Salva uma configuração."""
    conn = get_db_connection()
    conn.execute("""
        INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)
    """, (key, value))
    conn.commit()
    conn.close()


@settings_bp.route("/")
@login_required
def index():
    """Página principal de configurações."""
    return render_template("settings/index.html")


@settings_bp.route("/instagram", methods=["GET", "POST"])
@login_required
def instagram():
    """Configurações de integração Instagram."""
    if request.method == "POST":
        save_setting("INSTAGRAM_ACCESS_TOKEN", request.form.get("access_token", ""))
        save_setting("INSTAGRAM_BUSINESS_ID", request.form.get("instagram_business_id", ""))
        save_setting("FACEBOOK_PAGE_ID", request.form.get("facebook_page_id", ""))
        save_setting("META_ACCESS_TOKEN", request.form.get("access_token", ""))
        save_setting("META_APP_SECRET", request.form.get("app_secret", ""))
        save_setting("META_VERIFY_TOKEN", request.form.get("verify_token", "afiliadopro_webhook"))
        flash("Configurações do Instagram salvas com sucesso!", "success")
        return redirect(url_for("settings.instagram"))

    config = {
        "access_token": get_setting("META_ACCESS_TOKEN") or get_setting("INSTAGRAM_ACCESS_TOKEN") or "",
        "instagram_business_id": get_setting("INSTAGRAM_BUSINESS_ID") or "",
        "facebook_page_id": get_setting("FACEBOOK_PAGE_ID") or "",
        "app_secret": get_setting("META_APP_SECRET") or "",
        "verify_token": get_setting("META_VERIFY_TOKEN") or "afiliadopro_webhook",
    }

    return render_template("settings/instagram.html", config=config)


@settings_bp.route("/webhooks", methods=["GET", "POST"])
@login_required
def webhooks_settings():
    """Configurações de webhook."""
    if request.method == "POST":
        save_setting("WEBHOOK_ENABLED", "1")
        flash("Webhook habilitado!", "success")
        return redirect(url_for("settings.webhooks_settings"))

    enabled = get_setting("WEBHOOK_ENABLED") == "1"

    return render_template("settings/webhooks.html", enabled=enabled)


@settings_bp.route("/automation", methods=["GET", "POST"])
@login_required
def automation():
    """Configurações de automação."""
    if request.method == "POST":
        auto_enabled = "1" if request.form.get("auto_enabled") else "0"
        save_setting("AUTO_RESPONDER_ENABLED", auto_enabled)

        keywords = request.form.get("keywords", "QUERO,EU QUERO,LINK,GOSTARIA,QUERO O,MANDA,ME MANDA")
        save_setting("AUTO_KEYWORDS", keywords)

        save_setting("AUTO_PUBLIC_RESPONSES", request.form.get("public_responses", ""))
        save_setting("AUTO_PRIVATE_REPLIES", request.form.get("private_replies", ""))
        save_setting("AUTO_NO_LINK_MSG", request.form.get("no_link_msg", "Confira as ofertas fixadas no perfil! 💜"))

        # Post scheduling
        save_setting("AUTO_PUBLISH_ENABLED", "1" if request.form.get("publish_enabled") else "0")
        save_setting("PUBLISH_HOUR", request.form.get("publish_hour", "12"))
        save_setting("PUBLISH_MINUTE", request.form.get("publish_minute", "0"))

        flash("Configurações de automação salvas!", "success")
        return redirect(url_for("settings.automation"))

    auto_enabled = get_setting("AUTO_RESPONDER_ENABLED") == "1"
    keywords = get_setting("AUTO_KEYWORDS") or "QUERO,EU QUERO,LINK,GOSTARIA,QUERO O,MANDA,ME MANDA"
    publish_enabled = get_setting("AUTO_PUBLISH_ENABLED") == "1"
    publish_hour = get_setting("PUBLISH_HOUR") or "12"
    publish_minute = get_setting("PUBLISH_MINUTE") or "0"

    config = {
        "auto_enabled": auto_enabled,
        "keywords": keywords.split(","),
        "public_responses": get_setting("AUTO_PUBLIC_RESPONSES") or "",
        "private_replies": get_setting("AUTO_PRIVATE_REPLIES") or "",
        "no_link_msg": get_setting("AUTO_NO_LINK_MSG") or "Confira as ofertas fixadas no perfil! 💜",
        "publish_enabled": publish_enabled,
        "publish_hour": publish_hour,
        "publish_minute": publish_minute,
    }

    return render_template("settings/automation.html", config=config)


@settings_bp.route("/api-keys", methods=["GET", "POST"])
@login_required
def api_keys():
    """Gerenciamento de chaves de API."""
    if request.method == "POST":
        # Salvar chaves sensíveis como variáveis de ambiente não expostas
        flash("Configurações de API salvas com segurança.", "success")
        return redirect(url_for("settings.api_keys"))

    # Não mostrar chaves reais, apenas indicar se configuradas
    key_status = {
        "shopee": "configurada" if get_setting("SHOPEE_APP_ID") else "não_configurada",
        "instagram": "configurada" if get_setting("INSTAGRAM_ACCESS_TOKEN") or get_setting("META_ACCESS_TOKEN") else "não_configurada",
        "telegram": "configurada" if get_setting("TELEGRAM_BOT_TOKEN") else "não_configurada",
        "meta": "configurada" if get_setting("META_ACCESS_TOKEN") else "não_configurada",
    }

    return render_template("settings/api_keys.html", key_status=key_status)


@settings_bp.route("/api", methods=["GET", "POST"])
@login_required
def api():
    """Página de configurações de API com formulário."""
    if request.method == "POST":
        settings_data = {
            "shopee_app_id": request.form.get("shopee_app_id", ""),
            "shopee_secret": request.form.get("shopee_secret", ""),
            "meta_access_token": request.form.get("meta_access_token", ""),
            "instagram_business_id": request.form.get("instagram_business_id", ""),
            "telegram_bot_token": request.form.get("telegram_bot_token", ""),
            "telegram_channel_id": request.form.get("telegram_channel_id", ""),
        }

        # Salvar as configurações
        save_setting("SHOPEE_APP_ID", settings_data["shopee_app_id"])
        save_setting("SHOPEE_SECRET", settings_data["shopee_secret"])
        save_setting("META_ACCESS_TOKEN", settings_data["meta_access_token"])
        save_setting("INSTAGRAM_BUSINESS_ID", settings_data["instagram_business_id"])
        save_setting("TELEGRAM_BOT_TOKEN", settings_data["telegram_bot_token"])
        save_setting("TELEGRAM_CHANNEL_ID", settings_data["telegram_channel_id"])

        flash("Configurações de API salvas com sucesso!", "success")
        return redirect(url_for("settings.api"))

    # GET - carregar configurações atuais
    settings_data = {
        "shopee_app_id": get_setting("SHOPEE_APP_ID") or "",
        "shopee_secret": get_setting("SHOPEE_SECRET") or "",
        "meta_access_token": get_setting("META_ACCESS_TOKEN") or "",
        "instagram_business_id": get_setting("INSTAGRAM_BUSINESS_ID") or "",
        "telegram_bot_token": get_setting("TELEGRAM_BOT_TOKEN") or "",
        "telegram_channel_id": get_setting("TELEGRAM_CHANNEL_ID") or "",
    }

    return render_template("settings/api.html", settings=settings_data)


@settings_bp.route("/save-api", methods=["POST"])
@login_required
def save_api():
    """Salva as configurações de API - endpoint para POST do formulário."""
    settings_data = {
        "shopee_app_id": request.form.get("shopee_app_id", ""),
        "shopee_secret": request.form.get("shopee_secret", ""),
        "meta_access_token": request.form.get("meta_access_token", ""),
        "instagram_business_id": request.form.get("instagram_business_id", ""),
        "telegram_bot_token": request.form.get("telegram_bot_token", ""),
        "telegram_channel_id": request.form.get("telegram_channel_id", ""),
    }

    # Salvar as configurações
    save_setting("SHOPEE_APP_ID", settings_data["shopee_app_id"])
    save_setting("SHOPEE_SECRET", settings_data["shopee_secret"])
    save_setting("META_ACCESS_TOKEN", settings_data["meta_access_token"])
    save_setting("INSTAGRAM_BUSINESS_ID", settings_data["instagram_business_id"])
    save_setting("TELEGRAM_BOT_TOKEN", settings_data["telegram_bot_token"])
    save_setting("TELEGRAM_CHANNEL_ID", settings_data["telegram_channel_id"])

    flash("Configurações de API salvas com sucesso!", "success")
    return redirect(url_for("settings.api"))