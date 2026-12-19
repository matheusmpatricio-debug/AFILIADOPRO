// Database/DatabaseManager.cs - Gerenciador de banco SQLite

using System;
using System.Data;
using System.Collections.Generic;
using Microsoft.Data.Sqlite;
using System.Text.Json;
using System.Threading.Tasks;
using System.Threading;
using System.Linq;
using AfiliadoPro.Core;
using static AfiliadoPro.Core.EnumExtensions;

namespace AfiliadoPro.Data;

/// <summary>
/// Gerenciador de acesso ao banco SQLite
/// Configurações: WAL, FULL synchronous, foreign_keys=ON
/// </summary>
public class DatabaseManager : IDisposable
{
    private readonly string _connectionString;
    private readonly SqliteConnection? _connection;
    private readonly bool _isMemoryDatabase;
    private bool _disposed = false;

    public DatabaseManager(string dbPath)
    {
        // Sem Cache=Shared para evitar problemas de sincronização WAL
        // Cada operação gerencia sua própria conexão quando necessário
        _connectionString = $"Data Source={dbPath}";
        _isMemoryDatabase = dbPath == ":memory:";
        _connection = new SqliteConnection(_connectionString);
    }

    public DatabaseManager(string dbPath, bool connect) : this(dbPath)
    {
        if (connect)
        {
            Open();
        }
    }

    /// <summary>
    /// Obtém a string de conexão
    /// </summary>
    public string ConnectionString => _connectionString;

    /// <summary>
    /// Obtém a conexão SQLite (pode ser null se não aberta)
    /// </summary>
    public SqliteConnection? Connection => _connection;

    /// <summary>
    /// Abre a conexão com o banco
    /// </summary>
    public void Open()
    {
        if (_connection?.State != ConnectionState.Open)
        {
            _connection?.Open();
            ConfigureConnection();
        }
    }

    /// <summary>
    /// Configurações otimizadas do SQLite
    /// </summary>
    private void ConfigureConnection()
    {
        using var cmd = _connection!.CreateCommand();

        // Para bancos em memória, usar DELETE mode (padrão) para consistência total
        // MEMORY mode pode causar inconsistências entre comandos
        if (_isMemoryDatabase)
        {
            cmd.CommandText = "PRAGMA journal_mode=DELETE;";
            cmd.ExecuteNonQuery();
        }
        else
        {
            // Modo WAL para bancos em arquivo
            cmd.CommandText = "PRAGMA journal_mode=WAL;";
            cmd.ExecuteNonQuery();
        }

        // Sincronização FULL (máxima consistência)
        cmd.CommandText = "PRAGMA synchronous=FULL;";
        cmd.ExecuteNonQuery();

        // Chaves estrangeiras habilitadas
        cmd.CommandText = "PRAGMA foreign_keys=ON;";
        cmd.ExecuteNonQuery();

        // Timeout para evitar busy errors
        cmd.CommandText = "PRAGMA busy_timeout=30000;";
        cmd.ExecuteNonQuery();

        // Sincronizar WAL periodicamente para consistência entre conexões (apenas se não for em memória)
        if (!_isMemoryDatabase)
        {
            cmd.CommandText = "PRAGMA wal_checkpoint(FULL);";
            cmd.ExecuteNonQuery();
        }
    }

    /// <summary>
    /// Executa um comando SQL e retorna o ID inserido
    /// </summary>
    public long ExecuteInsert(string sql, params SqliteParameter[] parameters)
    {
        Open();
        using var cmd = _connection!.CreateCommand();
        cmd.CommandText = sql;

        if (parameters != null)
        {
            cmd.Parameters.AddRange(parameters);
        }

        cmd.ExecuteNonQuery();

        // Retorna o último ID inserido
        cmd.CommandText = "SELECT last_insert_rowid();";
        return (long)cmd.ExecuteScalar()!;
    }

    /// <summary>
    /// Executa um comando SQL de atualização e retorna o número de linhas afetadas
    /// </summary>
    public int ExecuteUpdate(string sql, params SqliteParameter[] parameters)
    {
        Open();
        using var cmd = _connection!.CreateCommand();
        cmd.CommandText = sql;

        if (parameters != null)
        {
            cmd.Parameters.AddRange(parameters);
        }

        return cmd.ExecuteNonQuery();
    }

    /// <summary>
    /// Executa uma consulta e retorna um valor escalar
    /// </summary>
    public object? ExecuteScalar(string sql, params SqliteParameter[] parameters)
    {
        Open();
        using var cmd = _connection!.CreateCommand();
        cmd.CommandText = sql;

        if (parameters != null)
        {
            cmd.Parameters.AddRange(parameters);
        }

        return cmd.ExecuteScalar();
    }

    /// <summary>
    /// Executa uma consulta e retorna múltiplas linhas
    /// Usa conexão dedicada que é fechada após a leitura para sincronizar WAL
    /// Para bancos em memória, usa a mesma conexão do DatabaseManager
    /// </summary>
    public List<T> ExecuteReaderList<T>(Func<Microsoft.Data.Sqlite.SqliteDataReader, T> readerMapper, string sql, params SqliteParameter[] parameters)
    {
        var results = new List<T>();

        // Para bancos em memória, não criar nova conexão (cada conexão é um banco separado!)
        if (_isMemoryDatabase)
        {
            // Garantir que a conexão está aberta
            if (_connection?.State != ConnectionState.Open)
            {
                _connection?.Open();
                ConfigureConnection();
            }

            using var memCmd = _connection!.CreateCommand();
            memCmd.CommandText = sql;

            if (parameters != null)
            {
                memCmd.Parameters.AddRange(parameters);
            }

            using var memReader = (SqliteDataReader)memCmd.ExecuteReader();
            while (memReader.Read())
            {
                results.Add(readerMapper(memReader));
            }

            return results;
        }

        // Para bancos em arquivo, usar conexão dedicada para sincronizar WAL
        using var connection = new SqliteConnection(_connectionString);
        connection.Open();
        ConfigureConnectionWithPragmas(connection);

        using var fileCmd = connection.CreateCommand();
        fileCmd.CommandText = sql;

        if (parameters != null)
        {
            fileCmd.Parameters.AddRange(parameters);
        }

        using var fileReader = (SqliteDataReader)fileCmd.ExecuteReader();
        while (fileReader.Read())
        {
            results.Add(readerMapper(fileReader));
        }

        return results;
    }

    /// <summary>
    /// Configurações otimizadas do SQLite em uma conexão específica
    /// </summary>
    private void ConfigureConnectionWithPragmas(SqliteConnection connection)
    {
        using var cmd = connection.CreateCommand();

        // Modo WAL (Write-Ahead Logging)
        cmd.CommandText = "PRAGMA journal_mode=WAL;";
        cmd.ExecuteNonQuery();

        // Sincronização FULL (máxima consistência)
        cmd.CommandText = "PRAGMA synchronous=FULL;";
        cmd.ExecuteNonQuery();

        // Chaves estrangeiras habilitadas
        cmd.CommandText = "PRAGMA foreign_keys=ON;";
        cmd.ExecuteNonQuery();

        // Timeout para evitar busy errors
        cmd.CommandText = "PRAGMA busy_timeout=30000;";
        cmd.ExecuteNonQuery();

        // Sincronizar WAL para garantir consistência entre conexões
        cmd.CommandText = "PRAGMA wal_checkpoint(FULL);";
        cmd.ExecuteNonQuery();
    }

    /// <summary>
    /// Executa uma consulta e retorna múltiplas linhas
    /// O caller é responsável por descartar o reader quando terminar
    /// Usa conexão dedicada para garantir consistência com WAL
    /// </summary>
    public SqliteDataReader ExecuteReader(string sql, params SqliteParameter[] parameters)
    {
        // Abrir conexão e configurar
        Open();

        var cmd = _connection!.CreateCommand();
        cmd.CommandText = sql;

        if (parameters != null)
        {
            cmd.Parameters.AddRange(parameters);
        }

        // Retorna o reader - o caller é responsável por fechar o reader
        // Não usamos CloseConnection porque precisamos manter a conexão viva
        // para sincronizar WAL entre escritas e leituras
        return (SqliteDataReader)cmd.ExecuteReader();
    }

    /// <summary>
    /// Inicia uma transação
    /// </summary>
    public SqliteTransaction BeginTransaction()
    {
        Open();
        return _connection!.BeginTransaction();
    }

    /// <summary>
    /// Salva um produto (upsert)
    /// </summary>
    public int UpsertProduct(Product product)
    {
        Open();
        using var transaction = _connection!.BeginTransaction();

        try
        {
            // Verifica se já existe
            var existingId = GetProductId(product.Marketplace, product.ExternalId);

            if (existingId > 0)
            {
                // Atualiza
                var sql = @"
                    UPDATE products SET
                        title = @title, category = @category, price = @price,
                        original_price = @original_price, discount_pct = @discount_pct,
                        rating = @rating, reviews_count = @reviews_count,
                        sales_count = @sales_count, seller_name = @seller_name,
                        seller_reputation = @seller_reputation, free_shipping = @free_shipping,
                        image_url = @image_url, product_url = @product_url,
                        affiliate_url = @affiliate_url, score = @score, status = @status,
                        live_status = @live_status, updated_at = @updated_at,
                        comment_response = @comment_response, client_message = @client_message,
                        telegram_description = @telegram_description, spec = @spec,
                        installments = @installments, installment_value = @installment_value,
                        image_path = @image_path, platforms = @platforms,
                        is_reviewed = @is_reviewed, last_stock_check = @last_stock_check,
                        retry_count = @retry_count, notes = @notes, platform_urls = @platform_urls
                    WHERE id = @id;";

                using var cmd = _connection.CreateCommand();
                cmd.Transaction = transaction;
                cmd.CommandText = sql;
                AddProductParameters(cmd, product, existingId);
                cmd.ExecuteNonQuery();

                transaction.Commit();

                // Para bancos em memória, usar optimize para sincronização
                if (_isMemoryDatabase)
                {
                    using var optCmd = _connection.CreateCommand();
                    optCmd.CommandText = "PRAGMA optimize;";
                    optCmd.ExecuteNonQuery();
                }
                else
                {
                    // Para bancos em arquivo, sincronizar WAL após commit
                    using var syncCmd = _connection.CreateCommand();
                    syncCmd.CommandText = "PRAGMA wal_checkpoint(FULL);";
                    syncCmd.ExecuteNonQuery();
                }

                product.Id = existingId;
                return existingId;
            }
            else
            {
                // Insere
                var sql = @"
                    INSERT INTO products (
                        user_id, marketplace, external_id, title, category, price,
                        original_price, discount_pct, rating, reviews_count, sales_count,
                        seller_name, seller_reputation, free_shipping, image_url,
                        product_url, affiliate_url, short_code, score, status, live_status,
                        created_at, updated_at, comment_response, client_message,
                        telegram_description, spec, installments, installment_value,
                        image_path, platforms, is_reviewed, last_stock_check, retry_count, notes, platform_urls
                    ) VALUES (
                        @user_id, @marketplace, @external_id, @title, @category, @price,
                        @original_price, @discount_pct, @rating, @reviews_count, @sales_count,
                        @seller_name, @seller_reputation, @free_shipping, @image_url,
                        @product_url, @affiliate_url, @short_code, @score, @status, @live_status,
                        @created_at, @updated_at, @comment_response, @client_message,
                        @telegram_description, @spec, @installments, @installment_value,
                        @image_path, @platforms, @is_reviewed, @last_stock_check, @retry_count, @notes, @platform_urls
                    );";

                using var cmd = _connection.CreateCommand();
                cmd.Transaction = transaction;
                cmd.CommandText = sql;
                AddProductParameters(cmd, product);
                cmd.ExecuteNonQuery();

                // Get the last insert rowid
                using var rowIdCmd = _connection.CreateCommand();
                rowIdCmd.CommandText = "SELECT last_insert_rowid();";
                var rowId = Convert.ToInt64(rowIdCmd.ExecuteScalar());

                transaction.Commit();

                // Para bancos em memória, usar optimize para sincronização
                if (_isMemoryDatabase)
                {
                    using var optCmd = _connection.CreateCommand();
                    optCmd.CommandText = "PRAGMA optimize;";
                    optCmd.ExecuteNonQuery();
                }
                else
                {
                    // Para bancos em arquivo, sincronizar WAL após commit
                    using var syncCmd = _connection.CreateCommand();
                    syncCmd.CommandText = "PRAGMA wal_checkpoint(FULL);";
                    syncCmd.ExecuteNonQuery();
                }

                product.Id = (int)rowId;
                return (int)rowId;
            }
        }
        catch
        {
            transaction.Rollback();
            throw;
        }
    }

    /// <summary>
    /// Adiciona parâmetros de produto ao comando
    /// </summary>
    private void AddProductParameters(SqliteCommand cmd, Product product, int? id = null)
    {
        if (id.HasValue)
        {
            cmd.Parameters.AddWithValue("@id", id.Value);
        }
        cmd.Parameters.AddWithValue("@user_id", product.UserId);
        cmd.Parameters.AddWithValue("@marketplace", product.Marketplace);
        cmd.Parameters.AddWithValue("@external_id", product.ExternalId);
        cmd.Parameters.AddWithValue("@title", product.Title);
        cmd.Parameters.AddWithValue("@category", (object?)product.Category ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@price", (object?)product.Price ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@original_price", (object?)product.OriginalPrice ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@discount_pct", (object?)product.DiscountPct ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@rating", (object?)product.Rating ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@reviews_count", (object?)product.ReviewsCount ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@sales_count", (object?)product.SalesCount ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@seller_name", (object?)product.SellerName ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@seller_reputation", (object?)product.SellerReputation ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@free_shipping", product.FreeShipping);
        cmd.Parameters.AddWithValue("@image_url", (object?)product.ImageUrl ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@product_url", (object?)product.ProductUrl ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@affiliate_url", (object?)product.AffiliateUrl ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@short_code", (object?)product.ShortCode ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@score", (object?)product.ScoreCalculated ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@status", product.Status.ToDatabaseString());
        cmd.Parameters.AddWithValue("@live_status", product.LiveStatus.ToDatabaseString());
        cmd.Parameters.AddWithValue("@created_at", product.CreatedAt.ToString("o"));
        cmd.Parameters.AddWithValue("@updated_at", product.UpdatedAt.ToString("o"));
        cmd.Parameters.AddWithValue("@comment_response", (object?)product.CommentResponse ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@client_message", (object?)product.ClientMessage ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@telegram_description", (object?)product.TelegramDescription ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@spec", (object?)((product.Spec?.Count ?? 0) > 0 ? JsonSerializer.Serialize(product.Spec) : "{}"));
        cmd.Parameters.AddWithValue("@installments", (object?)product.Installments ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@installment_value", (object?)product.InstallmentValue ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@image_path", (object?)product.ImagePath ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@platforms", (object?)product.Platforms ?? "{}");
        cmd.Parameters.AddWithValue("@is_reviewed", product.IsReviewed ? 1 : 0);
        cmd.Parameters.AddWithValue("@last_stock_check", (object?)product.LastStockCheck?.ToString("o") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@retry_count", product.RetryCount);
        cmd.Parameters.AddWithValue("@notes", (object?)product.Notes ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@platform_urls", (object?)product.PlatformUrls ?? DBNull.Value);
    }

    /// <summary>
    /// Obtém o ID de um produto pelo marketplace e external_id
    /// </summary>
    public int GetProductId(string marketplace, string externalId)
    {
        var sql = "SELECT id FROM products WHERE marketplace = @marketplace AND external_id = @external_id;";
        var result = ExecuteScalar(sql,
            new SqliteParameter("@marketplace", marketplace),
            new SqliteParameter("@external_id", externalId));

        return result != null ? Convert.ToInt32(result) : 0;
    }

    /// <summary>
    /// Obtém um produto pelo ID
    /// </summary>
    public Product? GetProductById(int id)
    {
        var sql = @"
            SELECT * FROM products WHERE id = @id;";

        var products = ExecuteReaderList<Product>(reader => ReadProduct(reader), sql,
            new SqliteParameter("@id", id));
        return products.FirstOrDefault();
    }

    /// <summary>
    /// Lê um produto do reader
    /// </summary>
    private Product ReadProduct(SqliteDataReader reader)
    {
        return new Product
        {
            Id = reader.GetInt32(0),
            UserId = reader.GetInt32(1),
            Marketplace = reader.GetString(2),
            ExternalId = reader.GetString(3),
            Title = reader.GetString(4),
            Category = reader.IsDBNull(5) ? null : reader.GetString(5),
            Price = reader.IsDBNull(6) ? null : reader.GetDecimal(6),
            OriginalPrice = reader.IsDBNull(7) ? null : reader.GetDecimal(7),
            DiscountPct = reader.IsDBNull(8) ? null : reader.GetDecimal(8),
            Rating = reader.IsDBNull(9) ? null : reader.GetDecimal(9),
            ReviewsCount = reader.IsDBNull(10) ? null : reader.GetInt32(10),
            SalesCount = reader.IsDBNull(11) ? null : reader.GetInt32(11),
            SellerName = reader.IsDBNull(12) ? null : reader.GetString(12),
            SellerReputation = reader.IsDBNull(13) ? null : reader.GetString(13),
            FreeShipping = reader.GetInt32(14),
            ImageUrl = reader.IsDBNull(15) ? null : reader.GetString(15),
            ProductUrl = reader.IsDBNull(16) ? null : reader.GetString(16),
            AffiliateUrl = reader.IsDBNull(17) ? null : reader.GetString(17),
            ShortCode = reader.IsDBNull(18) ? null : reader.GetString(18),
            ScoreCalculated = reader.IsDBNull(19) ? null : reader.GetDecimal(19),
            Status = Enum.Parse<ProductStatus>(reader.GetString(20), ignoreCase: true),
            LiveStatus = Enum.Parse<ProductLiveStatus>(reader.GetString(21), ignoreCase: true),
            CreatedAt = DateTime.Parse(reader.GetString(22)),
            UpdatedAt = DateTime.Parse(reader.GetString(23)),
            CommentResponse = reader.IsDBNull(24) ? null : reader.GetString(24),
            ClientMessage = reader.IsDBNull(25) ? null : reader.GetString(25),
            TelegramDescription = reader.IsDBNull(26) ? null : reader.GetString(26),
            Spec = reader.IsDBNull(27) ? null : JsonSerializer.Deserialize<Dictionary<string, object>>(reader.GetString(27)),
            Installments = reader.IsDBNull(28) ? null : reader.GetInt32(28),
            InstallmentValue = reader.IsDBNull(29) ? null : reader.GetDecimal(29),
            ImagePath = reader.IsDBNull(30) ? null : reader.GetString(30),
            Platforms = reader.IsDBNull(31) ? "{}" : reader.GetString(31),
            IsReviewed = reader.IsDBNull(32) ? false : reader.GetInt32(32) == 1,
            LastStockCheck = reader.IsDBNull(33) ? null : DateTime.Parse(reader.GetString(33)),
            RetryCount = reader.IsDBNull(34) ? 0 : reader.GetInt32(34),
            Notes = reader.IsDBNull(35) ? null : reader.GetString(35),
            PlatformUrls = reader.IsDBNull(36) ? null : reader.GetString(36)
        };
    }

    /// <summary>
    /// Lê um post do reader
    /// </summary>
    private Post ReadPost(SqliteDataReader reader)
    {
        return new Post
        {
            Id = reader.GetInt32(0),
            ProductId = reader.GetInt32(1),
            Type = Enum.Parse<PostType>(reader.GetString(2), ignoreCase: true),
            Platform = Enum.Parse<PlatformType>(reader.GetString(3), ignoreCase: true),
            Caption = reader.GetString(4),
            ScheduledAt = reader.IsDBNull(5) ? null : DateTime.Parse(reader.GetString(5)),
            PublishedAt = reader.IsDBNull(6) ? null : DateTime.Parse(reader.GetString(6)),
            ExternalPostId = reader.IsDBNull(7) ? null : reader.GetString(7),
            Status = Enum.Parse<PostStatus>(reader.GetString(8), ignoreCase: true),
            ErrorMessage = reader.IsDBNull(9) ? null : reader.GetString(9),
            RetryCount = reader.GetInt32(10),
            Attempt = reader.GetInt32(11),
            ImagePath = reader.IsDBNull(12) ? null : reader.GetString(12),
            AffiliateLink = reader.IsDBNull(13) ? null : reader.GetString(13),
            Config = reader.IsDBNull(14) ? "{}" : reader.GetString(14),
            CreatedAt = DateTime.Parse(reader.GetString(15)),
            UpdatedAt = DateTime.Parse(reader.GetString(16)),
            Tags = reader.IsDBNull(17) ? new List<string>() : JsonSerializer.Deserialize<List<string>>(reader.GetString(17)!),
            PreviewUrl = reader.IsDBNull(18) ? null : reader.GetString(18),
            LikeCount = reader.GetInt32(19),
            CommentCount = reader.GetInt32(20),
            ShareCount = reader.GetInt32(21),
            IsApproved = reader.IsDBNull(22) ? false : reader.GetInt32(22) == 1,
            IsFiltered = reader.IsDBNull(23) ? false : reader.GetInt32(23) == 1
        };
    }

    /// <summary>
    /// Retorna produtos publicados nas últimas N dias (para anti-repetição)
    /// Usa UTC para sincronizar com valores armazenados em UTC
    /// </summary>
    public List<int> RecentlyPostedOffers(int days)
    {
        // Calcular a data limite em UTC e comparar
        var cutoffDate = DateTime.UtcNow.AddDays(-days).ToString("yyyy-MM-dd");

        var sql = @"
            SELECT p.id FROM products p
            JOIN posts pos ON p.id = pos.product_id
            WHERE pos.status = @status
            AND date(published_at) >= @cutoff_date;";

        return ExecuteReaderList<int>(reader => reader.GetInt32(0), sql,
            new SqliteParameter("@status", PostStatus.Publicado.ToDatabaseString()),
            new SqliteParameter("@cutoff_date", cutoffDate));
    }

    /// <summary>
    /// Obtém posts prontos para publicação (agendados com horário <= agora)
    /// </summary>
    public List<Post> GetPostsReadyToPublish()
    {
        var sql = @"
            SELECT * FROM posts
            WHERE status = @status
            AND scheduled_at <= @now
            ORDER BY scheduled_at ASC;";

        return ExecuteReaderList<Post>(ReadPost, sql,
            new SqliteParameter("@status", PostStatus.Agendado.ToDatabaseString()),
            new SqliteParameter("@now", DateTime.UtcNow.ToString("o")));
    }

    /// <summary>
    /// Obtém um post pelo ID
    /// </summary>
    public Post? GetPostById(int id)
    {
        var sql = "SELECT * FROM posts WHERE id = @id;";

        var posts = ExecuteReaderList<Post>(ReadPost, sql,
            new SqliteParameter("@id", id));
        return posts.FirstOrDefault();
    }

    /// <summary>
    /// Salva um post
    /// </summary>
    public int SavePost(Post post)
    {
        Open();
        using var transaction = _connection!.BeginTransaction();

        try
        {
            var sql = @"
                INSERT INTO posts (
                    product_id, type, platform, caption, scheduled_at,
                    published_at, external_post_id, status, error_message,
                    retry_count, attempt, image_path, affiliate_link, config,
                    created_at, updated_at, tags, preview_url,
                    like_count, comment_count, share_count, is_approved, is_filtered
                ) VALUES (
                    @product_id, @type, @platform, @caption, @scheduled_at,
                    @published_at, @external_post_id, @status, @error_message,
                    @retry_count, @attempt, @image_path, @affiliate_link, @config,
                    @created_at, @updated_at, @tags, @preview_url,
                    @like_count, @comment_count, @share_count, @is_approved, @is_filtered
                );";

            using var cmd = _connection.CreateCommand();
            cmd.Transaction = transaction;
            cmd.CommandText = sql;
            AddPostParameters(cmd, post);
            cmd.ExecuteNonQuery();

            // Get the last insert rowid
            using var rowIdCmd = _connection.CreateCommand();
            rowIdCmd.CommandText = "SELECT last_insert_rowid();";
            var rowId = Convert.ToInt64(rowIdCmd.ExecuteScalar());

            transaction.Commit();

            // Para bancos em memória, usar optimize para sincronização
            if (_isMemoryDatabase)
            {
                using var optCmd = _connection.CreateCommand();
                optCmd.CommandText = "PRAGMA optimize;";
                optCmd.ExecuteNonQuery();
            }
            else
            {
                // Para bancos em arquivo, sincronizar WAL após commit
                using var syncCmd = _connection.CreateCommand();
                syncCmd.CommandText = "PRAGMA wal_checkpoint(FULL);";
                syncCmd.ExecuteNonQuery();
            }

            return (int)rowId;
        }
        catch
        {
            transaction.Rollback();
            throw;
        }
    }

    /// <summary>
    /// Adiciona parâmetros de post ao comando
    /// </summary>
    private void AddPostParameters(SqliteCommand cmd, Post post)
    {
        cmd.Parameters.AddWithValue("@product_id", post.ProductId);
        cmd.Parameters.AddWithValue("@type", post.Type.ToDatabaseString());
        cmd.Parameters.AddWithValue("@platform", post.Platform.ToDatabaseString());
        cmd.Parameters.AddWithValue("@caption", post.Caption);
        cmd.Parameters.AddWithValue("@scheduled_at", (object?)post.ScheduledAt?.ToString("o") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@published_at", (object?)post.PublishedAt?.ToString("o") ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@external_post_id", (object?)post.ExternalPostId ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@status", post.Status.ToDatabaseString());
        cmd.Parameters.AddWithValue("@error_message", (object?)post.ErrorMessage ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@retry_count", post.RetryCount);
        cmd.Parameters.AddWithValue("@attempt", post.Attempt);
        cmd.Parameters.AddWithValue("@image_path", (object?)post.ImagePath ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@affiliate_link", (object?)post.AffiliateLink ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@config", (object?)post.Config ?? "{}");
        cmd.Parameters.AddWithValue("@created_at", post.CreatedAt.ToString("o"));
        cmd.Parameters.AddWithValue("@updated_at", post.UpdatedAt.ToString("o"));
        cmd.Parameters.AddWithValue("@tags", "[]"); // TODO: JSON serialization
        cmd.Parameters.AddWithValue("@preview_url", (object?)post.PreviewUrl ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@like_count", post.LikeCount);
        cmd.Parameters.AddWithValue("@comment_count", post.CommentCount);
        cmd.Parameters.AddWithValue("@share_count", post.ShareCount);
        cmd.Parameters.AddWithValue("@is_approved", post.IsApproved ? 1 : 0);
        cmd.Parameters.AddWithValue("@is_filtered", post.IsFiltered ? 1 : 0);
    }

    /// <summary>
    /// Verifica se já existe post para um produto em uma data específica
    /// Usa formato ISO8601 local para comparação consistente
    /// </summary>
    public bool HasPostOnDate(int productId, DateTime date)
    {
        var sql = @"
            SELECT COUNT(*) FROM posts
            WHERE product_id = @product_id
            AND date(published_at) = @date
            AND status = @status;";

        var result = ExecuteScalar(sql,
            new SqliteParameter("@product_id", productId),
            new SqliteParameter("@date", date.ToString("yyyy-MM-dd")),
            new SqliteParameter("@status", PostStatus.Publicado.ToDatabaseString()));

        return Convert.ToInt32(result) > 0;
    }

    /// <summary>
    /// Registra log no banco
    /// </summary>
    public void Log(string level, string module, string message)
    {
        var sql = "INSERT INTO logs (level, module, message, created_at) VALUES (@level, @module, @message, @created_at);";

        ExecuteUpdate(sql,
            new SqliteParameter("@level", level),
            new SqliteParameter("@module", module),
            new SqliteParameter("@message", message),
            new SqliteParameter("@created_at", DateTime.UtcNow.ToString("o")));
    }

    /// <summary>
    /// Atualiza um post existente
    /// </summary>
    public int UpdatePost(Post post)
    {
        Open();
        using var transaction = _connection!.BeginTransaction();

        try
        {
            var sql = @"
                UPDATE posts SET
                    product_id = @product_id, type = @type, platform = @platform,
                    caption = @caption, scheduled_at = @scheduled_at,
                    published_at = @published_at, external_post_id = @external_post_id,
                    status = @status, error_message = @error_message,
                    retry_count = @retry_count, attempt = @attempt, image_path = @image_path,
                    affiliate_link = @affiliate_link, config = @config,
                    updated_at = @updated_at, tags = @tags, preview_url = @preview_url,
                    like_count = @like_count, comment_count = @comment_count, share_count = @share_count,
                    is_approved = @is_approved, is_filtered = @is_filtered
                WHERE id = @id;";

            using var cmd = _connection.CreateCommand();
            cmd.Transaction = transaction;
            cmd.CommandText = sql;

            cmd.Parameters.AddWithValue("@id", post.Id);
            cmd.Parameters.AddWithValue("@product_id", post.ProductId);
            cmd.Parameters.AddWithValue("@type", post.Type.ToDatabaseString());
            cmd.Parameters.AddWithValue("@platform", post.Platform.ToDatabaseString());
            cmd.Parameters.AddWithValue("@caption", post.Caption);
            cmd.Parameters.AddWithValue("@scheduled_at", (object?)post.ScheduledAt?.ToString("o") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@published_at", (object?)post.PublishedAt?.ToString("o") ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@external_post_id", (object?)post.ExternalPostId ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@status", post.Status.ToDatabaseString());
            cmd.Parameters.AddWithValue("@error_message", (object?)post.ErrorMessage ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@retry_count", post.RetryCount);
            cmd.Parameters.AddWithValue("@attempt", post.Attempt);
            cmd.Parameters.AddWithValue("@image_path", (object?)post.ImagePath ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@affiliate_link", (object?)post.AffiliateLink ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@config", (object?)post.Config ?? "{}");
            cmd.Parameters.AddWithValue("@updated_at", post.UpdatedAt.ToString("o"));
            cmd.Parameters.AddWithValue("@tags", "[]");
            cmd.Parameters.AddWithValue("@preview_url", (object?)post.PreviewUrl ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@like_count", post.LikeCount);
            cmd.Parameters.AddWithValue("@comment_count", post.CommentCount);
            cmd.Parameters.AddWithValue("@share_count", post.ShareCount);
            cmd.Parameters.AddWithValue("@is_approved", post.IsApproved ? 1 : 0);
            cmd.Parameters.AddWithValue("@is_filtered", post.IsFiltered ? 1 : 0);

            var affectedRows = cmd.ExecuteNonQuery();
            transaction.Commit();

            // Para bancos em memória, usar optimize para sincronização
            if (_isMemoryDatabase)
            {
                using var optCmd = _connection.CreateCommand();
                optCmd.CommandText = "PRAGMA optimize;";
                optCmd.ExecuteNonQuery();
            }
            else
            {
                // Para bancos em arquivo, sincronizar WAL após commit
                using var syncCmd = _connection.CreateCommand();
                syncCmd.CommandText = "PRAGMA wal_checkpoint(FULL);";
                syncCmd.ExecuteNonQuery();
            }

            return affectedRows;
        }
        catch
        {
            transaction.Rollback();
            throw;
        }
    }

    /// <summary>
    /// Verifica integridade do banco
    /// </summary>
    public string CheckIntegrity()
    {
        var sql = "PRAGMA integrity_check;";
        var result = ExecuteScalar(sql);
        return result?.ToString() ?? "unknown";
    }

    /// <summary>
    /// Fecha a conexão
    /// </summary>
    public void Close()
    {
        _connection?.Close();
    }

    public void Dispose()
    {
        if (!_disposed)
        {
            // Para bancos em memória, não precisamos sincronizar WAL
            // Isso evita problemas de lock quando o GC coleta o objeto
            if (!_isMemoryDatabase && _connection?.State == ConnectionState.Open)
            {
                // PRAGMA wal_checkpoint(TRUNCATE) sincroniza e limpa o arquivo WAL
                // O modo TRUNCATE garante que o WAL seja truncado após o checkpoint
                using var checkpointCmd = _connection.CreateCommand();
                checkpointCmd.CommandText = "PRAGMA wal_checkpoint(TRUNCATE);";
                checkpointCmd.ExecuteNonQuery();
            }

            // Garantir que a conexão seja fechada e recursos liberados
            _connection?.Close();
            _connection?.Dispose();
            _disposed = true;

            // Aguardar o sistema liberar o lock do arquivo
            // Isso é importante para testes e exportações seguidas
            // Usar 200ms para garantir liberação completa no Windows
            Thread.Sleep(200);
        }
    }
}