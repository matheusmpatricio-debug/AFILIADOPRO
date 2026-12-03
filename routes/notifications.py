"""Rotas de notificações."""
import sqlite3
import os
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required

notifications_bp = Blueprint("notifications", __name__, url_prefix="/notifications")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db_path = os.path.join(BASE_DIR, "database", "afiliadopro.db")


def get_db_connection():
    """Cria conexão com o banco de dados SQLite."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def get_all_notifications():
    """Busca todas as notificações."""
    conn = get_db_connection()
    cursor = conn.execute(
        "SELECT id, username, message, created_at as timestamp, is_read FROM notifications ORDER BY created_at DESC"
    )
    notifications = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return notifications


def get_unread_count():
    """Conta notificações não lidas."""
    conn = get_db_connection()
    cursor = conn.execute("SELECT COUNT(*) FROM notifications WHERE is_read = 0")
    count = cursor.fetchone()[0]
    conn.close()
    return count


def mark_notification_read(notification_id):
    """Marca notificação como lida."""
    conn = get_db_connection()
    conn.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notification_id,))
    conn.commit()
    conn.close()


def mark_all_read():
    """Marca todas as notificações como lidas."""
    conn = get_db_connection()
    conn.execute("UPDATE notifications SET is_read = 1")
    conn.commit()
    conn.close()


@notifications_bp.route("/")
@login_required
def index():
    """Página de notificações."""
    notifications = get_all_notifications()
    unread_count = get_unread_count()
    return render_template("notifications/index.html", notifications=notifications, unread_count=unread_count)


@notifications_bp.route("/mark-read/<int:notification_id>", methods=["POST"])
@login_required
def mark_read(notification_id):
    """Marca notificação como lida."""
    mark_notification_read(notification_id)
    flash("Notificação marcada como lida.", "success")
    return redirect(url_for("notifications.index"))


@notifications_bp.route("/mark-all-read", methods=["POST"])
@login_required
def mark_all_read_route():
    """Marca todas as notificações como lidas."""
    mark_all_read()
    flash("Todas as notificações marcadas como lidas.", "success")
    return redirect(url_for("notifications.index"))
