// Core/ProductScorer.cs - Calcula score de produtos

using System;
using System.Collections.Generic;
using System.Linq;
using AfiliadoPro.Core;

namespace AfiliadoPro.Core;

/// <summary>
/// Calcula o score dos produtos com base em múltiplos fatores
/// </summary>
public class ProductScorer
{
    private readonly ScoringConfig? _defaultScoringConfig;
    private readonly FilterConfig? _defaultFilterConfig;

    /// <summary>
    /// Construtor padrão para uso com injeção de dependência ou testes
    /// </summary>
    public ProductScorer()
    {
        _defaultScoringConfig = null;
        _defaultFilterConfig = null;
    }

    /// <summary>
    /// Construtor com configurações explícitas
    /// </summary>
    public ProductScorer(ScoringConfig config, FilterConfig? filterConfig = null)
    {
        _defaultScoringConfig = config;
        _defaultFilterConfig = filterConfig;
    }

    /// <summary>
    /// Normaliza um valor para escala 0-100 com base no peso
    /// </summary>
    public static double NormalizeRating(decimal rating, decimal max = 5.0m)
    {
        if (rating <= 0)
            return 0.0;

        // 5 estrelas = 100, 1 estrela = 60, abaixo de 1 = 0
        var normalized = Math.Max(0.0, Math.Min(100.0, (double)rating / 5.0 * 100.0));
        return normalized;
    }

    /// <summary>
    /// Normaliza um valor para escala 0-100 com base no peso
    /// </summary>
    public double Normalize(string key, object value, Dictionary<string, double> weights)
    {
        var weight = weights.GetValueOrDefault(key, 1.0);

        return key switch
        {
            "rating" => NormalizeRating(Convert.ToDouble(value ?? 0), weight),
            "reviews_count" => NormalizeReviewsCount(Convert.ToInt32(value ?? 0), weight),
            "sales_count" => NormalizeSalesCount(Convert.ToInt32(value ?? 0), weight),
            "discount_pct" => NormalizeDiscount(Convert.ToDouble(value ?? 0), weight),
            "seller_reputation" => NormalizeSellerReputation(value?.ToString() ?? "", weight),
            _ => 0.0
        };
    }

    /// <summary>
    /// Normaliza o rating (0-5 estrelas → 0-100)
    /// </summary>
    private double NormalizeRating(double rating, double weight)
    {
        if (rating <= 0)
            return 0.0;

        // 5 estrelas = 100, 1 estrela = 60, abaixo de 1 = 0
        var normalized = Math.Max(0, Math.Min(100, (rating / 5.0) * 100));
        return normalized * (weight / 100.0);
    }

    /// <summary>
    /// Normaliza o número de avaliações
    /// </summary>
    private double NormalizeReviewsCount(int reviews, double weight)
    {
        if (reviews <= 0)
            return 0.0;

        // Logarítmico: 0 reviews = 0, 10 reviews = ~30, 100 reviews = ~60, 1000+ reviews = 100
        var normalized = Math.Min(100, 10 * Math.Log10(reviews + 1));
        return normalized * (weight / 100.0);
    }

    /// <summary>
    /// Normaliza o número de vendas
    /// </summary>
    private double NormalizeSalesCount(int sales, double weight)
    {
        if (sales <= 0)
            return 0.0;

        // Logarítmico: 0 vendas = 0, 10 vendas = ~30, 100 vendas = ~60, 1000+ vendas = 100
        var normalized = Math.Min(100, 10 * Math.Log10(sales + 1));
        return normalized * (weight / 100.0);
    }

    /// <summary>
    /// Normaliza o percentual de desconto
    /// </summary>
    private double NormalizeDiscount(double discount, double weight)
    {
        if (discount <= 0)
            return 0.0;

        // 100% desconto = 100, 0% = 0
        var normalized = Math.Min(100, discount);
        return normalized * (weight / 100.0);
    }

    /// <summary>
    /// Normaliza a reputação do vendedor
    /// </summary>
    private double NormalizeSellerReputation(object value, double weight)
    {
        if (value is not string reputation || string.IsNullOrEmpty(reputation))
            return 0.0;

        reputation = reputation.ToLowerInvariant().Trim();

        return reputation switch
        {
            "platinum" => 100.0,
            "gold" => 85.0,
            "silver" => 60.0,
            "bronze" => 40.0,
            "premium" => 90.0,
            _ => 20.0
        } * (weight / 100.0);
    }

    /// <summary>
    /// Calcula o score total de um produto (método legado que delega para a sobrecarga)
    /// </summary>
    public decimal ScoreProduct(Product product)
    {
        return ScoreProduct(product, new Settings
        {
            ScoringConfig = _defaultScoringConfig ?? new ScoringConfig(),
            FilterConfig = _defaultFilterConfig
        });
    }

    /// <summary>
    /// Calcula o score total de um produto com base nas configurações do usuário
    /// Retorna o score como decimal (0-100)
    /// </summary>
    public decimal ScoreProduct(Product product, Settings settings)
    {
        var scoringConfig = settings.ScoringConfig ?? new ScoringConfig();
        var filterConfig = settings.FilterConfig;

        var components = new Dictionary<string, double>
        {
            ["rating"] = Normalize("rating", (object)(product.Rating ?? 0m),
                new() { ["rating"] = scoringConfig.RatingWeight }),
            ["reviews_count"] = Normalize("reviews_count", (object)(product.ReviewsCount ?? 0),
                new() { ["reviews_count"] = scoringConfig.ReviewsCountWeight }),
            ["sales_count"] = Normalize("sales_count", (object)(product.SalesCount ?? 0),
                new() { ["sales_count"] = scoringConfig.SalesCountWeight }),
            ["discount_pct"] = Normalize("discount_pct", (object)(product.DiscountPct ?? 0m),
                new() { ["discount_pct"] = scoringConfig.DiscountWeight }),
            ["seller_reputation"] = Normalize("seller_reputation", (object)(product.SellerReputation ?? ""),
                new() { ["seller_reputation"] = scoringConfig.SellerReputationWeight })
        };

        var totalScore = components.Sum(kvp => kvp.Value);

        // Aplicar penalidades
        totalScore = ApplyPenalties(product, totalScore);

        // Verificar aprovação baseada no threshold
        return Math.Round((decimal)totalScore, 2);
    }

    /// <summary>
    /// Aplica penalidades adicionais ao score
    /// </summary>
    private double ApplyPenalties(Product product, double score)
    {
        // Penalidade por produto sem estoque
        if (product.LiveStatus == ProductLiveStatus.SemEstoque)
            score -= 30;

        // Penalidade por produto removido
        if (product.LiveStatus == ProductLiveStatus.Removido)
            score -= 50;

        // Penalidade por preço alterado
        if (product.LiveStatus == ProductLiveStatus.PrecoAlterado)
            score -= 10;

        return Math.Max(0, score);
    }

    /// <summary>
    /// Verifica se o produto passa nos filtros configurados
    /// </summary>
    private bool IsApprovedByFilters(Product product, FilterConfig? filterConfig)
    {
        if (filterConfig == null)
            return true;

        // Rating mínimo
        if (filterConfig.MinRating.HasValue &&
            Convert.ToDouble(product.Rating ?? 0) < filterConfig.MinRating.Value)
            return false;

        // Preço máximo
        if (filterConfig.MaxPrice.HasValue &&
            (product.Price ?? decimal.MaxValue) > filterConfig.MaxPrice.Value)
            return false;

        // Desconto mínimo
        if (filterConfig.MinDiscount.HasValue &&
            (double)(product.DiscountPct ?? 0) < filterConfig.MinDiscount.Value)
            return false;

        // Vendas mínimas
        if (filterConfig.MinSales.HasValue &&
            (product.SalesCount ?? 0) < filterConfig.MinSales.Value)
            return false;

        // Frete grátis obrigatório
        if (filterConfig.RequireFreeShipping && product.FreeShipping != 1)
            return false;

        return true;
    }

    /// <summary>
    /// Aprova produtos com base no score e filtros
    /// </summary>
    public List<Product> Approved(List<Product> products, Settings settings, FilterConfig filterConfig)
    {
        var scoringConfig = settings.ScoringConfig ?? new ScoringConfig();
        var results = new List<Product>();

        foreach (var product in products)
        {
            var score = ScoreProduct(product, settings);

            // Verificar se passa nos filtros
            if (!IsApprovedByFilters(product, filterConfig))
            {
                product.Status = ProductStatus.Candidato;
                continue;
            }

            // Verificar se o score é suficiente para aprovação
            if ((double)score >= scoringConfig.ApprovalThreshold)
            {
                product.Status = ProductStatus.Aprovado;
                product.ScoreCalculated = (decimal)score;
                results.Add(product);
            }
            else
            {
                product.Status = ProductStatus.Candidato;
            }
        }

        return results;
    }

    /// <summary>
    /// Ranqueia produtos para o ciclo de publicação
    /// Prioriza por score e antiguidade
    /// </summary>
    public List<Product> RankForCycle(List<Product> products, Settings settings, FilterConfig filterConfig)
    {
        var approved = Approved(products, settings, filterConfig);

        var maxProducts = filterConfig.MaxProductsPerCycle ?? 20;

        return approved
            .OrderByDescending(p => p.ScoreCalculated ?? 0)
            .ThenBy(p => p.CreatedAt)
            .Take(maxProducts)
            .ToList();
    }
}