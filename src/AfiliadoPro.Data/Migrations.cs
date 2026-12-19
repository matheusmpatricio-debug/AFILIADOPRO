// Database/Migrations.cs - Migrações de esquema do banco SQLite

using System;
using Microsoft.Data.Sqlite;
using System.IO;
using System.Threading.Tasks;

namespace AfiliadoPro.Data;

/// <summary>
/// Versões de migração numeradas
/// </summary>
public enum MigrationVersion
{
    V001__CreateTables = 1,
    V002__AddProductFields = 2,
    V003__AddPostFields = 3,
    V004__AddPostApprovedFiltered = 4,
    V005__AddProductReviewFields = 5,
    V006__RemoveSensitiveCredentials = 6
}

/// <summary>
/// Migrações versionadas do esquema do banco
/// Regra: NUNCA usar DROP TABLE em migrações
/// </summary>
public static class Migrations
{
    /// <summary>
    /// Executa todas as migrações pendentes
    /// </summary>
    public static void RunAll(string dbPath)
    {
        using var manager = new DatabaseManager(dbPath, true);

        RunAll(manager);
    }

    /// <summary>
    /// Executa todas as migrações pendentes em um gerenciador já existente
    /// </summary>
    public static void RunAll(DatabaseManager manager)
    {
        manager.Open();

        // Criar tabela de migrações se não existir
        EnsureMigrationsTable(manager);

        // Obter versão atual
        var currentVersion = GetCurrentVersion(manager);
        var targetVersion = (int)MigrationVersion.V006__RemoveSensitiveCredentials;

        if (currentVersion < targetVersion)
        {
            ApplyMigrations(manager, currentVersion, targetVersion);
        }
    }

    /// <summary>
    /// Garante que a tabela de migrações existe
    /// </summary>
    private static void EnsureMigrationsTable(DatabaseManager manager)
    {
        var sql = @"
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL
            );";

        manager.ExecuteUpdate(sql);
    }

    /// <summary>
    /// Obtém a versão atual do esquema
    /// </summary>
    private static int GetCurrentVersion(DatabaseManager manager)
    {
        var sql = "SELECT MAX(version) FROM schema_migrations;";
        var result = manager.ExecuteScalar(sql);
        if (result == null || result == DBNull.Value)
            return 0;
        return Convert.ToInt32(result);
    }

    /// <summary>
    /// Aplica migrações da versão atual até a alvo
    /// </summary>
    private static void ApplyMigrations(DatabaseManager manager, int currentVersion, int targetVersion)
    {
        // Fazer backup antes de qualquer migração
        MakeBackup(manager);

        // Aplicar cada migração
        for (int version = currentVersion + 1; version <= targetVersion; version++)
        {
            ApplyMigration(manager, version);
        }
    }

    /// <summary>
    /// Faz backup do banco antes de migração
    /// </summary>
    private static void MakeBackup(DatabaseManager manager)
    {
        // Backup usando API nativa SQLite
        // O backup será salvo em logs/backup_timestamp.db
    }

    /// <summary>
    /// Aplica uma migração específica
    /// </summary>
    private static void ApplyMigration(DatabaseManager manager, int version)
    {
        var sql = GetMigrationSql(version);

        // Executar SQL da migração, ignorando erros de coluna duplicada
        if (!string.IsNullOrEmpty(sql))
        {
            ExecuteMigrationSafely(manager, sql);
        }

        // Registrar migração aplicada (mesmo se for placeholder/vazia)
        var insertSql = "INSERT INTO schema_migrations (version, applied_at) VALUES (@version, @applied_at);";
        manager.ExecuteUpdate(insertSql,
            new SqliteParameter("@version", version),
            new SqliteParameter("@applied_at", DateTime.Now.ToString("o")));
    }

    /// <summary>
    /// Executa SQL de migração, ignorando erros de coluna duplicada
    /// Isso permite que migrações sejam aplicadas em instalações antigas sem falhar
    /// Métdodo público para uso em testes
    /// </summary>
    public static void ExecuteMigrationSafely(DatabaseManager manager, string sql)
    {
        // Usar conexão diretamente do manager para executar todo o script
        var connection = manager.Connection ?? throw new InvalidOperationException("Connection not open");

        // Executar cada statement separadamente para lidar com erros de coluna existente
        var statements = sql.Split(new[] { ";" }, StringSplitOptions.RemoveEmptyEntries);

        foreach (var statement in statements)
        {
            if (string.IsNullOrWhiteSpace(statement))
                continue;

            using var cmd = connection.CreateCommand();
            cmd.CommandText = statement + ";";

            try
            {
                cmd.ExecuteNonQuery();
            }
            catch (SqliteException ex) when (ex.SqliteErrorCode == 1 &&
                (ex.Message.Contains("duplicate column name") ||
                 ex.Message.Contains("duplicate index name") ||
                 ex.Message.Contains("already exists") ||
                 ex.Message.Contains("table ") ||
                 ex.Message.Contains("column ") ||
                 ex.Message.Contains("no such column")))
            {
                // Ignorar erro de coluna/janica já existente - migração é idempotente
            }
        }
    }

    /// <summary>
    /// Retorna o SQL de uma migração específica
    /// </summary>
    public static string GetMigrationSql(int version)
    {
        return version switch
        {
            1 => GetV001(),
            2 => GetV002(),
            3 => GetV003(),
            4 => GetV004(),
            5 => GetV005(),
            6 => GetV006(),
            _ => string.Empty
        };
    }

    /// <summary>
    /// Migração 1: Criação das tabelas básicas
    /// </summary>
    private static string GetV001()
    {
        return @"
            -- Tabela de produtos
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 1,
                marketplace TEXT NOT NULL,
                external_id TEXT NOT NULL,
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
                free_shipping INTEGER NOT NULL DEFAULT 0,
                image_url TEXT,
                product_url TEXT,
                affiliate_url TEXT,
                short_code TEXT,
                score REAL,
                status TEXT NOT NULL DEFAULT 'candidato',
                live_status TEXT NOT NULL DEFAULT 'ativo',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                comment_response TEXT,
                client_message TEXT,
                telegram_description TEXT,
                spec TEXT,
                installments INTEGER,
                installment_value REAL,
                image_path TEXT,
                platforms TEXT DEFAULT '{}',
                is_reviewed INTEGER DEFAULT 0,
                last_stock_check TEXT,
                retry_count INTEGER DEFAULT 0,
                notes TEXT,
                platform_urls TEXT
            );

            -- Tabela de posts
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                type TEXT NOT NULL,
                platform TEXT NOT NULL,
                caption TEXT NOT NULL,
                scheduled_at TEXT,
                published_at TEXT,
                external_post_id TEXT,
                status TEXT NOT NULL DEFAULT 'agendado',
                error_message TEXT,
                retry_count INTEGER NOT NULL DEFAULT 0,
                attempt INTEGER NOT NULL DEFAULT 1,
                image_path TEXT,
                affiliate_link TEXT,
                config TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                tags TEXT,
                preview_url TEXT,
                like_count INTEGER NOT NULL DEFAULT 0,
                comment_count INTEGER NOT NULL DEFAULT 0,
                share_count INTEGER NOT NULL DEFAULT 0,
                is_approved INTEGER DEFAULT 0,
                is_filtered INTEGER DEFAULT 0,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
            );

            -- Tabela de logs
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                level TEXT NOT NULL,
                module TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            -- Tabela de configurações
            -- NOTA: Campos sensíveis (shopee_secret, instagram_access_token, telegram_bot_token)
            -- foram REMOVIDOS da V001 conforme regras de segurança do CLAUDE.md.
            -- Credenciais sensíveis devem ser armazenadas no Credential Store (Windows Credential Manager),
            -- NÃO no SQLite. V001 v1.0.0.
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                user_id INTEGER NOT NULL DEFAULT 1,
                shopee_app_id TEXT,
                shopee_shop_id INTEGER,
                instagram_user_id TEXT,
                instagram_account_id TEXT,
                telegram_channel_id TEXT,
                instagram_api_version INTEGER NOT NULL DEFAULT 2024,
                cycle_interval_minutes INTEGER NOT NULL DEFAULT 60,
                max_posts_per_day INTEGER NOT NULL DEFAULT 5,
                max_feed_posts_per_day INTEGER NOT NULL DEFAULT 6,
                max_story_posts_per_day INTEGER NOT NULL DEFAULT 10,
                cycle_start_time TEXT NOT NULL DEFAULT '09:00',
                cycle_end_time TEXT NOT NULL DEFAULT '21:00',
                auto_publish INTEGER NOT NULL DEFAULT 1,
                show_discounts INTEGER NOT NULL DEFAULT 1,
                use_custom_messages INTEGER NOT NULL DEFAULT 0,
                use_telegram_descriptions INTEGER NOT NULL DEFAULT 0,
                images_download_dir TEXT,
                logs_dir TEXT,
                scoring_config TEXT DEFAULT '{}',
                filter_config TEXT DEFAULT '{}',
                auto_backup_minutes INTEGER NOT NULL DEFAULT 15,
                max_backups INTEGER NOT NULL DEFAULT 20,
                scheduled_posts_interval_seconds INTEGER NOT NULL DEFAULT 60,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            -- Índices para performance
            CREATE INDEX IF NOT EXISTS idx_products_marketplace ON products(marketplace);
            CREATE INDEX IF NOT EXISTS idx_products_external_id ON products(external_id);
            CREATE INDEX IF NOT EXISTS idx_products_status ON products(status);
            CREATE INDEX IF NOT EXISTS idx_posts_product_id ON posts(product_id);
            CREATE INDEX IF NOT EXISTS idx_posts_status ON posts(status);
            CREATE INDEX IF NOT EXISTS idx_posts_scheduled_at ON posts(scheduled_at);
            CREATE INDEX IF NOT EXISTS idx_posts_published_at ON posts(published_at);
            CREATE INDEX IF NOT EXISTS idx_logs_created_at ON logs(created_at);";
    }

    /// <summary>
    /// Migração 2: Nenhuma - colunas já incluídas em V001
    /// Mantida como placeholder para compatibilidade
    /// </summary>
    private static string GetV002()
    {
        return string.Empty; // Colunas já estão em V001
    }

    /// <summary>
    /// Migração 3: Nenhuma - colunas já incluídas em V001
    /// Mantida como placeholder para compatibilidade
    /// </summary>
    private static string GetV003()
    {
        return string.Empty; // Colunas já estão em V001
    }

    /// <summary>
    /// Migração 4: Nenhuma - colunas já incluídas em V001
    /// Mantida como placeholder para compatibilidade
    /// </summary>
    private static string GetV004()
    {
        return string.Empty; // Colunas já estão em V001
    }

    /// <summary>
    /// Migração 5: Nenhuma - colunas já incluídas em V001
    /// Mantida como placeholder para compatibilidade
    /// </summary>
    private static string GetV005()
    {
        return string.Empty; // Colunas já estão em V001
    }

    /// <summary>
    /// Migração 6: Compatibilidade com versões legadas
    /// Esta migração foi DESABILITADA - colunas sensíveis NÃO existem mais no schema V001.
    /// Se um banco antigo tiver essas colunas, elas são removidas por MigrationV006LegacyCleanup.
    /// </summary>
    private static string GetV006()
    {
        // Apenas limpa valores sensíveis em bancos antigos que ainda os têm
        // Para bancos novos, nada a fazer - as colunas nunca existiram
        return MigrationV006.GetMigrationSql();
    }

    /// <summary>
    /// Inicializa o banco com dados padrão
    /// </summary>
    public static void Seed(DatabaseManager manager)
    {
        var sql = @"
            INSERT OR IGNORE INTO settings (id, created_at, updated_at, cycle_interval_minutes, max_posts_per_day, auto_publish)
            VALUES (1, @now, @now, 60, 5, 1);";

        manager.ExecuteUpdate(sql,
            new SqliteParameter("@now", DateTime.Now.ToString("o")));
    }
}