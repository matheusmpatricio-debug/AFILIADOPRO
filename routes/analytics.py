"""Rotas de analytics."""
import sqlite3
import os
from flask import Blueprint, render_template, jsonify
from flask_login import login_required

analytics_bp = Blueprint("analytics", __name__, url_prefix="/analytics")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db_path = os.path.join(BASE_DIR, "database", "afiliadopro.db")


def get_db_connection():
    """Cria conexão com o banco de dados SQLite."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def get_stats():
    """Obtém estatísticas gerais."""
    try:
        conn = get_db_connection()
        cursor = conn.execute("SELECT COUNT(*) as count FROM products")
        products_count = cursor.fetchone()[0]

        cursor = conn.execute("SELECT COUNT(*) as count FROM sales")
        sales_count = cursor.fetchone()[0]

        cursor = conn.execute("SELECT COALESCE(SUM(revenue), 0) as total FROM sales")
        total_revenue = cursor.fetchone()[0]

        conn.close()

        return {
            "products_count": products_count,
            "sales_count": sales_count,
            "total_revenue": total_revenue
        }
    except Exception:
        return {
            "products_count": 0,
            "sales_count": 0,
            "total_revenue": 0
        }


def get_top_products(limit=5):
    """Obtém produtos mais vendidos."""
    try:
        conn = get_db_connection()
        cursor = conn.execute(
            "SELECT p.title, p.price, COUNT(s.id) as sales_count, COALESCE(SUM(s.revenue), 0) as revenue "
            "FROM products p "
            "LEFT JOIN sales s ON p.id = s.product_id "
            "GROUP BY p.id "
            "ORDER BY sales_count DESC "
            "LIMIT ?",
            (limit,)
        )
        products = []
        for row in cursor.fetchall():
            product = dict(row)
            product["conversion_rate"] = 0.0
            products.append(product)
        conn.close()
        return products
    except Exception:
        return []


@analytics_bp.route("/")
@login_required
def index():
    """Página de analytics."""
    stats = get_stats()
    top_products = get_top_products()
    return render_template("analytics/index.html", stats=stats, top_products=top_products)


@analytics_bp.route("/api/stats")
@login_required
def api_stats():
    """API de estatísticas."""
    stats = get_stats()
    top_products = get_top_products()
    return jsonify({
        "stats": stats,
        "top_products": top_products
    })
