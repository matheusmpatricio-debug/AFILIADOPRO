// Integrations/InstagramPublisher.cs - Publisher for Instagram

using System;
using System.IO;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using AfiliadoPro.Core;

// Path is in System, already included in using System above

namespace AfiliadoPro.Integrations;

/// <summary>
/// Publisher for posts to Instagram via Meta Graph API
/// </summary>
public class InstagramPublisher
{
    private readonly HttpClient _httpClient;
    private readonly string _accessToken;
    private readonly string _instagramAccountId;

    public InstagramPublisher(HttpClient httpClient, string accessToken, string instagramAccountId)
    {
        _httpClient = httpClient ?? throw new ArgumentNullException(nameof(httpClient));
        _httpClient.Timeout = TimeSpan.FromSeconds(60);
        _accessToken = accessToken ?? throw new ArgumentNullException(nameof(accessToken));
        _instagramAccountId = instagramAccountId ?? throw new ArgumentNullException(nameof(instagramAccountId));
    }

    /// <summary>
    /// Publishes a post to Instagram (Feed)
    /// </summary>
    public async Task<string?> PublishFeedAsync(Product product, string caption, string imagePath, CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(imagePath) || !File.Exists(imagePath))
        {
            return null;
        }

        try
        {
            // 1. Create media container using upload multipart
            var creationId = await CreateMediaContainerFromLocalAsync(imagePath, caption, ct);
            if (string.IsNullOrEmpty(creationId))
            {
                return null;
            }

            // 2. Publish the container
            var postId = await PublishMediaContainerAsync(creationId, ct);
            return postId;
        }
        catch (Exception ex)
        {
            return null;
        }
    }

    /// <summary>
    /// Publishes a story to Instagram
    /// </summary>
    public async Task<string?> PublishStoryAsync(Product product, string caption, string imagePath, CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(imagePath) || !File.Exists(imagePath))
        {
            return null;
        }

        try
        {
            // Upload the image via multipart
            var creationId = await CreateStoryContainerFromLocalAsync(imagePath, caption, ct);
            if (string.IsNullOrEmpty(creationId))
            {
                return null;
            }

            // Publish
            var storyId = await PublishMediaContainerAsync(creationId, ct);
            return storyId;
        }
        catch (Exception ex)
        {
            return null;
        }
    }

    /// <summary>
    /// Creates a media container using upload multipart of the local file
    /// Uses Data URI (base64) for direct image upload
    /// </summary>
    private async Task<string?> CreateMediaContainerFromLocalAsync(string imagePath, string caption, CancellationToken ct)
    {
        var baseUrl = $"https://graph.facebook.com/v19.0/{_instagramAccountId}/media";

        // Read the file and convert to base64 (Data URI)
        byte[] imageBytes = await File.ReadAllBytesAsync(imagePath, ct);
        string base64Data = Convert.ToBase64String(imageBytes);
        string mimeType = GetMimeType(imagePath);
        string dataUri = $"data:{mimeType};base64,{base64Data}";

        using var content = new MultipartFormDataContent();

        // Add image as Data URI (supported by Meta Graph API)
        content.Add(new StringContent(dataUri), "image_url");

        // Add caption
        content.Add(new StringContent(caption), "caption");

        // Add access token
        content.Add(new StringContent(_accessToken), "access_token");

        var response = await _httpClient.PostAsync(baseUrl, content, ct);

        if (response.IsSuccessStatusCode)
        {
            var responseJson = await response.Content.ReadAsStringAsync(ct);
            var doc = JsonDocument.Parse(responseJson);

            if (doc.RootElement.TryGetProperty("id", out var idElement))
            {
                return idElement.GetString();
            }
        }

        return null;
    }

    /// <summary>
    /// Determines the MIME type of an image file
    /// </summary>
    private static string GetMimeType(string filePath)
    {
        string extension = Path.GetExtension(filePath)?.ToLowerInvariant() ?? "jpeg";
        return extension switch
        {
            ".jpg" or ".jpeg" => "image/jpeg",
            ".png" => "image/png",
            ".gif" => "image/gif",
            ".webp" => "image/webp",
            _ => "image/jpeg"
        };
    }

    /// <summary>
    /// Creates a story container using Data URI
    /// </summary>
    private async Task<string?> CreateStoryContainerFromLocalAsync(string imagePath, string caption, CancellationToken ct)
    {
        var baseUrl = $"https://graph.facebook.com/v19.0/{_instagramAccountId}/media";

        // Read the file and convert to base64 (Data URI)
        byte[] imageBytes = await File.ReadAllBytesAsync(imagePath, ct);
        string base64Data = Convert.ToBase64String(imageBytes);
        string mimeType = GetMimeType(imagePath);
        string dataUri = $"data:{mimeType};base64,{base64Data}";

        using var content = new MultipartFormDataContent();

        // Add image as Data URI
        content.Add(new StringContent(dataUri), "image_url");

        // Add caption
        content.Add(new StringContent(caption), "caption");

        // Indicate it's a story
        content.Add(new StringContent("true"), "is_story");

        // Add access token
        content.Add(new StringContent(_accessToken), "access_token");

        var response = await _httpClient.PostAsync(baseUrl, content, ct);

        if (response.IsSuccessStatusCode)
        {
            var responseJson = await response.Content.ReadAsStringAsync(ct);
            var doc = JsonDocument.Parse(responseJson);

            if (doc.RootElement.TryGetProperty("id", out var idElement))
            {
                return idElement.GetString();
            }
        }

        return null;
    }

    /// <summary>
    /// Publishes the created container
    /// </summary>
    private async Task<string?> PublishMediaContainerAsync(string creationId, CancellationToken ct)
    {
        var request = new
        {
            creation_id = creationId,
            access_token = _accessToken
        };

        var json = JsonSerializer.Serialize(request);
        var content = new StringContent(json, Encoding.UTF8, "application/json");

        var response = await _httpClient.PostAsync(
            $"https://graph.facebook.com/v19.0/{_instagramAccountId}/media_publish",
            content,
            ct);

        if (response.IsSuccessStatusCode)
        {
            var responseJson = await response.Content.ReadAsStringAsync(ct);
            var doc = JsonDocument.Parse(responseJson);

            if (doc.RootElement.TryGetProperty("id", out var idElement))
            {
                return idElement.GetString();
            }
        }

        return null;
    }

    /// <summary>
    /// Checks if the Instagram account is configured correctly
    /// </summary>
    public async Task<bool> ValidateAccountAsync(CancellationToken ct = default)
    {
        try
        {
            var request = new
            {
                fields = "id,username,media_count",
                access_token = _accessToken
            };

            var json = JsonSerializer.Serialize(request);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            var response = await _httpClient.PostAsync(
                $"https://graph.facebook.com/v19.0/{_instagramAccountId}",
                content,
                ct);

            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }

    /// <summary>
    /// Gets account information
    /// </summary>
    public async Task<InstagramAccountInfo?> GetAccountInfoAsync(CancellationToken ct = default)
    {
        try
        {
            var request = new
            {
                fields = "id,username,media_count,media",
                access_token = _accessToken
            };

            var json = JsonSerializer.Serialize(request);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            var response = await _httpClient.PostAsync(
                $"https://graph.facebook.com/v19.0/{_instagramAccountId}",
                content,
                ct);

            if (response.IsSuccessStatusCode)
            {
                var responseJson = await response.Content.ReadAsStringAsync(ct);
                var doc = JsonDocument.Parse(responseJson);

                return new InstagramAccountInfo
                {
                    Id = doc.RootElement.TryGetProperty("id", out var id) ? id.GetString() : null,
                    Username = doc.RootElement.TryGetProperty("username", out var username) ? username.GetString() : null,
                    MediaCount = doc.RootElement.TryGetProperty("media_count", out var mediaCount) ? mediaCount.GetInt32() : 0
                };
            }

            return null;
        }
        catch
        {
            return null;
        }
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
}

/// <summary>
/// Instagram account information
/// </summary>
public class InstagramAccountInfo
{
    public string? Id { get; set; }
    public string? Username { get; set; }
    public int MediaCount { get; set; }
}