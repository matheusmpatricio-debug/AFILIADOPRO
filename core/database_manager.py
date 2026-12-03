"""database_manager.py - acesso ao SQLite de forma padronizada.

O schema e criado/evoluido por core.migrations (fonte unica, idempotente).
Este modulo apenas abre a conexao e expoe operacoes com contrato claro.
"""
import os
import sqlite3
from datetime import datetime

from core.migrations import run_migrations

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "database", "afiliadopro.db")


class DatabaseManager:
    def __init__(self, db_path=DB_PATH):
        self.db_path = db_path
        self._ensure_dir()
        self.conn = sqlite3.connect(db_path, timeout=10)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        run_migrations(db_path)

    def _ensure_dir(self):
        d = os.path.dirname(self.db_path)
        if d and not os.path.exists(d):
            os.makedirs(d)

    # ---------- products ----------
    def recently_posted_offers(self, days=15):
        """Pares (marketplace, external_id) postados nos últimos `days` dias.

        Usa a data efetiva do post (publicado se houver, senão o agendado).
        Normaliza o 'T' do ISO para comparar com o `datetime()` do SQLite.
        """
        try:
            dias = int(days)
        except (TypeError, ValueError):
            dias = 15
        cur = self.conn.execute(
            "SELECT DISTINCT pr.marketplace AS marketplace, "
            "       pr.external_id AS external_id "
            "FROM posts p JOIN products pr ON pr.id = p.product_id "
            "WHERE COALESCE(p.published_at, p.scheduled_at) IS NOT NULL "
            "AND REPLACE(COALESCE(p.published_at, p.scheduled_at), 'T', ' ') "
            ">= datetime('now', ?)",
            (f"-{dias} days",),
        )
        return {(r["marketplace"], r["external_id"]) for r in cur.fetchall()}

    def has_post_on_date(self, product_id, day_start=None):
        """True se o produto já tem post no dia corrente (qualquer canal)."""
        if day_start is None:
            day_start = "start of day"
        cur = self.conn.execute(
            "SELECT 1 FROM posts WHERE product_id=? "
            "AND COALESCE(published_at, scheduled_at) IS NOT NULL "
            "AND REPLACE(COALESCE(published_at, scheduled_at), 'T', ' ') "
            ">= datetime('now', 'localtime', ?) LIMIT 1",
            (product_id, day_start),
        )
        return cur.fetchone() is not None

    def upsert_product(self, product):
        """Insere ou atualiza por (marketplace, external_id).

        Nao usa INSERT OR REPLACE: isso apagaria a linha e perderia
        referencias/auditoria. Usa ON CONFLICT DO UPDATE.
        """
        cols = [
            "marketplace", "external_id", "title", "category", "price", "original_price",
            "discount_pct", "rating", "reviews_count", "sales_count", "seller_name",
            "seller_reputation", "free_shipping", "product_url", "affiliate_url",
            "short_code", "score", "status", "live_status",
        ]
        none_defaults = {"status": "candidato", "live_status": "ativo"}
        vals = [product.get(k) if product.get(k) is not None else none_defaults.get(k, None)
                for k in cols]
        ph = ",".join(["?"] * len(cols))
        sets = ", ".join(f"{c}=excluded.{c}" for c in cols)
        sets += ", updated_at=datetime('now')"
        sql = (f"INSERT INTO products ({', '.join(cols)}) VALUES ({ph}) "
               f"ON CONFLICT(marketplace, external_id) DO UPDATE SET {sets}")
        cur = self.conn.execute(sql, vals)
        self.conn.commit()
        return cur.lastrowid

    def get_product_id(self, marketplace, external_id):
        row = self.conn.execute(
            "SELECT id FROM products WHERE marketplace=? AND external_id=?",
            (marketplace, external_id),
        ).fetchone()
        return row["id"] if row else None

    def affiliate_url_for_post(self, external_post_id):
        """Link de afiliado oficial do produto vinculado ao post.

        `external_post_id` e o id da midia no canal (Instagram/Telegram).
        Fonte unica: `posts.external_post_id` -> `products.affiliate_url`.
        Sem post, sem produto ou sem link oficial -> None (nunca link inventado).
        """
        mid = str(external_post_id or "").strip()
        if not mid:
            return None
        row = self.conn.execute(
            "SELECT pr.affiliate_url AS affiliate_url "
            "FROM posts p JOIN products pr ON pr.id = p.product_id "
            "WHERE p.external_post_id = ? "
            "ORDER BY p.id DESC LIMIT 1",
            (mid,),
        ).fetchone()
        if not row:
            return None
        return (row["affiliate_url"] or "").strip() or None


    def get_approved_products(self, min_score=75):
        cur = self.conn.execute(
            "SELECT * FROM products WHERE status IN ('aprovado','publicado') AND score >= ? ORDER BY score DESC",
            (min_score,))
        return [dict(r) for r in cur.fetchall()]

    def save_product(self, product):
        self.upsert_product(product)

    # ---------- posts ----------
    def save_post(self, post):
        """Insere ou atualiza um post pelo id (sem apagar a linha)."""
        cols = ["id", "product_id", "channel", "caption", "media_path",
                "scheduled_at", "published_at", "external_post_id", "status",
                "error_message"]
        post = {"status": "agendado", **post}
        vals = [post.get(k) for k in cols]
        ph = ",".join(["?"] * len(cols))
        sets = ", ".join(f"{c}=excluded.{c}" for c in cols if c != "id")
        sql = (f"INSERT INTO posts ({', '.join(cols)}) VALUES ({ph}) "
               f"ON CONFLICT(id) DO UPDATE SET {sets}")
        self.conn.execute(sql, vals)
        self.conn.commit()

    def save_comment(self, comment):
        """Insere ou atualiza um comentario.

        A unicidade do comentario do Instagram e garantida pelo indice
        ux_comments_ig; se o mesmo comment_id chegar de outro post_id, o
        conflito e resolvido atualizando a linha existente.
        """
        cols = ["id", "post_id", "instagram_comment_id", "username", "user_id", "text",
                "keyword_detected", "replied", "reply_text", "dm_sent"]
        vals = [comment.get(k) for k in cols]
        ph = ",".join(["?"] * len(cols))
        sets = ", ".join(f"{c}=excluded.{c}" for c in cols if c != "id")
        sql = (f"INSERT INTO comments ({', '.join(cols)}) VALUES ({ph}) "
               f"ON CONFLICT(id) DO UPDATE SET {sets}")
        try:
            self.conn.execute(sql, vals)
            self.conn.commit()
        except sqlite3.IntegrityError:
            # mesmo instagram_comment_id em outro post: atualiza a existente
            row = self.conn.execute(
                "SELECT id FROM comments WHERE instagram_comment_id=?",
                (comment.get("instagram_comment_id"),),
            ).fetchone()
            if not row:
                raise
            comment["id"] = row["id"]
            self.conn.execute(sql, [comment.get(k) for k in cols])
            self.conn.commit()

    # ---------- logs ----------
    def log(self, level, module, message):
        self.conn.execute(
            "INSERT INTO logs (level, module, message) VALUES (?,?,?)",
            (level, module, message),
        )
        self.conn.commit()

    def close(self):
        self.conn.close()
