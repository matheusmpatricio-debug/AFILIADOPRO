"""Rotas de programação de publicações."""
import os
import sqlite3
from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required

posting_bp = Blueprint("posting", __name__, url_prefix="/posting")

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


@posting_bp.route("/", methods=["GET", "POST"])
@login_required
def schedule():
    """Página de programação de posts."""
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
        media_url = request.form.get("media_url", "").strip()
        product_id = request.form.get("product_id")
        caption = request.form.get("caption", "").strip()
        media_type = request.form.get("media_type", "FEED")
        hashtags = request.form.get("hashtags", "").strip()
        schedule_time = request.form.get("schedule_time", "").strip()
        include_affiliate_warning = request.form.get("include_affiliate_warning") == "on"

        if not media_url:
            flash("URL da mídia é obrigatória.", "error")
            return redirect(url_for("posting.schedule"))

        if not product_id:
            flash("Selecione um produto associado.", "error")
            return redirect(url_for("posting.schedule"))

        try:
            # Obter dados do produto
            conn = get_db_connection()
            cursor = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,))
            product = cursor.fetchone()

            if not product:
                conn.close()
                flash("Produto não encontrado.", "error")
                return redirect(url_for("posting.schedule"))

            # Adicionar aviso de afiliado se necessário
            if include_affiliate_warning:
                affiliate_link = product['affiliate_url'] or ""
                if affiliate_link:
                    warning = "\n\nℹ️ Link afiliado: " + affiliate_link
                    caption = caption + warning

            # Adicionar hashtags se fornecidas
            if hashtags:
                caption = caption + "\n\n" + hashtags

            # Salvar o post agendado
            created_at = datetime.now().isoformat()
            cursor.execute("""
                INSERT INTO scheduled_posts
                (media_url, product_id, caption, media_type, scheduled_at, created_at, status)
                VALUES (?, ?, ?, ?, ?, ?, 'pending')
            """, (media_url, product_id, caption, media_type, schedule_time or None, created_at))

            post_id = cursor.lastrowid
            conn.commit()
            conn.close()

            flash(f"Post agendado com sucesso! ID: #{post_id}", "success")
            return redirect(url_for("posting.schedule"))

        except Exception as e:
            flash(f"Erro ao agendar post: {str(e)}", "error")
            return redirect(url_for("posting.schedule"))

    # GET - carregar página
    config = {
        "auto_enabled": False,
        "publish_enabled": True,
        "publish_hour": 12,
        "publish_minute": 0,
    }

    return render_template("settings/posting.html", products=products, settings=settings, config=config)


@posting_bp.route("/pending")
@login_required
def pending():
    """Lista posts pendentes via API JSON."""
    conn = get_db_connection()
    cursor = conn.execute("""
        SELECT sp.*, p.title as product_title
        FROM scheduled_posts sp
        JOIN products p ON sp.product_id = p.id
        WHERE sp.status = 'pending'
        ORDER BY sp.scheduled_at ASC, sp.created_at DESC
        LIMIT 50
    """)
    posts = [dict(row) for row in cursor.fetchall()]
    conn.close()

    from flask import jsonify
    return jsonify({"posts": posts})


@posting_bp.route("/<int:post_id>/delete", methods=["POST"])
@login_required
def delete(post_id):
    """Exclui um post agendado."""
    try:
        conn = get_db_connection()
        conn.execute("DELETE FROM scheduled_posts WHERE id = ?", (post_id,))
        conn.commit()
        conn.close()
        flash("Post agendado excluído com sucesso!", "success")
    except Exception as e:
        flash(f"Erro ao excluir post: {str(e)}", "error")

    return redirect(url_for("posting.schedule"))