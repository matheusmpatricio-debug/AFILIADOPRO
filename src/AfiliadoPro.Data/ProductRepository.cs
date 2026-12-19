// Database/ProductRepository.cs - Repositório de produtos

using System;
using System.Collections.Generic;
using System.Text.Json;
using Microsoft.Data.Sqlite;
using AfiliadoPro.Core;
using static AfiliadoPro.Core.EnumExtensions;

namespace AfiliadoPro.Data;

/// <summary>
/// Repositório para operações de produtos
/// </summary>
public class ProductRepository
{
    private readonly DatabaseManager _dbManager;

    public ProductRepository(DatabaseManager dbManager)
    {
        _dbManager = dbManager;
    }

    /// <summary>
    /// Obtém todos os produtos com paginação
    /// </summary>
    public List<Product> GetAll(int page = 0, int pageSize = 50, string? category = null)
    {
        var sql = category != null
            ? "SELECT * FROM products WHERE category = @category ORDER BY created_at DESC LIMIT @limit OFFSET @offset;"
            : "SELECT * FROM products ORDER BY created_at DESC LIMIT @limit OFFSET @offset;";

        var parameters = new List<SqliteParameter>
        {
            new("@limit", pageSize),
            new("@offset", page * pageSize)
        };

        if (!string.IsNullOrEmpty(category))
        {
            parameters.Add(new("@category", category));
        }

        return _dbManager.ExecuteReaderList<Product>(reader => ReadProduct(reader), sql, parameters.ToArray());
    }

    /// <summary>
    /// Busca produtos pelo nome/título
    /// </summary>
    public List<Product> Search(string keyword, int page = 0, int pageSize = 50)
    {
        var sql = @"
            SELECT * FROM products
            WHERE title LIKE @keyword OR title LIKE @keyword2
            ORDER BY created_at DESC
            LIMIT @limit OFFSET @offset;";

        var searchPattern = $"%{keyword}%";
        var searchPattern2 = $"%{keyword}%";

        return _dbManager.ExecuteReaderList<Product>(reader => ReadProduct(reader), sql,
            new SqliteParameter("@keyword", searchPattern),
            new SqliteParameter("@keyword2", searchPattern2),
            new SqliteParameter("@limit", pageSize),
            new SqliteParameter("@offset", page * pageSize));
    }

    /// <summary>
    /// Obtém um produto pelo ID
    /// </summary>
    public Product? GetById(int id)
    {
        return _dbManager.GetProductById(id);
    }

    /// <summary>
    /// Obtém produto pela combinação marketplace + external_id
    /// </summary>
    public Product? GetByExternalId(string marketplace, string externalId)
    {
        var productId = _dbManager.GetProductId(marketplace, externalId);

        if (productId > 0)
        {
            return _dbManager.GetProductById(productId);
        }

        return null;
    }

    /// <summary>
    /// Salva um produto (insert ou update)
    /// </summary>
    public int Save(Product product)
    {
        return _dbManager.UpsertProduct(product);
    }

    /// <summary>
    /// Exclui um produto pelo ID
    /// </summary>
    public bool Delete(int id)
    {
        var sql = "DELETE FROM products WHERE id = @id;";
        var rows = _dbManager.ExecuteUpdate(sql, new SqliteParameter("@id", id));
        return rows > 0;
    }

    /// <summary>
    /// Obtém contagem total de produtos
    /// </summary>
    public int Count()
    {
        var sql = "SELECT COUNT(*) FROM products;";
        var result = _dbManager.ExecuteScalar(sql);
        return result != null ? Convert.ToInt32(result) : 0;
    }

    /// <summary>
    /// Conta produtos por status
    /// </summary>
    public int CountByStatus(ProductStatus status)
    {
        var sql = "SELECT COUNT(*) FROM products WHERE status = @status;";
        var result = _dbManager.ExecuteScalar(sql, new SqliteParameter("@status", status.ToDatabaseString()));
        return result != null ? Convert.ToInt32(result) : 0;
    }

    /// <summary>
    /// Lê produto do DataReader
    /// </summary>
    private Product? ReadProduct(SqliteDataReader reader)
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
            Platforms = reader.IsDBNull(30) ? "{}" : reader.GetString(30),
            ImagePath = reader.IsDBNull(31) ? null : reader.GetString(31),
            // Novos campos (migração V001)
            IsReviewed = reader.IsDBNull(32) ? false : reader.GetInt32(32) == 1,
            LastStockCheck = reader.IsDBNull(33) ? null : DateTime.Parse(reader.GetString(33)),
            RetryCount = reader.IsDBNull(34) ? 0 : reader.GetInt32(34),
            Notes = reader.IsDBNull(35) ? null : reader.GetString(35),
            PlatformUrls = reader.IsDBNull(36) ? null : reader.GetString(36)
        };
    }
}