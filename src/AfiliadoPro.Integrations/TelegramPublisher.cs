// Integrations/TelegramPublisher.cs - Publisher for Telegram

using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using AfiliadoPro.Core;

namespace AfiliadoPro.Integrations;

/// <summary>
/// Publisher for posts to Telegram
/// Uses Telegram Bot API
/// </summary>
public class TelegramPublisher
{
    private readonly HttpClient _httpClient;
    private readonly string _botToken;
    private readonly string _channelId;

    public TelegramPublisher(HttpClient httpClient, string botToken, string channelId)
    {
        _httpClient = httpClient;
        _httpClient.Timeout = TimeSpan.FromSeconds(30);
        _botToken = botToken;
        _channelId = channelId;
    }

    /// <summary>
    /// Publishes a post to the Telegram channel
    /// </summary>
    public async Task<string?> PublishAsync(Product product, string caption, string mediaPath, CancellationToken ct = default)
    {
        // Build message with inline keyboard
        var message = BuildMessage(product, caption);
        var keyboard = BuildInlineKeyboard(product);

        try
        {
            // Send photo with caption
            var result = await SendPhotoWithKeyboardAsync(mediaPath, message, keyboard, ct);
            return result;
        }
        catch (Exception ex)
        {
            // Try plain text if image fails
            var textResult = await SendTextWithKeyboardAsync(message, keyboard, ct);
            return textResult;
        }
    }

    /// <summary>
    /// Sends photo with inline keyboard
    /// </summary>
    private async Task<string?> SendPhotoWithKeyboardAsync(string mediaPath, string caption, InlineKeyboardMarkup? keyboard, CancellationToken ct)
    {
        // For production, would need to upload the file
        // For now, use a placeholder or link
        var mediaUrl = await GetMediaUrlAsync(mediaPath);

        var request = new
        {
            chat_id = _channelId,
            photo = mediaUrl,
            caption = caption,
            parse_mode = "HTML",
            reply_markup = keyboard?.ToDict()
        };

        var json = JsonSerializer.Serialize(request);
        var content = new StringContent(json, Encoding.UTF8, "application/json");

        var response = await _httpClient.PostAsync(
            $"https://api.telegram.org/bot{_botToken}/sendPhoto",
            content,
            ct);

        response.EnsureSuccessStatusCode();

        var responseJson = await response.Content.ReadAsStringAsync(ct);
        var doc = JsonDocument.Parse(responseJson);

        if (doc.RootElement.TryGetProperty("result", out var resultElement))
        {
            if (resultElement.TryGetProperty("message_id", out var messageId))
            {
                return messageId.GetString();
            }
            if (resultElement.TryGetProperty("id", out var id))
            {
                return id.GetString();
            }
        }

        return null;
    }

    /// <summary>
    /// Sends text with inline keyboard
    /// </summary>
    private async Task<string?> SendTextWithKeyboardAsync(string text, InlineKeyboardMarkup? keyboard, CancellationToken ct)
    {
        var request = new
        {
            chat_id = _channelId,
            text = text,
            parse_mode = "HTML",
            reply_markup = keyboard?.ToDict()
        };

        var json = JsonSerializer.Serialize(request);
        var content = new StringContent(json, Encoding.UTF8, "application/json");

        var response = await _httpClient.PostAsync(
            $"https://api.telegram.org/bot{_botToken}/sendMessage",
            content,
            ct);

        response.EnsureSuccessStatusCode();

        var responseJson = await response.Content.ReadAsStringAsync(ct);
        var doc = JsonDocument.Parse(responseJson);

        if (doc.RootElement.TryGetProperty("result", out var resultElement))
        {
            if (resultElement.TryGetProperty("message_id", out var messageId))
            {
                return messageId.GetString();
            }
        }

        return null;
    }

    /// <summary>
    /// Builds the HTML message for Telegram
    /// </summary>
    private string BuildMessage(Product product, string caption)
    {
        var sb = new StringBuilder();

        // Title in bold
        sb.AppendLine($"<b>{EscapeHtml(product.Title)}</b>");

        // Price
        if (product.Price.HasValue && product.Price.Value > 0)
        {
            var priceStr = FormatPrice(product.Price.Value);
            if (product.OriginalPrice.HasValue && product.OriginalPrice.Value > product.Price.Value)
            {
                var discount = ((product.OriginalPrice.Value - product.Price.Value) / product.OriginalPrice.Value * 100);
                sb.AppendLine($"💰 <s>{FormatPrice(product.OriginalPrice.Value)}</s> {priceStr} ({discount:F0}% off)");
            }
            else
            {
                sb.AppendLine($"💰 {priceStr}");
            }
        }

        // Rating
        if (product.Rating > 0)
        {
            sb.AppendLine($"⭐ {product.Rating:F1} • {product.SalesCount} sales");
        }

        // Description
        if (!string.IsNullOrWhiteSpace(product.TelegramDescription))
        {
            sb.AppendLine();
            sb.AppendLine(product.TelegramDescription);
        }

        // Additional caption
        if (!string.IsNullOrWhiteSpace(caption))
        {
            sb.AppendLine();
            sb.AppendLine(caption);
        }

        return sb.ToString();
    }

    /// <summary>
    /// Builds the inline keyboard with "View offer" button
    /// </summary>
    private InlineKeyboardMarkup BuildInlineKeyboard(Product product)
    {
        var buttons = new[]
        {
            new InlineKeyboardButton[]
            {
                new InlineKeyboardButton(
                    text: "🛒 View offer",
                    url: product.AffiliateUrl ?? product.ProductUrl ?? "#")
            }
        };

        return new InlineKeyboardMarkup(buttons);
    }

    /// <summary>
    /// Gets media URL (placeholder for real upload)
    /// </summary>
    private async Task<string?> GetMediaUrlAsync(string mediaPath)
    {
        // In production, would upload to a hosting service
        // or use the Bot's own image service
        // For now, return null to use plain text

        // For tests, return a placeholder image
        return "https://via.placeholder.com/400x400.png/FFFFFF/000000?text=Product";
    }

    /// <summary>
    /// Formats price with localized currency
    /// </summary>
    private static string FormatPrice(decimal price)
    {
        return $"Rp {price:N0}".Replace(",", ".");
    }

    /// <summary>
    /// Escapes HTML characters
    /// </summary>
    private static string EscapeHtml(string text)
    {
        return text
            .Replace("&", "&amp;")
            .Replace("<", "&lt;")
            .Replace(">", "&gt;")
            .Replace("[", "[")
            .Replace("]", "]");
    }

    /// <summary>
    /// Checks if the bot is active
    /// </summary>
    public async Task<bool> IsBotActiveAsync(CancellationToken ct = default)
    {
        try
        {
            var response = await _httpClient.GetAsync(
                $"https://api.telegram.org/bot{_botToken}/getMe",
                ct);

            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }

    /// <summary>
    /// Gets channel information
    /// </summary>
    public async Task<ChatInfo?> GetChatInfoAsync(CancellationToken ct = default)
    {
        var request = new
        {
            chat_id = _channelId
        };

        var json = JsonSerializer.Serialize(request);
        var content = new StringContent(json, Encoding.UTF8, "application/json");

        var response = await _httpClient.PostAsync(
            $"https://api.telegram.org/bot{_botToken}/getChat",
            content,
            ct);

        if (response.IsSuccessStatusCode)
        {
            var responseJson = await response.Content.ReadAsStringAsync(ct);
            var doc = JsonDocument.Parse(responseJson);

            if (doc.RootElement.TryGetProperty("result", out var resultElement))
            {
                return new ChatInfo
                {
                    Id = resultElement.TryGetProperty("id", out var id) ? id.GetInt64() : 0,
                    Title = resultElement.TryGetProperty("title", out var title) ? title.GetString() : null,
                    Type = resultElement.TryGetProperty("type", out var type) ? type.GetString() : "channel"
                };
            }
        }

        return null;
    }
}

/// <summary>
/// Inline keyboard representation
/// </summary>
public class InlineKeyboardMarkup
{
    private readonly InlineKeyboardButton[][] _buttons;

    public InlineKeyboardMarkup(InlineKeyboardButton[][] buttons)
    {
        _buttons = buttons;
    }

    public object ToDict()
    {
        return new
        {
            inline_keyboard = _buttons.Select(row =>
                row.Select(b => b.ToDict()).ToArray()).ToArray()
        };
    }
}

/// <summary>
/// Inline keyboard button
/// </summary>
public class InlineKeyboardButton
{
    public string Text { get; }
    public string? Url { get; }
    public string? CallbackData { get; }

    public InlineKeyboardButton(string text, string? url = null, string? callbackData = null)
    {
        Text = text;
        Url = url;
        CallbackData = callbackData;
    }

    public object ToDict()
    {
        var dict = new Dictionary<string, object>();

        if (!string.IsNullOrEmpty(Url))
            dict["url"] = Url;
        else if (!string.IsNullOrEmpty(CallbackData))
            dict["callback_data"] = CallbackData;

        dict["text"] = Text;

        return dict;
    }
}

/// <summary>
/// Chat information
/// </summary>
public class ChatInfo
{
    public long Id { get; set; }
    public string? Title { get; set; }
    public string? Type { get; set; }
}