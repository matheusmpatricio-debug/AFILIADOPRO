"""Rotas de publicação de Reels para Instagram."""
import os
import sqlite3
from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required

reels_bp = Blueprint("reels", __name__, url_prefix="/reels")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db_path = os.path.join(BASE_DIR, "database", "afiliadopro.db")


def get_db_connection():
    """Cria conexão com o banco de dados SQLite."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def get_all_products():
    """Busca todos os produtos para lista de seleção."""
    conn = get_db_connection()
    cursor = conn.execute("SELECT id, title, affiliate_url, product_url FROM products ORDER BY id DESC")
    products = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return products


def get_settings():
    """Busca configurações de branding."""
    conn = get_db_connection()
    cursor = conn.execute(
        "SELECT key, value FROM settings WHERE key IN ('BRAND_COLOR', 'BRAND_NAME', 'CTA_TEXT')"
    )
    settings = {row['key']: row['value'] for row in cursor.fetchall()}
    conn.close()
    return settings


@reels_bp.route("/", methods=["GET", "POST"])
@login_required
def publish():
    """Página de publicação de Reels."""
    products = get_all_products()
    settings = get_settings()

    # Buscar configurações de Instagram
    conn = get_db_connection()
    insta_config = {}
    cursor = conn.execute(
        "SELECT key, value FROM settings WHERE key IN ('META_ACCESS_TOKEN', 'INSTAGRAM_ACCESS_TOKEN', 'INSTAGRAM_BUSINESS_ID', 'FACEBOOK_PAGE_ID')"
    )
    for row in cursor.fetchall():
        insta_config[row['key']] = row['value']
    conn.close()

    if request.method == "POST":
        video_url = request.form.get("video_url", "").strip()
        product_id = request.form.get("product_id")
        caption = request.form.get("caption", "").strip()
        cover_url = request.form.get("cover_url", "").strip()
        hashtags = request.form.get("hashtags", "").strip()
        include_affiliate_warning = request.form.get("include_affiliate_warning") == "on"

        if not video_url:
            flash("URL do vídeo é obrigatória.", "error")
            return redirect(url_for("reels.publish"))

        if not product_id:
            flash("Selecione um produto associado.", "error")
            return redirect(url_for("reels.publish"))

        try:
            # Obter dados do produto
            conn = get_db_connection()
            cursor = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,))
            product = cursor.fetchone()

            if not product:
                conn.close()
                flash("Produto não encontrado.", "error")
                return redirect(url_for("reels.publish"))

            # Adicionar aviso de afiliado se necessário
            if include_affiliate_warning:
                affiliate_link = product['affiliate_url'] or ""
                if affiliate_link:
                    warning = "\n\nℹ️ Link afiliado: " + affiliate_link
                    caption = caption + warning

            # Salvar o Reel publicado
            created_at = datetime.now().isoformat()
            cursor.execute("""
                INSERT INTO reels
                (video_url, product_id, caption, cover_url, hashtags, created_at, status)
                VALUES (?, ?, ?, ?, ?, ?, 'pending')
            """, (video_url, product_id, caption, cover_url or None, hashtags, created_at))

            reel_id = cursor.lastrowid
            conn.commit()
            conn.close()

            flash(f"Reel preparado para publicação! ID: #{reel_id}", "success")
            return redirect(url_for("reels.publish"))

        except Exception as e:
            flash(f"Erro ao preparar Reel: {str(e)}", "error")
            return redirect(url_for("reels.publish"))

    # GET - carregar página
    config = {
        "auto_enabled": False,
        "publish_enabled": True,
        "publish_hour": 12,
        "publish_minute": 0,
    }

    return render_template("reels.html", products=products, settings=settings, config=config)


@reels_bp.route("/recent")
@login_required
def recent():
    """Lista Reels recentes via API JSON."""
    conn = get_db_connection()
    cursor = conn.execute("""
        SELECT r.*, p.title as product_title
        FROM reels r
        JOIN products p ON r.product_id = p.id
        ORDER BY r.created_at DESC
        LIMIT 20
    """)
    reels = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return jsonify({"reels": reels})


@reels_bp.route("/schedule", methods=["POST"])
@login_required
def schedule():
    """Agenda publicação de Reel."""
    reel_id = request.form.get("reel_id")
    schedule_time = request.form.get("schedule_time")

    if not reel_id:
        flash("Reel não especificado.", "error")
        return redirect(url_for("reels.publish"))

    try:
        conn = get_db_connection()
        cursor = conn.execute(
            "UPDATE reels SET scheduled_at = ? WHERE id = ?",
            (schedule_time, reel_id)
        )
        conn.commit()
        conn.close()

        flash("Reel agendado com sucesso!", "success")
    except Exception as e:
        flash(f"Erro ao agendar Reel: {str(e)}", "error")

    return redirect(url_for("reels.publish"))