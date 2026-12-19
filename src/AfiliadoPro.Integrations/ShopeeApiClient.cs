// ShopeeApiClient.cs - Shopee API client
// Implements SHA256 authentication and Shopee Open API endpoints

using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using AfiliadoPro.Core;

namespace AfiliadoPro.Integrations;

/// <summary>
/// Client for Shopee API integration
/// </summary>
public class ShopeeApiClient
{
    private readonly HttpClient _httpClient;
    private readonly string _appId;
    private readonly string _secret;
    private readonly long _shopId;

    /// <summary>
    /// Constructor for Shopee API client
    /// </summary>
    /// <param name="appId">Shopee App ID</param>
    /// <param name="secret">Shopee Secret</param>
    /// <param name="shopId">Shopee Shop ID</param>
    public ShopeeApiClient(string appId, string secret, long shopId)
    {
        _appId = appId;
        _secret = secret;
        _shopId = shopId;

        _httpClient = new HttpClient
        {
            Timeout = TimeSpan.FromSeconds(30)
        };
    }

    /// <summary>
    /// Generates the SHA256 signature required by Shopee API
    /// Format: SHA256(AppId + Timestamp + Payload + Secret)
    /// </summary>
    /// <param name="payload">Request payload (JSON string)</param>
    /// <param name="timestamp">Timestamp in milliseconds</param>
    /// <returns>Lowercase hexadecimal hash</returns>
    private string GenerateSignature(string payload, long timestamp)
    {
        var message = $"{_appId}{timestamp}{payload}{_secret}";
        using var sha256 = SHA256.Create();
        var bytes = Encoding.UTF8.GetBytes(message);
        var hash = sha256.ComputeHash(bytes);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    /// <summary>
    /// Sets the request headers including the SHA256 signature
    /// </summary>
    /// <param name="payload">Request payload</param>
    /// <param name="timestamp">Timestamp in milliseconds</param>
    /// <returns>Configured headers</returns>
    private HttpRequestMessage SetShopeeHeaders(string payload, long timestamp)
    {
        var signature = GenerateSignature(payload, timestamp);
        var request = new HttpRequestMessage
        {
            Method = HttpMethod.Post,
            RequestUri = new Uri("https://shopee.vn/api/v2"),
            Headers =
            {
                // Standard headers
                {"X-Shopee-Api-Id", _appId},
                {"X-Shopee-Api-Signature", signature},
                {"X-Shopee-Api-Timestamp", timestamp.ToString()},
                {"Content-Type", "application/json"},
                {"Accept", "application/json"}
            }
        };
        return request;
    }

    /// <summary>
    /// Lists offers/products from Shopee with GraphQL pagination
    /// </summary>
    /// <param name="page">Page number</param>
    /// <param name="limit">Number of items per page</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>List of Shopee products</returns>
    public async Task<List<ShopeeProduct>> ListOffersAsync(int page = 1, int limit = 50, CancellationToken cancellationToken = default)
    {
        var timestamp = ((DateTimeOffset)DateTime.UtcNow).ToUnixTimeMilliseconds();
        var payload = $"{{\"page\":{page},\"limit\":{limit}}}";

        var request = SetShopeeHeaders(payload, timestamp);

        var body = new StringContent(payload, Encoding.UTF8, "application/json");
        request.Content = body;

        var response = await _httpClient.SendAsync(request, cancellationToken);
        response.EnsureSuccessStatusCode();

        var responseBody = await response.Content.ReadAsStringAsync(cancellationToken);
        var doc = JsonDocument.Parse(responseBody);

        var products = new List<ShopeeProduct>();

        // Navigate through GraphQL response structure
        if (doc.RootElement.TryGetProperty("data", out var data) &&
            data.TryGetProperty("categoryProducts", out var categoryProducts))
        {
            foreach (var item in categoryProducts.EnumerateArray())
            {
                var product = new ShopeeProduct
                {
                    ExternalId = item.TryGetProperty("item_id", out var id) ? id.GetInt64().ToString() : "0",
                    Title = item.TryGetProperty("name", out var name) ? name.GetString() ?? "" : "",
                    Price = item.TryGetProperty("price", out var price) ? price.GetDecimal() : 0,
                    DiscountPct = item.TryGetProperty("discount", out var discount) ? discount.GetInt32() : 0,
                    Rating = item.TryGetProperty("rating_star", out var rating) ? rating.GetDecimal() : 0,
                    SalesCount = item.TryGetProperty("sales_count", out var sales) ? sales.GetInt32() : 0,
                    ImageUrl = item.TryGetProperty("image", out var img) && img.TryGetProperty("url", out var url) ? url.GetString() : null,
                    ProductUrl = item.TryGetProperty("navigate_url", out var nav) ? nav.GetString() : null,
                    // ShopId will be populated by the system later
                };
                products.Add(product);
            }
        }

        return products;
    }

    /// <summary>
    /// Search for a specific product by item ID
    /// </summary>
    /// <param name="itemId">Shopee item ID</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Shopee product or null</returns>
    public async Task<ShopeeProduct?> GetOfferByItemAsync(long itemId, CancellationToken cancellationToken = default)
    {
        var timestamp = ((DateTimeOffset)DateTime.UtcNow).ToUnixTimeMilliseconds();
        var payload = $"{{\"item_id\":{itemId}}}";

        var request = SetShopeeHeaders(payload, timestamp);

        var body = new StringContent(payload, Encoding.UTF8, "application/json");
        request.Content = body;

        var response = await _httpClient.SendAsync(request, cancellationToken);
        response.EnsureSuccessStatusCode();

        var responseBody = await response.Content.ReadAsStringAsync(cancellationToken);
        var doc = JsonDocument.Parse(responseBody);

        if (doc.RootElement.TryGetProperty("data", out var data))
        {
            var product = new ShopeeProduct();
            if (data.TryGetProperty("item", out var item))
            {
                product.ExternalId = item.TryGetProperty("item_id", out var id) ? id.GetInt64().ToString() : "0";
                product.Title = item.TryGetProperty("name", out var name) ? name.GetString() ?? "" : "";
                product.Price = item.TryGetProperty("price", out var price) ? price.GetDecimal() : 0;
                product.DiscountPct = item.TryGetProperty("discount", out var discount) ? discount.GetInt32() : 0;
                product.Rating = item.TryGetProperty("rating_star", out var rating) ? rating.GetDecimal() : 0;
                product.SalesCount = item.TryGetProperty("sales_count", out var sales) ? sales.GetInt32() : 0;
                if (item.TryGetProperty("image", out var img) && img.TryGetProperty("url", out var url))
                    product.ImageUrl = url.GetString();
                if (item.TryGetProperty("navigate_url", out var nav))
                    product.ProductUrl = nav.GetString();
            }
            return product;
        }

        return null;
    }

    /// <summary>
    /// Generates a short link for the product
    /// </summary>
    /// <param name="originUrl">Original product URL</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Shortened URL</returns>
    public async Task<string> GenerateShortLinkAsync(string originUrl, CancellationToken cancellationToken = default)
    {
        var timestamp = ((DateTimeOffset)DateTime.UtcNow).ToUnixTimeMilliseconds();
        var payload = $"{{\"origin_url\": \"{Uri.EscapeDataString(originUrl)}\"}}";

        var request = SetShopeeHeaders(payload, timestamp);

        var body = new StringContent(payload, Encoding.UTF8, "application/json");
        request.Content = body;

        var response = await _httpClient.SendAsync(request, cancellationToken);
        response.EnsureSuccessStatusCode();

        var responseBody = await response.Content.ReadAsStringAsync(cancellationToken);
        var doc = JsonDocument.Parse(responseBody);

        // Try to extract short_link from response
        if (doc.RootElement.TryGetProperty("data", out var data) &&
            data.TryGetProperty("short_link", out var shortLink))
        {
            return shortLink.GetString() ?? originUrl;
        }

        return originUrl;
    }

    /// <summary>
    /// Converts external Shopee URL or ID to IDs (shop_id, item_id)
    /// </summary>
    /// <param name="urlOrId">Shopee URL or ID in format "shopId_itemId"</param>
    /// <returns>Tuple with (shopId, itemId)</returns>
    public static (long shopId, long itemId) ParseExternalId(string urlOrId)
    {
        // Expected format: "12345678_987654321"
        var parts = urlOrId.Split('_');
        if (parts.Length == 2 &&
            long.TryParse(parts[0], out var shopId) &&
            long.TryParse(parts[1], out var itemId))
        {
            return (shopId, itemId);
        }

        // If already numbers separated
        if (long.TryParse(urlOrId, out var singleId))
        {
            return (singleId, 0); // Single ID, shopId will be inferred later
        }

        return (0, 0);
    }
}

/// <summary>
/// Shopee product model
/// </summary>
public class ShopeeProduct
{
    public string ExternalId { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public decimal Price { get; set; }
    public int DiscountPct { get; set; }
    public decimal Rating { get; set; }
    public int SalesCount { get; set; }
    public string? ImageUrl { get; set; }
    public string? ProductUrl { get; set; }
    public long ShopId { get; set; }
}