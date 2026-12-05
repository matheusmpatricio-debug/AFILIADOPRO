"""Rotas de produtos (CRUD)."""
import sqlite3
import os
import json
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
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
    """Lista todos os produtos cadastrados."""
    products = get_all_products()
    return render_template("products/list.html", products=products)


@products_bp.route("/search")
@login_required
def search_products():
    """Página de busca com filtros."""
    return render_template("products/search.html")


@products_bp.route("/api/search")
@login_required
def search_shopee():
    """Busca produtos na API Shopee a partir de uma URL ou termo de busca."""
    query = request.args.get("q", "").strip()

    if not query:
        return jsonify({"error": "Parâmetro 'q' é obrigatório"}), 400

    try:
        from skills.shopee_api import list_offers, get_offer_by_item, parse_external_id, generate_short_link, short_link

        # Verificar se é uma URL de produto Shopee
        if "shopee.com.br" in query or "shopee.com" in query:
            # Extrair shop_id e item_id da URL
            shop_id, item_id = parse_external_id(query)

            if item_id:
                # Buscar oferta específica pelo item_id
                offer = get_offer_by_item(item_id, shop_id)
                if offer:
                    product_url = offer.get("productLink", "")
                    if product_url:
                        short_url = short_link(product_url)
                    else:
                        short_url = product_url

                    return jsonify({
                        "found": True,
                        "product": {
                            "title": offer.get("productName", ""),
                            "price": offer.get("price", 0),
                            "commissionRate": offer.get("commissionRate", 0),
                            "product_url": product_url,
                            "affiliate_url": short_url,
                            "image_url": offer.get("imageUrl", ""),
                            "shop_name": offer.get("shopName", ""),
                            "shop_id": offer.get("shopId"),
                            "item_id": item_id,
                            "external_id": f"{offer.get('shopId')}_{item_id}" if offer.get('shopId') else None
                        }
                    })
                else:
                    return jsonify({"found": False, "error": "Produto não encontrado ou não disponível como oferta de afiliado"}), 404

        else:
            # Busca por termo (usar list_offers)
            # Nota: a API Shopee Affiliate lista ofertas, mas não tem search por termo
            # Vamos buscar ofertas e filtrar pelo termo
            offers = []
            for off in list_offers(page=1, limit=50).get("data", {}).get("productOfferV2", {}).get("nodes", []):
                if query.lower() in off.get("productName", "").lower():
                    product_url = off.get("productLink", "")
                    short_url = short_link(product_url) if product_url else None
                    offers.append({
                        "title": off.get("productName", ""),
                        "price": off.get("price", 0),
                        "commissionRate": off.get("commissionRate", 0),
                        "product_url": product_url,
                        "affiliate_url": short_url,
                        "image_url": off.get("imageUrl", ""),
                        "shop_name": off.get("shopName", ""),
                        "shop_id": off.get("shopId"),
                        "item_id": off.get("itemId"),
                        "external_id": f"{off.get('shopId')}_{off.get('itemId')}" if off.get('shopId') else None
                    })

            return jsonify({"found": True, "products": offers})

    except ImportError:
        return jsonify({"error": "API Shopee não configurada"}), 500
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 500
    except Exception as e:
        return jsonify({"error": f"Erro inesperado: {str(e)}"}), 500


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
