"""Rotas de produtos (CRUD)."""
import sqlite3
import os
import json
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user

products_bp = Blueprint("products", __name__, url_prefix="/products")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db_path = os.path.join(BASE_DIR, "database", "afiliadopro.db")


def get_db_connection():
    """Cria conexão com o banco de dados SQLite."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def get_all_products(user_id=None, marketplace=None):
    """Busca todos os produtos cadastrados, com filtros opcionais."""
    conn = get_db_connection()
    query = "SELECT * FROM products"
    conditions = []
    params = []

    if user_id is not None:
        conditions.append("(user_id = ? OR user_id IS NULL)")
        params.append(user_id)

    where_clause = ""
    if conditions:
        where_clause = " WHERE " + " AND ".join(conditions)

    if marketplace:
        if where_clause:
            query += where_clause + " AND marketplace = ?"
        else:
            query += " WHERE marketplace = ?"
        params.append(marketplace)
    elif where_clause:
        query += where_clause

    query += " ORDER BY id DESC"
    cursor = conn.execute(query, params)
    products = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return products


def get_product_by_id(product_id, user_id=None):
    """Busca produto pelo ID, opcionalmente filtrando por usuário."""
    conn = get_db_connection()
    if user_id is not None:
        cursor = conn.execute("SELECT * FROM products WHERE id = ? AND user_id = ?", (product_id, user_id))
    else:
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
    products = get_all_products(user_id=current_user.id)
    return render_template("products/list.html", products=products)


@products_bp.route("/multi-select")
@login_required
def multi_select():
    """Página de seleção múltipla de produtos com filtros."""
    # Get filters from URL params
    marketplace_filter = request.args.get('marketplace', '')
    selected_ids = request.args.getlist('selected')
    selected_count = len(selected_ids)

    # Get products filtered by user and optionally by marketplace
    products = get_all_products(user_id=current_user.id, marketplace=marketplace_filter if marketplace_filter else None)

    return render_template("products/multi_select.html",
                           products=products,
                           selected_product_ids=selected_ids,
                           selected_count=selected_count,
                           marketplace_filter=marketplace_filter)


@products_bp.route("/search")
@login_required
def search_products():
    """Página de busca com filtros - versão simples."""
    return render_template("products/search.html")


@products_bp.route("/shopee")
@login_required
def shopee_browser():
    """Página de navegador de produtos Shopee com paginação."""
    page = request.args.get('page', 1, type=int)
    search_term = request.args.get('q', '').strip()

    try:
        from skills.shopee_api import list_offers
        all_offers = list_offers(page=page, limit=20).get("data", {}).get("productOfferV2", {}).get("nodes", [])
    except ImportError:
        all_offers = []
    except Exception:
        all_offers = []

    # Filter by search term if provided
    if search_term:
        all_offers = [o for o in all_offers if search_term.lower() in o.get("productName", "").lower()]

    return render_template("products/shopee_browser.html",
                           products=all_offers,
                           page=page,
                           search_term=search_term)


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
            # Extrair shop_id e item_id da URL (parse_external_id returns (shop_id, item_id))
            shop_id, item_id = parse_external_id(query)

            if item_id:
                # Buscar oferta específica pelo item_id
                # get_offer_by_item expects (item_id, shop_id)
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
    """Cria um novo produto (suporta form data e JSON)."""
    if request.method == "POST":
        # Support both form data and JSON
        if request.is_json:
            data = request.get_json()
            marketplace = data.get("marketplace", "").strip()
            external_id = data.get("external_id", "").strip()
            title = data.get("title", "").strip()
            category = data.get("category", "").strip()
            price = data.get("price", "0")
            original_price = data.get("original_price", "")
            discount_pct = data.get("discount_pct", "0")
            rating = data.get("rating", "")
            product_url = data.get("product_url", "").strip()
            affiliate_url = data.get("affiliate_url", "").strip()
            seller_name = data.get("seller_name", "").strip()
            seller_reputation = data.get("seller_reputation", "").strip()
            free_shipping = 1 if data.get("free_shipping") else 0
            score = data.get("score", "0")
            status = data.get("status", "candidato")
            image_url = data.get("image_url", "").strip()
            reviews_count = data.get("reviews_count", "")
            sales_count = data.get("sales_count", "")
        else:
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
            image_url = request.form.get("image_url", "").strip()
            reviews_count = request.form.get("reviews_count", "")
            sales_count = request.form.get("sales_count", "")

        try:
            conn = get_db_connection()
            conn.execute(
                """INSERT INTO products (
                    user_id, marketplace, external_id, title, category, price,
                    original_price, discount_pct, rating, product_url,
                    affiliate_url, seller_name, seller_reputation,
                    free_shipping, image_url, reviews_count, sales_count,
                    score, status, live_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ativo')""",
                (current_user.id, marketplace, external_id or None, title, category,
                 float(price) if price else 0,
                 float(original_price) if original_price else None,
                 float(discount_pct) if discount_pct else 0,
                 float(rating) if rating else None,
                 product_url or None,
                 affiliate_url or None,
                 seller_name or None,
                 seller_reputation or None,
                 free_shipping,
                 image_url or None,
                 int(reviews_count) if reviews_count else None,
                 int(sales_count) if sales_count else None,
                 float(score) if score else 0,
                 status)
            )
            conn.commit()
            conn.close()

            if request.is_json:
                return jsonify({"success": True, "message": "Produto criado com sucesso!"})
            flash("Produto criado com sucesso!", "success")
            return redirect(url_for("products.list_products"))
        except Exception as e:
            if request.is_json:
                return jsonify({"success": False, "error": str(e)}), 400
            flash(f"Erro ao criar produto: {str(e)}", "error")

    return render_template("products/form.html")


@products_bp.route("/<int:product_id>/edit", methods=["GET", "POST"])
@login_required
def edit(product_id):
    """Edita um produto existente."""
    product = get_product_by_id(product_id, user_id=current_user.id)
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
        image_url = request.form.get("image_url", "").strip()
        reviews_count = request.form.get("reviews_count", "")
        sales_count = request.form.get("sales_count", "")

        try:
            conn = get_db_connection()
            conn.execute(
                """UPDATE products SET
                    marketplace = ?, external_id = ?, title = ?, category = ?,
                    price = ?, original_price = ?, discount_pct = ?, rating = ?,
                    product_url = ?, affiliate_url = ?, seller_name = ?,
                    seller_reputation = ?, free_shipping = ?, image_url = ?,
                    reviews_count = ?, sales_count = ?, score = ?, status = ?,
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
                 image_url or None,
                 int(reviews_count) if reviews_count else None,
                 int(sales_count) if sales_count else None,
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
    product = get_product_by_id(product_id, user_id=current_user.id)
    if not product:
        flash("Produto não encontrado.", "error")
        return redirect(url_for("products.list_products"))

    products = get_all_products(user_id=current_user.id)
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
        conn.execute("DELETE FROM products WHERE id = ? AND user_id = ?", (product_id, current_user.id))
        conn.commit()
        conn.close()
        flash("Produto excluído com sucesso!", "success")
    except Exception as e:
        flash(f"Erro ao excluir produto: {str(e)}", "error")

    return redirect(url_for("products.list_products"))


@products_bp.route("/create/batch", methods=["POST"])
@login_required
def create_batch():
    """Cria múltiplos produtos em lote (para multi-select)."""
    products = request.get_json() if request.is_json else request.form.getlist('products')

    if not products or (isinstance(products, (list, tuple)) and len(products) == 0):
        return jsonify({"success": False, "error": "Nenhum produto informado"}), 400

    if isinstance(products, str):
        try:
            products = json.loads(products)
        except json.JSONDecodeError:
            return jsonify({"success": False, "error": "JSON inválido"}), 400

    created = []
    errors = []

    for product in products:
        try:
            marketplace = product.get("marketplace", "").strip() or "Shopee"
            external_id = product.get("external_id", "").strip()
            title = product.get("title", "").strip()
            category = product.get("category", "").strip()
            price = float(product.get("price", 0) or 0)
            original_price = float(product.get("original_price")) if product.get("original_price") else None
            discount_pct = float(product.get("discount_pct", 0) or 0)
            rating = float(product.get("rating")) if product.get("rating") else None
            product_url = product.get("product_url", "").strip() or None
            affiliate_url = product.get("affiliate_url", "").strip() or None
            seller_name = product.get("seller_name", "").strip() or None
            seller_reputation = product.get("seller_reputation", "").strip() or None
            free_shipping = 1 if product.get("free_shipping") else 0
            score = float(product.get("score", 0) or 0)
            image_url = product.get("image_url", "").strip() or None
            reviews_count = int(product.get("reviews_count")) if product.get("reviews_count") else None
            sales_count = int(product.get("sales_count")) if product.get("sales_count") else None

            conn = get_db_connection()
            cursor = conn.execute(
                """INSERT INTO products (
                    user_id, marketplace, external_id, title, category, price,
                    original_price, discount_pct, rating, product_url,
                    affiliate_url, seller_name, seller_reputation,
                    free_shipping, image_url, reviews_count, sales_count,
                    score, status, live_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ativo')""",
                (current_user.id, marketplace, external_id, title, category, price,
                 original_price, discount_pct, rating, product_url,
                 affiliate_url, seller_name, seller_reputation,
                 free_shipping, image_url, reviews_count, sales_count,
                 score, "candidato")
            )
            conn.commit()
            conn.close()

            created.append({
                "id": cursor.lastrowid,
                "title": title,
                "price": price
            })
        except Exception as e:
            errors.append(str(e))

    if request.is_json:
        return jsonify({
            "success": len(errors) == 0,
            "created_count": len(created),
            "created": created,
            "errors": errors[:10] if errors else []
        })

    flash(f"{len(created)} produtos criados com sucesso!", "success")
    if errors:
        flash(f"{len(errors)} produtos falharam.", "error")
    return redirect(url_for("products.list_products"))


@products_bp.route("/save", methods=["POST"])
@login_required
def save_product():
    """Salva um produto a partir da busca (para uso interno da busca)."""
    data = request.get_json() if request.is_json else dict(request.form)

    if not data or not data.get("title"):
        return jsonify({"success": False, "error": "Dados do produto obrigatórios"}), 400

    try:
        marketplace = data.get("marketplace", "Shopee").strip()
        external_id = data.get("external_id", "").strip()
        title = data.get("title", "").strip()
        category = data.get("category", "").strip()
        price = float(data.get("price", 0) or 0)
        discount_pct = float(data.get("discount_pct", 0) or 0)
        rating = float(data.get("rating")) if data.get("rating") else None
        product_url = data.get("product_url", "").strip() or None
        affiliate_url = data.get("affiliate_url", "").strip() or None
        seller_name = data.get("seller_name", "").strip() or None
        seller_reputation = data.get("seller_reputation", "").strip() or None
        image_url = data.get("image_url", "").strip() or None
        reviews_count = int(data.get("reviews_count")) if data.get("reviews_count") else None
        sales_count = int(data.get("sales_count")) if data.get("sales_count") else None
        free_shipping = 1 if data.get("free_shipping") else 0
        score = float(data.get("score", 0) or 0)

        conn = get_db_connection()
        cursor = conn.execute(
            """INSERT OR REPLACE INTO products (
                user_id, marketplace, external_id, title, category, price,
                original_price, discount_pct, rating, product_url,
                affiliate_url, seller_name, seller_reputation,
                free_shipping, image_url, reviews_count, sales_count,
                score, status, live_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ativo')""",
            (current_user.id, marketplace, external_id, title, category, price,
             None, discount_pct, rating, product_url,
             affiliate_url, seller_name, seller_reputation,
             free_shipping, image_url, reviews_count, sales_count,
             score, "candidato")
        )
        conn.commit()
        product_id = cursor.lastrowid
        conn.close()

        return jsonify({
            "success": True,
            "product_id": product_id,
            "message": "Produto salvo com sucesso!"
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400
