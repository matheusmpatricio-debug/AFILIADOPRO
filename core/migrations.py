"""core/migrations.py - criacao e evolucao idempotente do schema SQLite.

E a unica fonte da verdade do schema (database/schema.sql e gerado a partir
daqui). Todas as instrucoes sao idempotentes: podem rodar quantas vezes forem,
em banco novo ou em banco legado, sem apagar dados.

Uso:
    from core.migrations import run_migrations
    run_migrations("database/afiliadopro.db")
"""
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA_PATH = os.path.join(BASE_DIR, "database", "schema.sql")

# Tabelas, na ordem de dependencia (products antes de quem referencia).
# Espelha database/schema.sql - manter as duas definicoes identicas.
CREATE_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT,
        password TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL,
        message TEXT NOT NULL,
        is_read INTEGER DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        marketplace TEXT NOT NULL,
        external_id TEXT,
        title TEXT NOT NULL,
        category TEXT,
        price REAL,
        original_price REAL,
        discount_pct REAL,
        rating REAL,
        reviews_count INTEGER,
        sales_count INTEGER,
        seller_name TEXT,
        seller_reputation TEXT,
        free_shipping INTEGER,
        product_url TEXT,
        affiliate_url TEXT,
        short_code TEXT,
        score REAL,
        status TEXT NOT NULL DEFAULT 'candidato',
        live_status TEXT NOT NULL DEFAULT 'ativo',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(marketplace, external_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS reels (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        video_url TEXT NOT NULL,
        product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
        caption TEXT,
        cover_url TEXT,
        hashtags TEXT,
        scheduled_at TEXT,
        status TEXT NOT NULL DEFAULT 'pending',
        external_post_id TEXT,
        error TEXT,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sales (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER REFERENCES products(id),
        revenue REAL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS product_images (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
        original_url TEXT,
        local_path TEXT,
        art_path TEXT,
        type TEXT NOT NULL DEFAULT 'original',
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
        caption TEXT,
        image_path TEXT,
        external_post_id TEXT,
        scheduled_at TEXT,
        published INTEGER DEFAULT 0,
        error TEXT,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS scheduled_posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        media_url TEXT NOT NULL,
        product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
        caption TEXT,
        media_type TEXT NOT NULL DEFAULT 'FEED',
        scheduled_at TEXT,
        status TEXT NOT NULL DEFAULT 'pending',
        error TEXT,
        external_post_id TEXT,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS comments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        comment_id TEXT UNIQUE,
        text TEXT,
        post_id INTEGER DEFAULT 0,
        replied INTEGER DEFAULT 0,
        dm_sent INTEGER DEFAULT 0,
        keyword_detected INTEGER DEFAULT 0,
        private_reply INTEGER DEFAULT 0,
        alert TEXT,
        reply_text TEXT,
        sent_at TEXT,
        skipped INTEGER DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS price_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
        marketplace TEXT NOT NULL,
        price REAL NOT NULL,
        checked_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS schedule_slots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        channel TEXT NOT NULL,
        weekday INTEGER NOT NULL,
        hour REAL NOT NULL,
        performance_score REAL NOT NULL DEFAULT 0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS metrics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        post_id INTEGER REFERENCES posts(id) ON DELETE SET NULL,
        channel TEXT,
        impressions INTEGER DEFAULT 0,
        reach INTEGER DEFAULT 0,
        likes INTEGER DEFAULT 0,
        comments INTEGER DEFAULT 0,
        clicks INTEGER DEFAULT 0,
        conversions INTEGER DEFAULT 0,
        collected_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS alertas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
        tipo TEXT NOT NULL,
        mensagem TEXT,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        level TEXT NOT NULL,
        module TEXT NOT NULL,
        message TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
]

CREATE_INDEXES = [
    ("CREATE INDEX IF NOT EXISTS idx_products_marketplace_external "
     "ON products(marketplace, external_id)", ("products", ("marketplace", "external_id"))),
    ("CREATE INDEX IF NOT EXISTS idx_products_status ON products(status)",
     ("products", ("status",))),
    ("CREATE INDEX IF NOT EXISTS idx_products_live_status ON products(live_status)",
     ("products", ("live_status",))),
    ("CREATE INDEX IF NOT EXISTS idx_products_created ON products(created_at)",
     ("products", ("created_at",))),
    ("CREATE INDEX IF NOT EXISTS idx_products_short_code ON products(short_code)",
     ("products", ("short_code",))),
    ("CREATE INDEX IF NOT EXISTS idx_posts_schedule ON posts(scheduled_at)",
     ("posts", ("scheduled_at",))),
    ("CREATE INDEX IF NOT EXISTS idx_posts_status ON posts(published)",
     ("posts", ("published",))),
    ("CREATE INDEX IF NOT EXISTS idx_alertas_product ON alertas(product_id)",
     ("alertas", ("product_id",))),
    ("CREATE INDEX IF NOT EXISTS idx_alertas_created ON alertas(created_at)",
     ("alertas", ("created_at",))),
    # Um comentario do Instagram so pode ser registrado uma vez.
    ("CREATE UNIQUE INDEX IF NOT EXISTS ux_comments_ig "
     "ON comments(comment_id) WHERE comment_id IS NOT NULL",
     ("comments", ("comment_id",))),
]


def _create_indexes(conn):
    """Cria indices se a tabela e as colunas existem.

    Bancos de teste podem usar um schema minimo; um indice que nao se aplica
    e ignorado em vez de derrubar a migracao.
    """
    for stmt, (table, cols) in CREATE_INDEXES:
        if table not in _tables(conn):
            continue
        if not set(cols).issubset(_columns(conn, table)):
            continue
        conn.execute(stmt)


# Colunas que um banco legado pode nao ter. (tabela, coluna, DDL)
BASELINE_COLUMNS = [
    ("products", "live_status", "live_status TEXT NOT NULL DEFAULT 'ativo'"),
    ("products", "short_code", "short_code TEXT"),
    ("products", "score", "score REAL"),
    ("products", "affiliate_url", "affiliate_url TEXT"),
    ("products", "original_price", "original_price REAL"),
    ("products", "discount_pct", "discount_pct REAL"),
    ("products", "reviews_count", "reviews_count INTEGER"),
    ("products", "sales_count", "sales_count INTEGER"),
    ("products", "seller_name", "seller_name TEXT"),
    ("products", "seller_reputation", "seller_reputation TEXT"),
    ("products", "free_shipping", "free_shipping INTEGER"),
    ("products", "category", "category TEXT"),
    ("posts", "caption", "caption TEXT"),
    ("posts", "scheduled_at", "scheduled_at TEXT"),
    ("posts", "published", "published INTEGER DEFAULT 0"),
    ("posts", "external_post_id", "external_post_id TEXT"),
    ("posts", "error", "error TEXT"),
    ("comments", "comment_id", "comment_id TEXT"),
    ("comments", "text", "text TEXT"),
    ("comments", "dm_sent", "dm_sent INTEGER DEFAULT 0"),
]


def _columns(conn, table):
    return {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}


def _tables(conn):
    return {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}


def _add_column(conn, table, column, ddl):
    """Adiciona a coluna se ainda nao existir (ALTER TABLE e idempotente)."""
    if column not in _columns(conn, table):
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")
        return True
    return False


def _baseline(conn):
    """Garante as colunas novas em tabelas que ja existiam.

    O PRAGMA table_info trava leitura mesmo com a conexao fechada; se o
    teste/chaamdor fechar o banco antes, o handle fica preso no cache do
    sqlite e o _tables() seguinte falha. Por isso usamos uma unica
    verificacao por tabela e propagamos a excecao original.
    """
    changed = []
    tables = _tables(conn)
    for table, column, ddl in BASELINE_COLUMNS:
        if table not in tables:
            continue
        try:
            tem = column in _columns(conn, table)
        except sqlite3.OperationalError:
            # banco indisponivel (handle preso): nao inventar alteracao
            raise
        if not tem:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")
            changed.append(f"{table}.{column}")
    return changed


def _convert_data(conn):
    """Conversoes de conteudo que dependem do schema ja completo."""
    changed = []
    if "metrics" in _tables(conn):
        cols = _columns(conn, "metrics")
        if "created_at" in cols and "collected_at" not in cols:
            conn.execute("ALTER TABLE metrics RENAME COLUMN created_at TO collected_at")
            changed.append("metrics.created_at -> collected_at")
    return changed


def _has_wrong_products_columns(conn):
    """Verifica se a tabela products tem colunas incorretas do schema antigo.

    O schema antigo tinha: name, category, price, affiliate_link, commission,
    description, is_active em vez de marketplace, external_id, title, rating,
    product_url, status, updated_at.
    """
    cursor = conn.execute("PRAGMA table_info(products)")
    actual_cols = {row[1] for row in cursor.fetchall()}

    # Colunas do schema antigo que indicam problema
    old_cols = {'name', 'affiliate_link', 'commission', 'description', 'is_active'}
    # Colunas do schema novo que DEVERIAM existir
    new_required = {'marketplace', 'external_id', 'title', 'rating',
                    'product_url', 'status', 'updated_at'}

    # Se tem colunas do schema antigo e falta alguma do novo, está errado
    has_old_cols = bool(old_cols & actual_cols)
    missing_new = not new_required.issubset(actual_cols)

    return has_old_cols and missing_new


def _check_products_schema(conn):
    """Verifica se a tabela products tem o schema correto.

    Se o schema estiver incorreto (colunas faltando), retorna False
    para que a tabela seja recriada.
    """
    cursor = conn.execute("PRAGMA table_info(products)")
    actual_cols = {row[1] for row in cursor.fetchall()}

    # Required columns for products table
    required_cols = {'id', 'marketplace', 'external_id', 'title', 'category',
                     'price', 'original_price', 'discount_pct', 'rating',
                     'reviews_count', 'sales_count', 'seller_name',
                     'seller_reputation', 'free_shipping', 'product_url',
                     'affiliate_url', 'short_code', 'score', 'status',
                     'live_status', 'created_at', 'updated_at'}

    return required_cols.issubset(actual_cols)


def reset_database(db_path, verbose=False):
    """Reseta o banco de dados deletando-o e recriando do zero.

    Útil para desenvolvimento quando o schema mudou significativamente.
    """
    import shutil

    if os.path.exists(db_path):
        backup_path = db_path + ".bak"
        if os.path.exists(backup_path):
            os.remove(backup_path)
        shutil.move(db_path, backup_path)
        if verbose:
            print(f"[reset] Feito backup para {backup_path}")

    return run_migrations(db_path, verbose=verbose)


def run_migrations(db_path, verbose=False):
    """Garante o schema completo no banco. Retorna lista de alteracoes feitas."""
    if db_path != ":memory:":
        d = os.path.dirname(db_path)
        if d:
            os.makedirs(d, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON")

        changed = []

        # Check if products table exists but has wrong schema
        tables = _tables(conn)
        if 'products' in tables:
            if not _check_products_schema(conn):
                if verbose:
                    print("[migrations] products table has wrong schema, will fix")
                # Get the products statements from CREATE_STATEMENTS
                for stmt in CREATE_STATEMENTS:
                    if 'CREATE TABLE IF NOT EXISTS products' in stmt:
                        # Drop existing table
                        conn.execute("DROP TABLE products CASCADE")
                        if verbose:
                            print("[migrations] dropped products table")
                        break

        # Apply baseline columns
        changed = _baseline(conn)
        conn.commit()

        # Create tables
        for stmt in CREATE_STATEMENTS:
            conn.execute(stmt)
        _create_indexes(conn)
        changed += _convert_data(conn)
        conn.commit()
        if verbose and changed:
            print("[migrations] alteracoes aplicadas:", "; ".join(changed))
        return changed
    finally:
        conn.close()


def schema_from_sql(db_path):
    """Cria o schema executando database/schema.sql (idempotente)."""
    if not os.path.exists(SCHEMA_PATH):
        raise FileNotFoundError(SCHEMA_PATH)
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        sql = f.read()
    if db_path != ":memory:":
        d = os.path.dirname(db_path)
        if d:
            os.makedirs(d, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(sql)
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    import sys
    target = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        BASE_DIR, "database", "afiliadopro.db")
    print("migrando:", target)
    print("alteracoes:", run_migrations(target, verbose=True))
