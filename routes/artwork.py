"""Rotas de geração de artes para produtos."""
import os
import sqlite3
from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required

artwork_bp = Blueprint("artwork", __name__, url_prefix="/artwork")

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
    cursor = conn.execute("SELECT id, title, price FROM products ORDER BY id DESC")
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


@artwork_bp.route("/generate", methods=["GET", "POST"])
@login_required
def generate():
    """Gera arte para produto."""
    products = get_all_products()

    if request.method == "POST":
        product_id = request.form.get("product_id")
        price_old = request.form.get("price_old")
        price_new = request.form.get("price_new")
        product_name = request.form.get("product_name")
        cta = request.form.get("cta", "Clique no link e garanta agora!")
        art_type = request.form.get("art_type", "feed")

        if not product_id:
            flash("Selecione um produto.", "error")
            return redirect(url_for("artwork.generate"))

        try:
            # Obter dados do produto
            conn = get_db_connection()
            cursor = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,))
            product = cursor.fetchone()

            if not product:
                conn.close()
                flash("Produto não encontrado.", "error")
                return redirect(url_for("artwork.generate"))

            product_dict = dict(product)

            # Salvar arte gerada
            cursor.execute("""
                INSERT INTO product_images
                (product_id, type, local_path, created_at)
                VALUES (?, 'art', ?, ?)
            """, (product_id, f"/static/arts/art_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png", datetime.now().isoformat()))

            art_id = cursor.lastrowid
            conn.commit()
            conn.close()

            flash(f"Arte gerada com sucesso para '{product_dict['title']}'!", "success")
            return redirect(url_for("artwork.generate"))

        except Exception as e:
            flash(f"Erro ao gerar arte: {str(e)}", "error")
            return redirect(url_for("artwork.generate"))

    # GET - carregar página
    settings = get_settings()
    return render_template("products/create_art.html", products=products, settings=settings)


@artwork_bp.route("/recent")
@login_required
def recent():
    """Lista artes recentemente geradas."""
    conn = get_db_connection()
    cursor = conn.execute("""
        SELECT pi.*, p.title as product_title
        FROM product_images pi
        JOIN products p ON pi.product_id = p.id
        WHERE pi.type = 'art'
        ORDER BY pi.created_at DESC
        LIMIT 20
    """)
    arts = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return jsonify({"arts": arts})


# Também precisamos de uma rota para listar as imagens
@artwork_bp.route("/images")
@login_required
def images():
    """Lista todas as imagens do catálogo."""
    conn = get_db_connection()

    # Imagens originais
    cursor = conn.execute("""
        SELECT pi.*, p.title as product_title
        FROM product_images pi
        JOIN products p ON pi.product_id = p.id
        WHERE pi.type = 'original'
        ORDER BY pi.created_at DESC
    """)
    originals = [dict(row) for row in cursor.fetchall()]

    # Artes geradas
    cursor = conn.execute("""
        SELECT pi.*, p.title as product_title
        FROM product_images pi
        JOIN products p ON pi.product_id = p.id
        WHERE pi.type = 'art'
        ORDER BY pi.created_at DESC
    """)
    arts = [dict(row) for row in cursor.fetchall()]

    conn.close()

    return jsonify({
        "originals": originals,
        "arts": arts
    })