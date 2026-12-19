// Database/DeduplicationService.cs - Serviço de anti-repetição

using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using Microsoft.Data.Sqlite;
using AfiliadoPro.Core;
using static AfiliadoPro.Core.EnumExtensions;

namespace AfiliadoPro.Data;

/// <summary>
/// Serviço para prevenir publicações duplicadas
/// </summary>
public class DeduplicationService
{
    private readonly DatabaseManager _dbManager;
    private readonly int _lookbackDays;

    // Cache em memória para evitar queries desnecessárias
    private readonly ConcurrentDictionary<int, DateTime> _publishedProductsCache = new();

    public DeduplicationService(DatabaseManager dbManager, int lookbackDays = 7)
    {
        _dbManager = dbManager;
        _lookbackDays = lookbackDays;
    }

    /// <summary>
    /// Verifica se um produto já foi publicado recentemente
    /// Usa UTC para sincronizar com valores armazenados em UTC
    /// </summary>
    public bool IsRecentlyPublished(int productId)
    {
        // Verificar cache primeiro
        if (_publishedProductsCache.TryGetValue(productId, out var publishedAt))
        {
            return DateTime.UtcNow.Subtract(publishedAt).TotalDays <= _lookbackDays;
        }

        // Verificar no banco - calcular data limite em C# e comparar
        var cutoffDate = DateTime.UtcNow.AddDays(-_lookbackDays).ToString("yyyy-MM-dd");

        var sql = @"
            SELECT COUNT(*) FROM posts
            WHERE product_id = @product_id
            AND status = @status
            AND date(published_at) >= @cutoff_date;";

        var result = _dbManager.ExecuteScalar(sql,
            new SqliteParameter("@product_id", productId),
            new SqliteParameter("@status", PostStatus.Publicado.ToDatabaseString()),
            new SqliteParameter("@cutoff_date", cutoffDate));

        return Convert.ToInt32(result) > 0;
    }

    /// <summary>
    /// Obtém IDs de produtos publicados recentemente
    /// </summary>
    public HashSet<int> GetRecentlyPublishedIds(int days)
    {
        var productIds = _dbManager.RecentlyPostedOffers(days);
        var ids = new HashSet<int>(productIds);

        // Atualizar cache com UTC
        foreach (var id in productIds)
        {
            _publishedProductsCache.TryAdd(id, DateTime.UtcNow);
        }

        return ids;
    }

    /// <summary>
    /// Filtra produtos que não foram publicados recentemente
   ///
    public List<Product> FilterAlreadyPublished(List<Product> products)
    {
        var publishedIds = GetRecentlyPublishedIds(_lookbackDays);
        return products.Where(p => !publishedIds.Contains(p.Id)).ToList();
    }

    /// <summary>
    /// Marca um produto como publicado (para cache)
    /// </summary>
    public void MarkAsPublished(int productId)
    {
        _publishedProductsCache.TryAdd(productId, DateTime.UtcNow);
    }

    /// <summary>
    /// Limpa o cache (útil após restauração de backup)
    /// </summary>
    public void ClearCache()
    {
        _publishedProductsCache.Clear();
    }

    /// <summary>
    /// Verifica se existe post para um produto em uma data específica
    /// </summary>
    public bool HasPostOnDate(int productId, DateTime date)
    {
        return _dbManager.HasPostOnDate(productId, date);
    }

    /// <summary>
    /// Obtém produtos já publicados hoje
    /// </summary>
    public List<int> GetTodayPublished()
    {
        return _dbManager.RecentlyPostedOffers(1);
    }
}