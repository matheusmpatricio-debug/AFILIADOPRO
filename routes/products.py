"""Rotas de produtos (CRUD)."""
import sqlite3
import os
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required

products_bp = Blueprint("products", __name__, url_prefix="/products")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db_path = os.path.join(BASE_DIR, "database", "afiliadopro.db")


def get_db_connection():
    """Cria conexão com o banco de dados SQLite."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def get_all_products():
    """Busca todos os produtos."""
    conn = get_db_connection()
    cursor = conn.execute("SELECT * FROM products ORDER BY id DESC")
    products = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return products


def get_product_by_id(product_id):
    """Busca produto pelo ID."""
    conn = get_db_connection()
    cursor = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,))
    product = cursor.fetchone()
    conn.close()
    return dict(product) if product else None


def get_product_stats():
    """Obtém estatísticas de produtos."""
    conn = get_db_connection()
    cursor = conn.execute("SELECT COUNT(*) as count FROM products")
    count = cursor.fetchone()[0]
    conn.close()
    return {"total_products": count}


@products_bp.route("/")
@login_required
def list_products():
    """Lista todos os produtos."""
    products = get_all_products()
    stats = get_product_stats()
    return render_template("products/index.html", products=products, stats=stats)


@products_bp.route("/create", methods=["GET", "POST"])
@login_required
def create():
    """Cria um novo produto."""
    if request.method == "POST":
        marketplace = request.form.get("marketplace", "").strip()
        external_id = request.form.get("external_id", "").strip()
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "").strip()
        price = request.form.get("price", "0")
        original_price = request.form.get("original_price", "")
        discount_pct = request.form.get("discount_pct", "0")
        rating = request.form.get("rating", "")
        product_url = request.form.get("product_url", "").strip()
        affiliate_url = request.form.get("affiliate_url", "").strip()
        seller_name = request.form.get("seller_name", "").strip()
        seller_reputation = request.form.get("seller_reputation", "").strip()
        free_shipping = 1 if request.form.get("free_shipping") else 0
        score = request.form.get("score", "0")
        status = request.form.get("status", "candidato")

        try:
            conn = get_db_connection()
            conn.execute(
                """INSERT INTO products (
                    marketplace, external_id, title, category, price,
                    original_price, discount_pct, rating, product_url,
                    affiliate_url, seller_name, seller_reputation,
                    free_shipping, score, status, live_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ativo')""",
                (marketplace, external_id or None, title, category,
                 float(price) if price else 0,
                 float(original_price) if original_price else None,
                 float(discount_pct) if discount_pct else 0,
                 float(rating) if rating else None,
                 product_url or None,
                 affiliate_url or None,
                 seller_name or None,
                 seller_reputation or None,
                 free_shipping,
                 float(score) if score else 0,
                 status)
            )
            conn.commit()
            conn.close()
            flash("Produto criado com sucesso!", "success")
            return redirect(url_for("products.list_products"))
        except Exception as e:
            flash(f"Erro ao criar produto: {str(e)}", "error")

    return render_template("products/form.html")


@products_bp.route("/<int:product_id>/edit", methods=["GET", "POST"])
@login_required
def edit(product_id):
    """Edita um produto existente."""
    product = get_product_by_id(product_id)
    if not product:
        flash("Produto não encontrado.", "error")
        return redirect(url_for("products.list_products"))

    if request.method == "POST":
        marketplace = request.form.get("marketplace", "").strip()
        external_id = request.form.get("external_id", "").strip()
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "").strip()
        price = request.form.get("price", "0")
        original_price = request.form.get("original_price", "")
        discount_pct = request.form.get("discount_pct", "0")
        rating = request.form.get("rating", "")
        product_url = request.form.get("product_url", "").strip()
        affiliate_url = request.form.get("affiliate_url", "").strip()
        seller_name = request.form.get("seller_name", "").strip()
        seller_reputation = request.form.get("seller_reputation", "").strip()
        free_shipping = 1 if request.form.get("free_shipping") else 0
        score = request.form.get("score", "0")
        status = request.form.get("status", "candidato")

        try:
            conn = get_db_connection()
            conn.execute(
                """UPDATE products SET
                    marketplace = ?, external_id = ?, title = ?, category = ?,
                    price = ?, original_price = ?, discount_pct = ?, rating = ?,
                    product_url = ?, affiliate_url = ?, seller_name = ?,
                    seller_reputation = ?, free_shipping = ?, score = ?, status = ?,
                    updated_at = datetime('now')
                    WHERE id = ?""",
                (marketplace, external_id or None, title, category,
                 float(price) if price else 0,
                 float(original_price) if original_price else None,
                 float(discount_pct) if discount_pct else 0,
                 float(rating) if rating else None,
                 product_url or None,
                 affiliate_url or None,
                 seller_name or None,
                 seller_reputation or None,
                 free_shipping,
                 float(score) if score else 0,
                 status, product_id)
            )
            conn.commit()
            conn.close()
            flash("Produto atualizado com sucesso!", "success")
            return redirect(url_for("products.list_products"))
        except Exception as e:
            flash(f"Erro ao atualizar produto: {str(e)}", "error")

    return render_template("products/form.html", product=product)


@products_bp.route("/add", methods=["GET", "POST"])
@login_required
def add():
    """Alias para create - página de adição de produtos."""
    return create()


@products_bp.route("/<int:product_id>/create_art", methods=["GET"])
@login_required
def create_art(product_id):
    """Página de criação de arte para um produto específico."""
    product = get_product_by_id(product_id)
    if not product:
        flash("Produto não encontrado.", "error")
        return redirect(url_for("products.list_products"))

    products = get_all_products()
    conn = get_db_connection()
    cursor = conn.execute("SELECT key, value FROM settings")
    settings_dict = {row[0]: row[1] for row in cursor.fetchall()}
    conn.close()

    return render_template("products/create_art.html", product=product, products=products, settings=settings_dict)


@products_bp.route("/<int:product_id>/delete", methods=["POST"])
@login_required
def delete(product_id):
    """Exclui um produto."""
    try:
        conn = get_db_connection()
        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        conn.commit()
        conn.close()
        flash("Produto excluído com sucesso!", "success")
    except Exception as e:
        flash(f"Erro ao excluir produto: {str(e)}", "error")

    return redirect(url_for("products.list_products"))
