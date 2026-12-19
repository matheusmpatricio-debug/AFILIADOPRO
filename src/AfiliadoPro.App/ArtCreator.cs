// App/ArtCreator.cs - Criador de artes para publicações

using System;
using System.IO;
using System.Threading.Tasks;
using System.Collections.Generic;
using SkiaSharp;
using AfiliadoPro.Core;

namespace AfiliadoPro.App;

/// <summary>
/// Criador de artes para posts de Instagram/Telegram
/// Gera imagens com template profissional para feed e stories
/// </summary>
public class ArtCreator
{
    private readonly string _templatePath;

    // Dimensões padrão
    public const int FeedWidth = 1080;
    public const int FeedHeight = 1350;
    public const int StoryWidth = 1080;
    public const int StoryHeight = 1920;

    public ArtCreator(string templatePath = "")
    {
        _templatePath = templatePath;
    }

    /// <summary>
    /// Gera arte para feed do Instagram
    /// </summary>
    public async Task<string> CreateFeedArtAsync(Product product, string outputPath)
    {
        return await CreateArtAsync(product, outputPath, FeedWidth, FeedHeight, ArtType.Feed);
    }

    /// <summary>
    /// Gera arte para story do Instagram/Telegram
    /// </summary>
    public async Task<string> CreateStoryArtAsync(Product product, string outputPath)
    {
        return await CreateArtAsync(product, outputPath, StoryWidth, StoryHeight, ArtType.Story);
    }

    /// <summary>
    /// Cria a arte com base no tipo
    /// </summary>
    private async Task<string> CreateArtAsync(Product product, string outputPath, int width, int height, ArtType type)
    {
        await Task.CompletedTask; // Simulação assíncrona

        // Criar bitmap
        using var bitmap = new SKBitmap(width, height);
        using var canvas = new SKCanvas(bitmap);

        // Preencher cor de fundo (branco)
        canvas.Clear(SKColors.White);

        // Carregar e redimensionar imagem do produto
        if (!string.IsNullOrEmpty(product.ImageUrl))
        {
            await AddProductImageAsync(canvas, product.ImageUrl, width, height);
        }

        // Adicionar overlay de desconto
        if (product.DiscountPct.HasValue && product.DiscountPct.Value > 0)
        {
            AddDiscountBadge(canvas, product.DiscountPct.Value, width, height);
        }

        // Adicionar título
        AddTitle(canvas, product.Title, width, height, type);

        // Adicionar preço
        AddPrice(canvas, product.Price ?? 0, product.OriginalPrice, width, height, type);

        // Adicionar CTA
        AddCallToAction(canvas, width, height, type);

        // Salvar imagem
        using var image = SKImage.FromBitmap(bitmap);
        using var data = image.Encode(SKEncodedImageFormat.Png, 90);
        using var stream = File.OpenWrite(outputPath);
        data.SaveTo(stream);

        return outputPath;
    }

    /// <summary>
    /// Adiciona a imagem do produto na arte
    /// </summary>
    private async Task AddProductImageAsync(SKCanvas canvas, string imageUrl, int width, int height)
    {
        // Em produção, faria download da imagem real
        // Por ora, criamos um placeholder colorido
        await Task.CompletedTask;

        // Criar um retângulo na lateral esquerda para a imagem
        var imageWidth = width * 0.4f;
        var imageHeight = height;

        // Pintar um retângulo como placeholder
        using var paint = new SKPaint
        {
            Color = new SKColor(245, 245, 245),
            IsAntialias = true
        };

        canvas.DrawRect(0, 0, imageWidth, imageHeight, paint);
    }

    /// <summary>
    /// Adiciona selo de desconto
    /// </summary>
    private void AddDiscountBadge(SKCanvas canvas, decimal discount, int width, int height)
    {
        var badgeWidth = 120;
        var badgeHeight = 60;

        // Criar badge vermelho
        using var paint = new SKPaint
        {
            Color = new SKColor(244, 67, 54),
            IsAntialias = true
        };

        canvas.DrawRect(width - badgeWidth - 20, 20, width - 20, 20 + badgeHeight, paint);

        // Desenhar texto do desconto
        using var textPaint = new SKPaint
        {
            Color = SKColors.White,
            IsAntialias = true,
            TextSize = 32,
            Typeface = SKTypeface.FromFamilyName("Arial", SKFontStyle.Bold)
        };

        var text = $"-{discount:0}%";
        var textWidth = textPaint.MeasureText(text);
        canvas.DrawText(text, width - badgeWidth + (badgeWidth - textWidth) / 2, 50, textPaint);
    }

    /// <summary>
    /// Adiciona o título do produto
    /// </summary>
    private void AddTitle(SKCanvas canvas, string title, int width, int height, ArtType type)
    {
        var textX = width * 0.45f;
        var startY = 80;

        var fontSize = type == ArtType.Feed ? 48 : 36;
        var lineSpacing = fontSize * 1.2f;

        // Dividir texto em linhas
        var lines = SplitText(title, 28);
        var currentY = startY;

        using var paint = new SKPaint
        {
            Color = SKColors.Black,
            IsAntialias = true,
            TextSize = fontSize,
            Typeface = SKTypeface.FromFamilyName("Arial", SKFontStyle.Bold)
        };

        foreach (var line in lines)
        {
            var textWidth = paint.MeasureText(line);
            canvas.DrawText(line, textX, currentY, paint);
            currentY += (int)lineSpacing;
        }
    }

    /// <summary>
    /// Adiciona os preços
    /// </summary>
    private void AddPrice(SKCanvas canvas, decimal price, decimal? originalPrice, int width, int height, ArtType type)
    {
        var fontSize = type == ArtType.Feed ? 56 : 42;
        var startY = type == ArtType.Feed ? height - 400 : height - 600;

        var textX = width * 0.45f;

        // Preço atual em destaque
        using var pricePaint = new SKPaint
        {
            Color = new SKColor(244, 67, 54),
            IsAntialias = true,
            TextSize = fontSize,
            Typeface = SKTypeface.FromFamilyName("Arial", SKFontStyle.Bold)
        };

        var priceText = $"Rp {price:N0}";
        canvas.DrawText(priceText, textX, startY, pricePaint);

        // Preço original riscado (se maior que o atual)
        if (originalPrice.HasValue && originalPrice.Value > price)
        {
            using var originalPaint = new SKPaint
            {
                Color = SKColors.Gray,
                IsAntialias = true,
                TextSize = fontSize - 10,
                Typeface = SKTypeface.FromFamilyName("Arial", SKFontStyle.Normal)
            };

            var originalText = $"Rp {originalPrice.Value:N0}";
            canvas.DrawText(originalText, textX, startY + 60, originalPaint);
        }
    }

    /// <summary>
    /// Adiciona CTA (Call to Action)
    /// </summary>
    private void AddCallToAction(SKCanvas canvas, int width, int height, ArtType type)
    {
        var fontSize = type == ArtType.Feed ? 44 : 38;
        var y = type == ArtType.Feed ? height - 150 : height - 200;
        var textX = width * 0.5f;

        // Botão "Ver Oferta"
        var buttonWidth = 300;
        var buttonHeight = 80;
        var buttonX = (width - buttonWidth) / 2;
        var buttonY = y;

        // Desenhar botão
        using var buttonPaint = new SKPaint
        {
            Color = new SKColor(255, 152, 0),
            IsAntialias = true
        };

        canvas.DrawRect(buttonX, buttonY, buttonX + buttonWidth, buttonY + buttonHeight, buttonPaint);

        // Texto do botão
        using var textPaint = new SKPaint
        {
            Color = SKColors.White,
            IsAntialias = true,
            TextSize = fontSize - 4,
            Typeface = SKTypeface.FromFamilyName("Arial", SKFontStyle.Bold)
        };

        var buttonText = "👉 VER OFERTA";
        var buttonTextWidth = textPaint.MeasureText(buttonText);
        canvas.DrawText(buttonText, buttonX + (buttonWidth - buttonTextWidth) / 2, buttonY + 55, textPaint);
    }

    /// <summary>
    /// Divide texto em linhas cabíveis
    /// </summary>
    private List<string> SplitText(string text, int maxCharsPerLine)
    {
        var lines = new List<string>();
        var words = text.Split(' ', StringSplitOptions.RemoveEmptyEntries);

        var currentLine = string.Empty;

        foreach (var word in words)
        {
            var testLine = string.IsNullOrEmpty(currentLine) ? word : $"{currentLine} {word}";

            if (testLine.Length <= maxCharsPerLine)
            {
                currentLine = testLine;
            }
            else
            {
                if (!string.IsNullOrEmpty(currentLine))
                {
                    lines.Add(currentLine);
                }
                currentLine = word;
            }
        }

        if (!string.IsNullOrEmpty(currentLine))
        {
            lines.Add(currentLine);
        }

        return lines;
    }

    /// <summary>
    /// Limpa recursos temporários
    /// </summary>
    public void Cleanup(string outputPath)
    {
        if (File.Exists(outputPath))
        {
            try
            {
                File.Delete(outputPath);
            }
            catch
            {
                // Ignorar erros de limpeza
            }
        }
    }
}

/// <summary>
/// Tipo de arte a ser criada
/// </summary>
public enum ArtType
{
    Feed,
    Story
}