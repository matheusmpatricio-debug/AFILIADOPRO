// Database/PostRepository.cs - Repositório de posts

using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.Data.Sqlite;
using AfiliadoPro.Core;
using static AfiliadoPro.Core.EnumExtensions;

namespace AfiliadoPro.Data;

/// <summary>
/// Repositório para operações de posts
/// </summary>
public class PostRepository
{
    private readonly DatabaseManager _dbManager;

    public PostRepository(DatabaseManager dbManager)
    {
        _dbManager = dbManager;
    }

    /// <summary>
    /// Obtém todos os posts com paginação
    /// </summary>
    public List<Post> GetAll(int page = 0, int pageSize = 50, PostStatus? status = null)
    {
        var sql = status != null
            ? "SELECT * FROM posts WHERE status = @status ORDER BY created_at DESC LIMIT @limit OFFSET @offset;"
            : "SELECT * FROM posts ORDER BY created_at DESC LIMIT @limit OFFSET @offset;";

        var parameters = new List<SqliteParameter>
        {
            new("@limit", pageSize),
            new("@offset", page * pageSize)
        };

        if (status.HasValue)
        {
            parameters.Add(new("@status", status.Value.ToDatabaseString()));
        }

        return _dbManager.ExecuteReaderList<Post>(reader => ReadPost(reader), sql, parameters.ToArray());
    }

    /// <summary>
    /// Obtém posts agendados para publicação
    /// </summary>
    public List<Post> GetScheduled(DateTime? from = null, DateTime? to = null)
    {
        var sql = "SELECT * FROM posts WHERE status = @status";
        var parameters = new List<SqliteParameter>
        {
            new("@status", PostStatus.Agendado.ToDatabaseString())
        };

        if (from.HasValue)
        {
            sql += " AND scheduled_at >= @from";
            parameters.Add(new("@from", from.Value));
        }

        if (to.HasValue)
        {
            sql += " AND scheduled_at <= @to";
            parameters.Add(new("@to", to.Value));
        }

        sql += " ORDER BY scheduled_at ASC;";

        return _dbManager.ExecuteReaderList<Post>(reader => ReadPost(reader), sql, parameters.ToArray());
    }

    /// <summary>
    /// Obtém posts de um produto específico
    /// </summary>
    public List<Post> GetByProduct(int productId, int limit = 10)
    {
        var sql = "SELECT * FROM posts WHERE product_id = @product_id ORDER BY created_at DESC LIMIT @limit;";

        return _dbManager.ExecuteReaderList<Post>(reader => ReadPost(reader), sql,
            new SqliteParameter("@product_id", productId),
            new SqliteParameter("@limit", limit));
    }

    /// <summary>
    /// Obtém posts por plataforma
    /// </summary>
    public List<Post> GetByPlatform(PlatformType platform, int limit = 100)
    {
        var sql = "SELECT * FROM posts WHERE platform = @platform ORDER BY created_at DESC LIMIT @limit;";

        return _dbManager.ExecuteReaderList<Post>(reader => ReadPost(reader), sql,
            new SqliteParameter("@platform", platform.ToDatabaseString()),
            new SqliteParameter("@limit", limit));
    }

    /// <summary>
    /// Obtém um post pelo ID
    /// </summary>
    public Post? GetById(int id)
    {
        var sql = "SELECT * FROM posts WHERE id = @id;";

        var posts = _dbManager.ExecuteReaderList<Post>(reader => ReadPost(reader), sql, new SqliteParameter("@id", id));
        return posts.FirstOrDefault();
    }

    /// <summary>
    /// Obtém um post pelo ID (alias para GetById)
    /// </summary>
    public Post? GetPostById(int id)
    {
        return GetById(id);
    }

    /// <summary>
    /// Salva um post (insert)
    /// </summary>
    public int Save(Post post)
    {
        return _dbManager.SavePost(post);
    }

    /// <summary>
    /// Atualiza o status de um post
    /// </summary>
    public bool UpdateStatus(int postId, PostStatus status, string? externalPostId = null, string? errorMessage = null)
    {
        var isPublished = status == PostStatus.Publicado;
        var sql = @"
            UPDATE posts
            SET status = @status,
                published_at = CASE WHEN @is_published = 1 THEN @published_at ELSE published_at END,
                external_post_id = @external_post_id,
                error_message = @error_message,
                updated_at = @updated_at
            WHERE id = @id;";

        var rows = _dbManager.ExecuteUpdate(sql,
            new SqliteParameter("@status", status.ToDatabaseString()),
            new SqliteParameter("@is_published", isPublished ? 1 : 0),
            new SqliteParameter("@published_at", DateTime.UtcNow),
            new SqliteParameter("@external_post_id", externalPostId ?? (object)DBNull.Value),
            new SqliteParameter("@error_message", errorMessage ?? (object)DBNull.Value),
            new SqliteParameter("@updated_at", DateTime.UtcNow),
            new SqliteParameter("@id", postId));

        return rows > 0;
    }

    /// <summary>
    /// Exclui um post pelo ID
    /// </summary>
    public bool Delete(int id)
    {
        var sql = "DELETE FROM posts WHERE id = @id;";
        var rows = _dbManager.ExecuteUpdate(sql, new SqliteParameter("@id", id));
        return rows > 0;
    }

    /// <summary>
    /// Exclui posts de um produto
    /// </summary>
    public int DeleteByProduct(int productId)
    {
        var sql = "DELETE FROM posts WHERE product_id = @product_id;";
        return _dbManager.ExecuteUpdate(sql, new SqliteParameter("@product_id", productId));
    }

    /// <summary>
    /// Obtém contagem total de posts
    /// </summary>
    public int Count()
    {
        var sql = "SELECT COUNT(*) FROM posts;";
        var result = _dbManager.ExecuteScalar(sql);
        return result != null ? Convert.ToInt32(result) : 0;
    }

    /// <summary>
    /// Conta posts por status
    /// </summary>
    public int CountByStatus(PostStatus status)
    {
        var sql = "SELECT COUNT(*) FROM posts WHERE status = @status;";
        var result = _dbManager.ExecuteScalar(sql, new SqliteParameter("@status", status.ToDatabaseString()));
        return result != null ? Convert.ToInt32(result) : 0;
    }

    /// <summary>
    /// Conta posts publicados hoje
    /// Usa localtime para sincronizar com valores armazenados em horário local
    /// </summary>
    public int CountPublishedToday()
    {
        var sql = @"
            SELECT COUNT(*) FROM posts
            WHERE status = @status
            AND date(published_at) = date('now', 'localtime');";

        var result = _dbManager.ExecuteScalar(sql,
            new SqliteParameter("@status", PostStatus.Publicado.ToDatabaseString()));
        return result != null ? Convert.ToInt32(result) : 0;
    }

    /// <summary>
    /// Obtém posts prontos para publicação (agendados com horário <= agora)
    /// Usa UTC para comparação consistente
    /// </summary>
    public List<Post> GetReadyToPublish()
    {
        var sql = @"
            SELECT * FROM posts
            WHERE status = @status
            AND scheduled_at <= @now
            ORDER BY scheduled_at ASC;";

        return _dbManager.ExecuteReaderList<Post>(reader => ReadPost(reader), sql,
            new SqliteParameter("@status", PostStatus.Agendado.ToDatabaseString()),
            new SqliteParameter("@now", DateTime.UtcNow.ToString("o")));
    }

    /// <summary>
    /// Lê post do DataReader
    /// </summary>
    private Post ReadPost(Microsoft.Data.Sqlite.SqliteDataReader reader)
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
            Tags = reader.IsDBNull(17) ? new List<string>() : System.Text.Json.JsonSerializer.Deserialize<List<string>>(reader.GetString(17)!),
            PreviewUrl = reader.IsDBNull(18) ? null : reader.GetString(18),
            LikeCount = reader.GetInt32(19),
            CommentCount = reader.GetInt32(20),
            ShareCount = reader.GetInt32(21),
            IsApproved = reader.IsDBNull(22) ? false : reader.GetInt32(22) == 1,
            IsFiltered = reader.IsDBNull(23) ? false : reader.GetInt32(23) == 1
        };
    }
}