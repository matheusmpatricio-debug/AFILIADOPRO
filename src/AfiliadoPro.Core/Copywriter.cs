// Core/Copywriter.cs - Gera legendas e textos para publicações

using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using AfiliadoPro.Core;

namespace AfiliadoPro.Core;

/// <summary>
/// Resultado da geração de caption
/// </summary>
public class CaptionResult
{
    /// <summary>
    /// Legenda completa
    /// </summary>
    public string Caption { get; set; } = string.Empty;

    /// <summary>
    /// Hashtags sugeridas
    /// </summary>
    public List<string> Hashtags { get; set; } = new();

    /// <summary>
    /// Texto alternativo para imagem (alt text)
    /// </summary>
    public string AltText { get; set; } = string.Empty;

    /// <summary>
    /// Título do post
    /// </summary>
    public string Title { get; set; } = string.Empty;
}

/// <summary>
/// Gera legendas, hashtags e textos para publicações
/// </summary>
public class Copywriter
{
    private readonly Settings _settings;

    // Hashtags por pilar
    private static readonly Dictionary<string, List<string>> HashtagCategories = new()
    {
        ["tecnologia"] = new()
        {
            "#tecnologia", "#tech", "#gadgets", "#eletronicos", "#inovacao",
            "#inovaçãoTecnológica", "#produtoTecnológico"
        },
        ["casa"] = new()
        {
            "#casa", "#decoracao", "#mobs", "#organizacao", "#casaBonita",
            "#decor", "#decoracaoDeInteriores", "#móveis"
        },
        ["geral"] = new()
        {
            "#oferta", "#desconto", "#promocao", "#produto", "#compreAgora",
            "#confiabilidade", "#qualidade", "#conferencia", "#melhorprecos"
        }
    };

    public Copywriter()
    {
        _settings = new Settings();
    }

    public Copywriter(Settings settings)
    {
        _settings = settings ?? new Settings();
    }

    /// <summary>
    /// Gera caption completo para um produto (Instagram por padrão)
    /// </summary>
    public CaptionResult GenerateCaption(Product product, Settings? settings = null)
    {
        return GenerateCaption(product, settings, PlatformType.Instagram);
    }

    /// <summary>
    /// Gera caption completo para um produto com plataforma específica
    /// </summary>
    public CaptionResult GenerateCaption(Product product, Settings? settings, PlatformType platform)
    {
        var effectiveSettings = settings ?? _settings;
        var caption = new StringBuilder();
        var hashtags = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        // Título chamativo
        var title = GenerateTitle(product);
        caption.AppendLine(title);
        caption.AppendLine();

        // Informações do produto
        caption.AppendLine(GenerateInfoSection(product));
        caption.AppendLine();

        // Call to action
        caption.AppendLine(GenerateCTA(product, platform, effectiveSettings));

        // Custom message (se configurado)
        if (effectiveSettings.UseCustomMessages && !string.IsNullOrEmpty(product.ClientMessage))
        {
            caption.AppendLine();
            caption.AppendLine(product.ClientMessage);
        }

        // Telegram description (se configurado)
        if (effectiveSettings.UseTelegramDescriptions && !string.IsNullOrEmpty(product.TelegramDescription))
        {
            // Em versões futuras, pode ser separado
        }

        // Hashtags
        AddHashtags(product, hashtags, platform);

        return new CaptionResult
        {
            Caption = caption.ToString().Trim(),
            Hashtags = hashtags.ToList(),
            AltText = GenerateAltText(product),
            Title = title
        };
    }

    /// <summary>
    /// Gera caption completo para um produto com plataforma específica (método principal)
    /// </summary>
    private CaptionResult GenerateCaptionInternal(Product product, Settings settings, PlatformType platform)
    {
        var caption = new StringBuilder();
        var hashtags = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        // Usar settings fornecido ou padrão
        var effectiveSettings = settings ?? _settings;

        // Título chamativo
        var title = GenerateTitle(product);
        caption.AppendLine(title);
        caption.AppendLine();

        // Informações do produto
        caption.AppendLine(GenerateInfoSection(product));
        caption.AppendLine();

        // Call to action
        caption.AppendLine(GenerateCTA(product, platform, effectiveSettings));

        // Custom message (se configurado)
        if (effectiveSettings.UseCustomMessages && !string.IsNullOrEmpty(product.ClientMessage))
        {
            caption.AppendLine();
            caption.AppendLine(product.ClientMessage);
        }

        // Telegram description (se configurado)
        if (effectiveSettings.UseTelegramDescriptions && !string.IsNullOrEmpty(product.TelegramDescription))
        {
            // Em versões futuras, pode ser separado
        }

        // Hashtags
        AddHashtags(product, hashtags, platform);

        return new CaptionResult
        {
            Caption = caption.ToString().Trim(),
            Hashtags = hashtags.ToList(),
            AltText = GenerateAltText(product),
            Title = title
        };
    }

    /// <summary>
    /// Gera um título chamativo
    /// </summary>
    private string GenerateTitle(Product product)
    {
        var discount = product.DiscountPct?.ToString("F0") ?? "0";
        var price = product.Price?.ToString("N2") ?? "0,00";
        var originalPrice = product.OriginalPrice?.ToString("N2") ?? price;

        if (product.DiscountPct > 0)
        {
            return $"🔥 {product.Title} - {discount}% OFF! R$ {price} (de R$ {originalPrice}) 🔥";
        }

        return $"✨ {product.Title} - R$ {price} ✨";
    }

    /// <summary>
    /// Gera a seção de informações do produto
    /// </summary>
    private string GenerateInfoSection(Product product)
    {
        var lines = new List<string>();

        // Frete grátis
        if (product.FreeShipping == 1)
        {
            lines.Add("📦 Frete Grátis!");
        }

        // Vendas/ratings
        if (product.SalesCount > 0)
        {
            lines.Add($"📊 {product.SalesCount} vendidas");
        }

        if (product.Rating.HasValue && product.Rating > 0)
        {
            var ratingStars = string.Concat(Enumerable.Repeat("⭐️ ", (int)product.Rating));
            lines.Add($"{ratingStars.Trim()} ({product.Rating:F1})");
        }

        // Vendedor
        if (!string.IsNullOrEmpty(product.SellerName))
        {
            lines.Add($"Vendedor: {product.SellerName}");
        }

        // Reputation
        if (!string.IsNullOrEmpty(product.SellerReputation))
        {
            lines.Add($"Reputação: {product.SellerReputation}");
        }

        // Parcelamento
        if (product.Installments.HasValue && product.InstallmentValue.HasValue)
        {
            lines.Add($"💳 {product.Installments}x de R$ {product.InstallmentValue:F2}");
        }

        return string.Join(" • ", lines);
    }

    /// <summary>
    /// Gera o call to action
    /// </summary>
    private string GenerateCTA(Product product, PlatformType platform, Settings settings)
    {
        var sb = new StringBuilder();
        sb.AppendLine();

        if (settings.AutoPublish)
        {
            sb.AppendLine("Clique no link e confira! 👇");
        }
        else
        {
            sb.AppendLine("Link na bio! 👆");
        }

        // Diferenciação por plataforma
        if (platform == PlatformType.Telegram)
        {
            sb.AppendLine("\n📲 Clique aqui para comprar:");
        }

        return sb.ToString().Trim();
    }

    /// <summary>
    /// Adiciona hashtags relevantes
    /// </summary>
    private void AddHashtags(Product product, HashSet<string> hashtags, PlatformType platform)
    {
        // Categorias
        if (!string.IsNullOrEmpty(product.Category))
        {
            var category = product.Category.ToLowerInvariant().Trim();
            if (HashtagCategories.ContainsKey(category))
            {
                foreach (var tag in HashtagCategories[category])
                {
                    hashtags.Add(tag);
                }
            }
        }

        // Hashtags do título
        var words = ExtractWords(product.Title);
        foreach (var word in words.Take(3))
        {
            hashtags.Add($"#{word}");
        }

        // Hashtags gerais
        foreach (var tag in HashtagCategories["geral"])
        {
            hashtags.Add(tag);
        }

        // Adicionar marca se configurada
        if (!string.IsNullOrEmpty(product.SellerName))
        {
            hashtags.Add($"@{product.SellerName.Replace(" ", "")}");
        }

        // Hashtags específicas por plataforma
        if (platform == PlatformType.Telegram)
        {
            hashtags.Add("#oferta");
            hashtags.Add("#desconto");
        }
    }

    /// <summary>
    /// Extrai palavras do título para hashtags
    /// </summary>
    private List<string> ExtractWords(string title)
    {
        var words = new List<string>();

        // Limpar título
        var cleanTitle = title
            .Replace("🔥", "")
            .Replace("✨", "")
            .Replace("-", " ")
            .Replace("R$", "")
            .Replace("%", "")
            .Replace("de", " ")
            .Split(' ', StringSplitOptions.RemoveEmptyEntries);

        foreach (var word in cleanTitle)
        {
            var cleanWord = word
                .Trim()
                .TrimEnd('0', '1', '2', '3', '4', '5', '6', '7', '8', '9')
                .TrimEnd(',');

            if (cleanWord.Length > 3 && cleanWord.Length < 15)
            {
                words.Add(cleanWord.ToLowerInvariant());
            }
        }

        return words;
    }

    /// <summary>
    /// Gera texto alternativo para imagem (alt text)
    /// </summary>
    public string GenerateAltText(Product product)
    {
        var sb = new StringBuilder();

        sb.Append(product.Title);

        if (product.DiscountPct.HasValue && product.DiscountPct > 0)
        {
            sb.Append($" com {product.DiscountPct:F0}% de desconto");
        }

        if (product.Price.HasValue)
        {
            sb.Append($" por R$ {product.Price:F2}");
        }

        if (!string.IsNullOrEmpty(product.Category))
        {
            sb.Append($" categoria {product.Category}");
        }

        return sb.ToString();
    }

    /// <summary>
    /// Gera apenas o alt text
    /// </summary>
    public string AltText(Product product)
    {
        return GenerateAltText(product);
    }

    /// <summary>
    /// Gera hashtags por pilar
    /// </summary>
    public List<string> GetHashtagsByCategory(string category)
    {
        return HashtagCategories.GetValueOrDefault(category, HashtagCategories["geral"]);
    }

    /// <summary>
    /// Formata o texto para Instagram (limites de caracteres)
    /// </summary>
    public string FormatForInstagram(CaptionResult result)
    {
        // Instagram aceita até 2200 caracteres
        var caption = result.Caption;
        if (caption.Length > 2200)
        {
            caption = caption[..2197] + "...";
        }

        return $"{caption}\n\n{string.Join(" ", result.Hashtags)}";
    }

    /// <summary>
    /// Formata o texto para Telegram
    /// </summary>
    public string FormatForTelegram(CaptionResult result)
    {
        // Telegram aceita até 4096 caracteres
        var caption = result.Caption;
        return $"{caption}\n\n{string.Join(" ", result.Hashtags)}";
    }
}