"""Rotas do Dashboard."""
import sqlite3
import os
from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user

dashboard_bp = Blueprint('dashboard', __name__, url_prefix='')

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db_path = os.path.join(BASE_DIR, 'database', 'afiliadopro.db')


def get_recent_comments(limit=5):
    """Busca comentários recentes da tabela de comentários."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.execute(
        'SELECT id, comment_id, text, post_id, replied, dm_sent, keyword_detected, created_at FROM comments ORDER BY created_at DESC LIMIT ?',
        (limit,)
    )
    comments = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return comments


def get_pending_count():
    """Conta comentários pendentes."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.execute(
        "SELECT COUNT(*) as count FROM comments WHERE replied = 0 AND dm_sent = 0 AND skipped = 0"
    )
    result = cursor.fetchone()
    conn.close()
    return result['count'] if result else 0


@dashboard_bp.route('/dashboard')
@login_required
def index():
    """Página principal do dashboard."""
    recent_comments = get_recent_comments(5)
    pending_count = get_pending_count()
    return render_template('dashboard/index.html', comments=recent_comments, pending_count=pending_count)


@dashboard_bp.route('/api/pending-count')
@login_required
def api_pending_count():
    """API para obter contagem de comentários pendentes."""
    return jsonify({'count': get_pending_count()})