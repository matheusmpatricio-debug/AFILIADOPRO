"""Rotas de monitoramento e resposta automática de comentários."""
import sqlite3
import os
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required

comments_bp = Blueprint("comments", __name__, url_prefix="/comments")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db_path = os.path.join(BASE_DIR, "database", "afiliadopro.db")


def get_db_connection():
    """Cria conexão com o banco de dados SQLite."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def get_comments(filter_status="all", limit=50):
    """Busca comentários com filtro."""
    conn = get_db_connection()

    if filter_status == "pending":
        where = "WHERE c.replied = 0 AND c.dm_sent = 0"
    elif filter_status == "replied":
        where = "WHERE c.replied = 1"
    elif filter_status == "dm_failed":
        where = "WHERE c.replied = 0 AND c.dm_sent = 0 AND c.alert = 'sem_link_oficial'"
    else:
        where = ""

    query = f"""
        SELECT c.*, p.caption, p.external_post_id, pr.title as product_name, pr.affiliate_url
        FROM comments c
        LEFT JOIN posts p ON p.id = c.post_id
        LEFT JOIN products pr ON pr.id = p.product_id
        {where}
        ORDER BY c.created_at DESC
        LIMIT ?
    """
    cursor = conn.execute(query, (limit,))
    comments = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return comments


def get_comment_stats():
    """Estatísticas de comentários."""
    conn = get_db_connection()
    cursor = conn.execute("""
        SELECT
            COUNT(*) as total,
            SUM(CASE WHEN replied = 1 THEN 1 ELSE 0 END) as replied,
            SUM(CASE WHEN dm_sent = 1 THEN 1 ELSE 0 END) as dm_sent,
            SUM(CASE WHEN replied = 0 AND dm_sent = 0 THEN 1 ELSE 0 END) as pending
        FROM comments
    """)
    stats = dict(cursor.fetchone())
    conn.close()
    return stats


@comments_bp.route("/")
@login_required
def index():
    """Página de monitoramento de comentários."""
    filter_status = request.args.get("filter", "all")
    comments = get_comments(filter_status)
    stats = get_comment_stats()
    return render_template("comments/index.html", comments=comments, stats=stats, filter=filter_status)


@comments_bp.route("/api/list")
@login_required
def api_list():
    """API para listar comentários (para polling/HTMX)."""
    filter_status = request.args.get("filter", "all")
    comments = get_comments(filter_status)
    return jsonify({"comments": comments})


@comments_bp.route("/<int:comment_id>/respond", methods=["POST"])
@login_required
def respond_comment(comment_id):
    """Responder manualmente a um comentário."""
    reply_text = request.form.get("reply_text", "").strip()

    if not reply_text:
        flash("Resposta não pode ser vazia.", "error")
        return redirect(url_for("comments.index"))

    conn = get_db_connection()
    try:
        conn.execute(
            "UPDATE comments SET reply_text = ?, replied = 1, dm_sent = 1 WHERE id = ?",
            (reply_text, comment_id)
        )
        conn.commit()
        flash("Comentário respondido com sucesso!", "success")
    except Exception as e:
        flash(f"Erro ao responder: {str(e)}", "error")
    finally:
        conn.close()

    return redirect(url_for("comments.index"))


@comments_bp.route("/settings", methods=["GET", "POST"])
@login_required
def auto_response_settings():
    """Configurações de resposta automática."""
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from routes.settings import get_setting, save_setting

    if request.method == "POST":
        auto_enabled = 1 if request.form.get("auto_enabled") else 0
        keywords = request.form.get("keywords", "QUERO,EU QUERO,LINK,GOSTARIA,QUERO O,MANDA,ME MANDA")
        public_responses = request.form.get("public_responses", "")
        private_replies = request.form.get("private_replies", "")
        no_link_msg = request.form.get("no_link_msg", "Confira as ofertas fixadas no perfil! 💜")

        # Salvar configurações na tabela settings
        try:
            save_setting("AUTO_RESPONDER_ENABLED", str(auto_enabled))
            save_setting("AUTO_KEYWORDS", keywords)
            save_setting("AUTO_PUBLIC_RESPONSES", public_responses)
            save_setting("AUTO_PRIVATE_REPLIES", private_replies)
            save_setting("AUTO_NO_LINK_MSG", no_link_msg)
            flash("Configurações salvas!", "success")
        except Exception as e:
            flash(f"Erro: {str(e)}", "error")

        return redirect(url_for("comments.auto_response_settings"))

    # GET - carregar configurações da tabela settings
    auto_enabled = 1 if get_setting("AUTO_RESPONDER_ENABLED") == "1" else 0
    keywords = get_setting("AUTO_KEYWORDS") or "QUERO,EU QUERO,LINK,GOSTARIA,QUERO O,MANDA,ME MANDA"
    public_responses = get_setting("AUTO_PUBLIC_RESPONSES") or "Te mandei o link no direct! 🚀\nJá enviei o link pra você no privado. 📩\nLink no direct! 💜\nVou te mandar o link direto no direct! 💜\nMandei o link no privado, verificaaa! ✨"
    private_replies = get_setting("AUTO_PRIVATE_REPLIES") or "Oh, beleza! Segue o link do produto: \nTô enviando o link pra você agora: \nAqui está o link que você pediu: \nClaro! Vou mandar o link no direct: "
    no_link_msg = get_setting("AUTO_NO_LINK_MSG") or "Confira as ofertas fixadas no perfil! 💜"

    config = {
        "auto_enabled": auto_enabled,
        "keywords": keywords.split(",") if keywords else [],
        "public_responses": public_responses,
        "private_replies": private_replies,
        "no_link_msg": no_link_msg,
    }

    return render_template("comments/settings.html", config=config)