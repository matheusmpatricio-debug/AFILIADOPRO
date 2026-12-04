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
    """API de estatísticas para HTMX."""
    stats = get_stats()

    # Return HTML for HTMX to swap
    return f'''
    <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div id="stats-card-products" class="bg-gray-800 rounded-lg p-4">
            <div class="flex items-center">
                <div class="flex-shrink-2 bg-primary rounded-md p-2">
                    <svg class="h-5 w-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 3h2l.4 2M7 13h10l4-8H5.4M7 13L5.4 5M7 13l2 9h6l2-9"/>
                    </svg>
                </div>
                <div class="ml-3 w-0 flex-1">
                    <dl>
                        <dt class="text-xs font-medium text-gray-400 truncate">Produtos Cadastrados</dt>
                        <dd class="text-lg font-medium text-white">{stats['products_count']}</dd>
                    </dl>
                </div>
            </div>
        </div>

        <div id="stats-card-sales" class="bg-gray-800 rounded-lg p-4">
            <div class="flex items-center">
                <div class="flex-shrink-2 bg-primary rounded-md p-2">
                    <svg class="h-5 w-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8c-2.21 0-4-1.79-4-4s1.79-4 4-4 4 1.79 4 4-1.79 4-4 4zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-1.5C17 12.17 12.33 12 12 12z"/>
                    </svg>
                </div>
                <div class="ml-3 w-0 flex-1">
                    <dl>
                        <dt class="text-xs font-medium text-gray-400 truncate">Total de Vendas</dt>
                        <dd class="text-lg font-medium text-white">{stats['sales_count']}</dd>
                    </dl>
                </div>
            </div>
        </div>

        <div id="stats-card-engagement" class="bg-gray-800 rounded-lg p-4">
            <div class="flex items-center">
                <div class="flex-shrink-2 bg-primary rounded-md p-2">
                    <svg class="h-5 w-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 10h.01M12 10h.01M16 10h.01M9 22h6a2 2 0 002-2v-6a2 2 0 00-2-2H9a2 2 0 00-2 2v6a2 2 0 002 2zm8-6v2a2 2 0 01-2 2h-6a2 2 0 01-2-2V4a2 2 0 012-2h6a2 2 0 012 2v2z"/>
                    </svg>
                </div>
                <div class="ml-3 w-0 flex-1">
                    <dl>
                        <dt class="text-xs font-medium text-gray-400 truncate">Engajamento</dt>
                        <dd class="text-lg font-medium text-white">0%</dd>
                    </dl>
                </div>
            </div>
        </div>

        <div id="stats-card-conversion" class="bg-gray-800 rounded-lg p-4">
            <div class="flex items-center">
                <div class="flex-shrink-2 bg-primary rounded-md p-2">
                    <svg class="h-5 w-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4M12 18a8 8 0 10-6-6h4a4 4 0 100-8 8 8 0 00-6 6h.01a7.99 7.99 0 0015.98-.1A8 8 0 0018 10z"/>
                    </svg>
                </div>
                <div class="ml-3 w-0 flex-1">
                    <dl>
                        <dt class="text-xs font-medium text-gray-400 truncate">Taxa de Conversão</dt>
                        <dd class="text-lg font-medium text-white">0%</dd>
                    </dl>
                </div>
            </div>
        </div>
    </div>'''
