"""
Módulo de banco de dados SQLite com modo WAL e transações.

Resistente a desligamento inesperado (queda de energia, fechamento forçado),
com migrações versionadas, backup na inicialização e integridade_check.
Sempre grava estado pendente → concluído na mesma transação da ação externa.
"""

import sqlite3
import shutil
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)

# Versão atual do schema (migrações são SÓ ADITIVAS)
SCHEMA_VERSION = 1

INITIAL_SCHEMA = """
-- Versão do schema do banco
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY
);

-- Produtos: identidade por fonte + ID externo (dedup)
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    source_id TEXT NOT NULL,
    title TEXT NOT NULL,
    store TEXT NOT NULL,
    url TEXT NOT NULL,
    original_price REAL,
    current_price REAL,
    discount_percent REAL DEFAULT 0,
    image_url TEXT,
    commission_rate REAL,
    is_available INTEGER DEFAULT 1,
    first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_price_check TIMESTAMP,
    last_posted_price REAL,
    UNIQUE(source, source_id)
);

-- Publicações: estado de cada postagem por canal
CREATE TABLE IF NOT EXISTS publications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    channel TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pendente',
    scheduled_for TIMESTAMP,
    published_at TIMESTAMP,
    external_id TEXT,
    price_at_publication REAL,
    error_message TEXT,
    approval_approved INTEGER,
    approval_reviewed_at TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(id)
);

-- Posts do Instagram monitorados
CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    instagram_id TEXT NOT NULL UNIQUE,
    product_id INTEGER,
    published_at_instagram TIMESTAMP,
    last_checked TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_comment_seen TEXT,
    check_frequency INTEGER DEFAULT 600,
    queue_position INTEGER,
    is_active INTEGER DEFAULT 1,
    FOREIGN KEY (product_id) REFERENCES products(id)
);

-- Comentários vistos e estado da resposta
CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    instagram_id TEXT NOT NULL UNIQUE,
    post_id INTEGER NOT NULL,
    author_username TEXT,
    text TEXT NOT NULL,
    created_at TIMESTAMP,
    keyword_matched INTEGER DEFAULT 0,
    liked INTEGER DEFAULT 0,
    replied_publicly INTEGER DEFAULT 0,
    dm_sent INTEGER DEFAULT 0,
    dm_sent_at TIMESTAMP,
    reply_text TEXT,
    FOREIGN KEY (post_id) REFERENCES posts(id)
);

-- Notificações (sininho)
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    read INTEGER DEFAULT 0,
    dismissed INTEGER DEFAULT 0
);

-- Estado da fila de verificação (persiste entre execuções)
CREATE TABLE IF NOT EXISTS queue_state (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    queue_name TEXT NOT NULL UNIQUE,
    last_processed_item_id INTEGER,
    pending_items TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Configurações salvas (pares chave-valor)
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Contas de redes sociais e APIs de afiliado
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo TEXT NOT NULL,
    nome TEXT NOT NULL,
    access_token TEXT,
    canal TEXT,
    ativa INTEGER DEFAULT 1,
    configurado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(tipo, nome)
);

-- Índices
CREATE INDEX IF NOT EXISTS idx_products_source_id ON products(source, source_id);
CREATE INDEX IF NOT EXISTS idx_publications_status ON publications(status);
CREATE INDEX IF NOT EXISTS idx_posts_queue ON posts(is_active, queue_position)
    WHERE is_active = 1;
CREATE INDEX IF NOT EXISTS idx_comments_pending ON comments(keyword_matched)
    WHERE keyword_matched = 1 AND (liked = 0 OR replied_publicly = 0 OR dm_sent = 0);
CREATE INDEX IF NOT EXISTS idx_accounts_tipo ON accounts(tipo);

-- Versão inicial
INSERT OR IGNORE INTO schema_version(version) VALUES (1);
"""


def get_project_root() -> Path:
    """Retorna a raiz do projeto (pasta que contém CONFIG/, DATABASE/, etc.)."""
    # Usar o caminho do executável ou cwd
    return Path.cwd()


def get_database_path() -> Path:
    """Retorna o caminho para o banco de dados."""
    db_dir = get_project_root() / "DATABASE"
    db_dir.mkdir(exist_ok=True)
    return db_dir / "afiliados.db"


def get_connection() -> sqlite3.Connection:
    """
    Obtém conexão SQLite com modo WAL e configurações de resistência.

    Configurações:
    - WAL mode: resistência a desligamento inesperado
    - synchronous=NORMAL: equilíbrio segurança/desempenho
    - foreign_keys: integridade referencial
    - busy_timeout: evitar erros de concorrência
    """
    db_path = get_database_path()
    conn = sqlite3.connect(str(db_path), timeout=30.0, isolation_level=None)
    conn.row_factory = sqlite3.Row

    # PRAGMAs de resistência (cada um é autocommit com isolation_level=None)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=30000")

    return conn


def integrity_check() -> tuple[bool, Optional[str]]:
    """
    Verifica integridade do banco na abertura.

    Retorna:
        (ok, mensagem_de_erro_ou_none)
    """
    try:
        conn = get_connection()
        cursor = conn.execute("PRAGMA integrity_check")
        result = cursor.fetchone()
        conn.close()

        if result[0] == "ok":
            return True, None
        else:
            return False, f"Falha de integridade: {result[0]}"
    except Exception as e:
        return False, f"Erro ao verificar integridade: {e}"


def restore_from_backup(backup_dir: Optional[Path] = None) -> bool:
    """
    Restaura o banco a partir do backup mais recente em BACKUPS/.

    Retorna True se sucesso, False se não houver backup.
    """
    if backup_dir is None:
        backup_dir = get_project_root() / "BACKUPS"

    if not backup_dir.exists():
        return False

    backups = sorted(backup_dir.glob("database-*.db"), reverse=True)
    if not backups:
        return False

    latest_backup = backups[0]
    db_path = get_database_path()

    logger.info(f"Restaurando banco a partir de {latest_backup}")
    shutil.copy2(latest_backup, db_path)

    # Limpar arquivos WAL/Shm
    for ext in ["-wal", "-shm"]:
        wal_file = Path(str(db_path) + ext)
        if wal_file.exists():
            wal_file.unlink()

    return True


def backup_database(backup_dir: Optional[Path] = None, keep_count: int = 15) -> Optional[Path]:
    """
    Cria backup do banco com rotação de 15 backups.

    Mantém apenas os `keep_count` backups mais recentes, apaga os antigos.
    """
    if backup_dir is None:
        backup_dir = get_project_root() / "BACKUPS"

    backup_dir.mkdir(exist_ok=True)

    db_path = get_database_path()
    if not db_path.exists():
        logger.warning("Banco não existe, pulando backup")
        return None

    # Checkpoint do WAL antes do backup (resistência)
    try:
        conn = get_connection()
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        conn.close()
    except Exception as e:
        logger.warning(f"Erro no checkpoint WAL: {e}")

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = backup_dir / f"database-{timestamp}.db"

    try:
        shutil.copy2(db_path, backup_path)
        logger.info(f"Backup criado: {backup_path}")
    except Exception as e:
        logger.error(f"Erro ao criar backup: {e}")
        return None

    # Rotação: manter apenas keep_count backups
    backups = sorted(backup_dir.glob("database-*.db"), reverse=True)
    for old_backup in backups[keep_count:]:
        try:
            old_backup.unlink()
            logger.debug(f"Backup antigo removido: {old_backup}")
        except Exception as e:
            logger.warning(f"Erro ao remover backup antigo: {e}")

    return backup_path


def get_schema_version(conn: Optional[sqlite3.Connection] = None) -> int:
    """Retorna a versão atual do schema no banco."""
    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True
    try:
        cursor = conn.execute("SELECT version FROM schema_version LIMIT 1")
        row = cursor.fetchone()
        return row[0] if row else 0
    except sqlite3.OperationalError:
        return 0
    finally:
        if close_conn:
            conn.close()


def init_database() -> bool:
    """
    Inicializa o banco de dados:
    1. Cria diretório DATABASE/ se necessário
    2. Cria banco vazio com schema inicial se não existir
    3. Verifica integridade
    4. Executa migrações pendentes

    Retorna True se sucesso.
    """
    db_path = get_database_path()
    db_path.parent.mkdir(exist_ok=True)

    # Banco não existe: criar do zero
    if not db_path.exists():
        logger.info("Criando banco de dados novo")
        conn = get_connection()
        try:
            with conn:
                conn.executescript(INITIAL_SCHEMA)
            logger.info("Schema inicial criado com sucesso")
            return True
        except Exception as e:
            logger.error(f"Erro ao criar banco: {e}")
            return False
        finally:
            conn.close()

    # Banco existe: verificar integridade
    ok, error = integrity_check()
    if not ok:
        logger.error(f"Integridade falhou: {error}")
        logger.info("Tentando restaurar do backup...")
        if restore_from_backup():
            logger.info("Banco restaurado do backup")
        else:
            logger.error("Sem backup disponível para restauração")
            return False

    # Executar migrações pendentes
    conn = get_connection()
    try:
        current_version = get_schema_version(conn)

        if current_version >= SCHEMA_VERSION:
            logger.info(f"Schema na versão {current_version}")
            return True

        logger.info(f"Migrando schema de {current_version} para {SCHEMA_VERSION}")

        # Backup automático antes de migrar (resistência)
        backup_database()

        with conn:
            if current_version == 0:
                conn.executescript(INITIAL_SCHEMA)
                conn.execute(
                    "INSERT OR REPLACE INTO schema_version(version) VALUES (?)",
                    (SCHEMA_VERSION,),
                )
                logger.info(f"Schema criado na versão {SCHEMA_VERSION}")

        return True

    except Exception as e:
        logger.error(f"Erro na migração: {e}")
        return False
    finally:
        conn.close()


# --- Operações utilitárias com transação (pendente → concluído na mesma tx) ---

def insert_product(conn: sqlite3.Connection,
                   source: str, source_id: str, title: str, store: str,
                   url: str, original_price: Optional[float] = None,
                   current_price: Optional[float] = None,
                   discount_percent: Optional[float] = None,
                   image_url: Optional[str] = None,
                   commission_rate: Optional[float] = None) -> Optional[int]:
    """
    Insere ou atualiza produto (dedup por source+source_id).
    """
    try:
        cursor = conn.execute("""
            INSERT INTO products
                (source, source_id, title, store, url,
                 original_price, current_price, discount_percent,
                 image_url, commission_rate,
                 last_seen, is_available)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, 1)
            ON CONFLICT(source, source_id) DO UPDATE SET
                title = excluded.title,
                store = excluded.store,
                url = excluded.url,
                current_price = excluded.current_price,
                original_price = excluded.original_price,
                discount_percent = excluded.discount_percent,
                image_url = excluded.image_url,
                commission_rate = excluded.commission_rate,
                last_seen = CURRENT_TIMESTAMP,
                is_available = 1
        """, (source, source_id, title, store, url,
              original_price, current_price, discount_percent,
              image_url, commission_rate))
        return cursor.lastrowid
    except Exception as e:
        logger.error(f"Erro ao inserir produto: {e}")
        return None


def create_publication(conn: sqlite3.Connection, product_id: int, channel: str,
                       scheduled_for=None) -> Optional[int]:
    """Cria publicação pendente."""
    try:
        cursor = conn.execute("""
            INSERT INTO publications (product_id, channel, scheduled_for)
            VALUES (?, ?, ?)
        """, (product_id, channel, scheduled_for))
        return cursor.lastrowid
    except Exception as e:
        logger.error(f"Erro ao criar publicação: {e}")
        return None


def mark_publication_done(conn: sqlite3.Connection, publication_id: int,
                          external_id: Optional[str] = None,
                          price_at_publication: Optional[float] = None,
                          error_message: Optional[str] = None) -> None:
    """
    Marca publicação como concluída (publicado/falhou) na mesma transação
    que a ação externa.
    """
    status = "falhou" if error_message else "publicado"
    conn.execute("""
        UPDATE publications
        SET status = ?, published_at = CURRENT_TIMESTAMP,
            external_id = ?, price_at_publication = ?, error_message = ?
        WHERE id = ?
    """, (status, external_id, price_at_publication, error_message, publication_id))


def add_notification(conn: sqlite3.Connection, ntype: str, title: str,
                     message: Optional[str] = None) -> Optional[int]:
    """Adiciona notificação ao sininho."""
    try:
        cursor = conn.execute("""
            INSERT INTO notifications (type, title, message)
            VALUES (?, ?, ?)
        """, (ntype, title, message))
        return cursor.lastrowid
    except Exception as e:
        logger.error(f"Erro ao adicionar notificação: {e}")
        return None


def get_unread_notifications(conn: Optional[sqlite3.Connection] = None) -> list:
    """Retorna notificações não lidas."""
    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True
    try:
        cursor = conn.execute("""
            SELECT id, type, title, message, created_at
            FROM notifications
            WHERE read = 0 AND dismissed = 0
            ORDER BY created_at DESC
        """)
        return [dict(row) for row in cursor.fetchall()]
    finally:
        if close_conn:
            conn.close()


def mark_notification_read(conn: sqlite3.Connection, notification_id: int) -> None:
    conn.execute("UPDATE notifications SET read = 1 WHERE id = ?",
                 (notification_id,))


def count_pending_publications() -> int:
    """Retorna contagem de publicações com status pendente."""
    conn = get_connection()
    try:
        cursor = conn.execute("SELECT COUNT(*) as t FROM publications WHERE status = 'pendente'")
        row = cursor.fetchone()
        return row["t"] if row else 0
    finally:
        conn.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("=== Teste do banco de dados ===")
    print(f"Caminho do banco: {get_database_path()}")

    if init_database():
        print(f"Sucesso! Schema versão: {get_schema_version()}")

        # Teste rápido com transação
        conn = get_connection()
        try:
            pid = insert_product(
                conn, source="manual", source_id="test-001",
                title="Produto de Teste", store="Loja Teste",
                url="https://exemplo.com/produto",
                original_price=100.0, current_price=80.0,
                discount_percent=20.0
            )
            print(f"Produto inserido com ID: {pid}")

            nid = add_notification(conn, "info", "Teste", "Notificação de teste")
            print(f"Notificação inserida com ID: {nid}")

            notes = get_unread_notifications(conn)
            print(f"Notificações não lidas: {len(notes)}")
        finally:
            conn.close()
    else:
        print("Falha na inicialização do banco")
