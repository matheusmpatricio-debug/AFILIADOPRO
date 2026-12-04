-- ============================================================
-- AfiliadoPro — schema SQLite (fonte única da verdade)
-- Este arquivo e idempotente: pode ser executado quantas vezes for
-- (CREATE ... IF NOT EXISTS). Nao usa DROP TABLE — para recriar o
-- banco, apague o arquivo database/afiliadopro.db.
-- A criacao tambem e feita por core/migrations.py (mesmas definicoes).
-- ============================================================

-- ============================================================
-- USERS TABLE (for authentication)
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT,
    password TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============================================================
-- NOTIFICATIONS TABLE
-- ============================================================
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    message TEXT NOT NULL,
    is_read INTEGER DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============================================================
-- SETTINGS TABLE (for API credentials and configuration)
-- ============================================================
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);

-- ============================================================
-- PRODUCTS TABLE (must be before tables that reference it)
-- ============================================================
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    marketplace TEXT NOT NULL,                 -- ML / SHOPEE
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
    status TEXT NOT NULL DEFAULT 'candidato',  -- candidato|aprovado|publicado|arquivado|sem_estoque|removido|preco_alterado
    live_status TEXT NOT NULL DEFAULT 'ativo',      -- ativo|sem_estoque|removido|preco_alterado
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (marketplace, external_id)
);

-- ============================================================
-- REELS TABLE (for scheduled reels publication)
-- ============================================================
CREATE TABLE IF NOT EXISTS reels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_url TEXT NOT NULL,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    caption TEXT,
    cover_url TEXT,
    hashtags TEXT,
    scheduled_at TEXT,
    status TEXT NOT NULL DEFAULT 'pending',  -- pending|published|failed|cancelled
    external_post_id TEXT,
    error TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============================================================
-- SALES TABLE
-- ============================================================
CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER REFERENCES products(id),
    revenue REAL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============================================================
-- PRODUCT_IMAGES TABLE
-- ============================================================
CREATE TABLE IF NOT EXISTS product_images (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    original_url TEXT,
    local_path TEXT,
    art_path TEXT,
    type TEXT NOT NULL DEFAULT 'original',  -- original|arte_feed|arte_story|arte_telegram
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============================================================
-- POSTS TABLE
-- ============================================================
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
);

-- ============================================================
-- COMMENTS TABLE (for Instagram integration)
-- ============================================================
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
);

-- ============================================================
-- PRICE HISTORY TABLE
-- ============================================================
CREATE TABLE IF NOT EXISTS price_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    marketplace TEXT NOT NULL,
    price REAL NOT NULL,
    checked_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============================================================
-- SCHEDULED POSTS TABLE (for queue-based publishing)
-- ============================================================
CREATE TABLE IF NOT EXISTS scheduled_posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    media_url TEXT NOT NULL,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    caption TEXT,
    media_type TEXT NOT NULL DEFAULT 'FEED',  -- FEED|REEL|STORY
    scheduled_at TEXT,
    status TEXT NOT NULL DEFAULT 'pending',   -- pending|published|failed|cancelled
    error TEXT,
    external_post_id TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============================================================
-- SCHEDULE SLOTS TABLE
-- ============================================================
CREATE TABLE IF NOT EXISTS schedule_slots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel TEXT NOT NULL,
    weekday INTEGER NOT NULL,               -- 0=seg, 6=dom
    hour REAL NOT NULL,
    performance_score REAL NOT NULL DEFAULT 0
);

-- ============================================================
-- METRICS TABLE
-- ============================================================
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
);

-- ============================================================
-- ALERTS TABLE
-- ============================================================
CREATE TABLE IF NOT EXISTS alertas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    tipo TEXT NOT NULL,
    mensagem TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============================================================
-- LOGS TABLE
-- ============================================================
CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    level TEXT NOT NULL,
    module TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============================================================
-- INDICES
-- ============================================================
CREATE INDEX IF NOT EXISTS idx_products_marketplace_external ON products(marketplace, external_id);
CREATE INDEX IF NOT EXISTS idx_products_status ON products(status);
CREATE INDEX IF NOT EXISTS idx_products_live_status ON products(live_status);
CREATE INDEX IF NOT EXISTS idx_products_created ON products(created_at);
CREATE INDEX IF NOT EXISTS idx_products_short_code ON products(short_code);
CREATE INDEX IF NOT EXISTS idx_posts_schedule ON posts(scheduled_at);
CREATE INDEX IF NOT EXISTS idx_posts_status ON posts(published);
CREATE INDEX IF NOT EXISTS idx_alertas_product ON alertas(product_id);
CREATE INDEX IF NOT EXISTS idx_alertas_created ON alertas(created_at);
CREATE INDEX IF NOT EXISTS idx_reels_status ON reels(status);
CREATE INDEX IF NOT EXISTS idx_reels_scheduled ON reels(scheduled_at);

-- Um comentario do Instagram so pode ser registrado uma vez.
CREATE UNIQUE INDEX IF NOT EXISTS ux_comments_ig
    ON comments(comment_id)
    WHERE comment_id IS NOT NULL;