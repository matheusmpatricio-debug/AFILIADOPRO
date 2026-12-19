// App/AfiliadoProEngine.cs - Motor principal da automação

using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Net.Http;
using Microsoft.Extensions.DependencyInjection;
using AfiliadoPro.Data;
using AfiliadoPro.Core;
using AfiliadoPro.Integrations;
using static AfiliadoPro.Core.EnumExtensions;

namespace AfiliadoPro.App;

/// <summary>
/// Motor principal da automação de afiliados
/// Ciclo: pesquisar → pontuar → link afiliado → arte → copy → agendar → publicar
/// </summary>
public class AfiliadoProEngine
{
    private readonly DatabaseManager _dbManager;
    private readonly ProductScorer _scorer;
    private readonly Copywriter _copywriter;
    private readonly DeduplicationService _deduplication;
    private readonly ShopeeApiClient? _shopeeClient;
    private readonly HttpClient _httpClient;
    private readonly ArtCreator _artCreator;
    private readonly TelegramPublisher? _telegramPublisher;
    private readonly InstagramPublisher? _instagramPublisher;
    private readonly BackgroundService _backgroundService;

    private readonly LoadedSettings _loadedSettings;
    private readonly Settings _settings; // Não sensíveis, para scoring
    private readonly IHttpClientFactory? _httpClientFactory;

    public AfiliadoProEngine(
        DatabaseManager dbManager,
        LoadedSettings loadedSettings,
        Settings settings,
        string dataPath,
        IHttpClientFactory? httpClientFactory = null)
    {
        _dbManager = dbManager;
        _scorer = new ProductScorer();
        _copywriter = new Copywriter();
        _deduplication = new DeduplicationService(dbManager);
        _httpClient = new HttpClient();
        _loadedSettings = loadedSettings;
        _settings = settings;

        if (!string.IsNullOrEmpty(loadedSettings.ShopeeAppId) && loadedSettings.ShopeeShopId.HasValue && loadedSettings.ShopeeShopId.Value > 0)
        {
            _shopeeClient = new ShopeeApiClient(loadedSettings.ShopeeAppId, loadedSettings.ShopeeSecret ?? string.Empty, loadedSettings.ShopeeShopId.Value);
        }

        _artCreator = new ArtCreator(Path.Combine(dataPath, "templates"));
        _backgroundService = new BackgroundService();

        // Telegram Publisher (opcional, requer token)
        if (!string.IsNullOrEmpty(loadedSettings.TelegramBotToken))
        {
            _telegramPublisher = new TelegramPublisher(_httpClient, loadedSettings.TelegramBotToken, loadedSettings.TelegramChannelId ?? string.Empty);
        }

        // Instagram Publisher (opcional, requer token)
        if (!string.IsNullOrEmpty(loadedSettings.InstagramAccessToken))
        {
            _instagramPublisher = new InstagramPublisher(
                _httpClient,
                loadedSettings.InstagramAccessToken,
                loadedSettings.InstagramAccountId ?? string.Empty);
        }

        _httpClientFactory = httpClientFactory;
    }

    /// <summary>
    /// Executa um ciclo completo de processamento
    /// </summary>
    public async Task<EngineResult> RunCycleAsync(CancellationToken ct = default)
    {
        var result = new EngineResult();

        try
        {
            // 1. Pesquisar produtos (com fetch real ou do cache)
            var products = await FetchProductsAsync(ct);
            result.ProductsFetched = products.Count;

            if (!products.Any())
            {
                result.Success = true;
                return result;
            }

            // 2. Calcular score
            foreach (var product in products)
            {
                product.ScoreCalculated = (decimal)_scorer.ScoreProduct(product, _settings);
            }

            // 3. Filtrar por critérios básicos e ranquear
            var filterConfig = _settings.FilterConfig ?? new FilterConfig();
            products = _scorer.Approved(products, _settings, filterConfig).ToList();
            result.ProductsFiltered = products.Count;

            // 4. Ordenar por score (melhores primeiro)
            var rankedProducts = _scorer.RankForCycle(products, _settings, filterConfig);

            // 5. Filtrar produtos já publicados
            var uniqueProducts = _deduplication.FilterAlreadyPublished(rankedProducts);
            result.ProductsUnique = uniqueProducts.Count;

            // 6. Processar cada produto (até limite diário)
            var maxPosts = _settings.MaxPostsPerDay;
            var processed = 0;

            foreach (var product in uniqueProducts.Take(maxPosts))
            {
                if (processed >= maxPosts || ct.IsCancellationRequested)
                    break;

                var postResult = await ProcessProductAsync(product, ct);
                if (postResult.Success)
                {
                    processed++;
                    result.SuccessfulPosts++;
                }
                else
                {
                    result.FailedPosts++;
                }
            }

            result.Success = true;
            return result;
        }
        catch (Exception ex)
        {
            result.ErrorMessage = ex.Message;
            result.Success = false;
            return result;
        }
    }

    /// <summary>
    /// Busca produtos da Shopee
    /// </summary>
    private async Task<List<Product>> FetchProductsAsync(CancellationToken ct)
    {
        var products = new List<Product>();

        try
        {
            if (_shopeeClient != null)
            {
                // Buscar produtos da Shopee
                var shopeeProducts = await _shopeeClient.ListOffersAsync(
                    page: 0,
                    limit: _settings.FilterConfig?.MaxProductsPerCycle ?? 20);

                // Salvar produtos no banco
                foreach (var sp in shopeeProducts.Take(_settings.FilterConfig?.MaxProductsPerCycle ?? 20))
                {
                    try
                    {
                        var product = ConvertShopeeProduct(sp);
                        _dbManager.UpsertProduct(product);
                        products.Add(product);
                    }
                    catch
                    {
                        // Ignorar erros de inserção individual
                    }
                }
            }
            else
            {
                // Fallback: buscar produtos candidatos do banco
                using var reader = _dbManager.ExecuteReader(
                    "SELECT * FROM products WHERE status = @status ORDER BY score DESC LIMIT @limit;",
                    new Microsoft.Data.Sqlite.SqliteParameter("@status", ProductStatus.Candidato.ToDatabaseString()),
                    new Microsoft.Data.Sqlite.SqliteParameter("@limit", _settings.FilterConfig?.MaxProductsPerCycle ?? 20));

                while (reader.Read())
                {
                    var product = ReadProductFromReader(reader);
                    if (product != null) products.Add(product);
                }
            }
        }
        catch (Exception ex)
        {
            _dbManager.Log("Error", "AfiliadoProEngine", $"Erro ao buscar produtos: {ex.Message}");
        }

        return products;
    }

    /// <summary>
    /// Processa um produto individual: gera arte, copy, salva post
    /// </summary>
    private async Task<CycleResult> ProcessProductAsync(Product product, CancellationToken ct)
    {
        try
        {
            // 1. Gerar arte (imagens)
            var artPath = await GenerateArtAsync(product);

            // 2. Gerar legenda/copy
            var captionResult = _copywriter.GenerateCaption(product, _settings);

            // 3. Criar post no banco
            var post = new Post
            {
                ProductId = product.Id,
                Type = PostType.Feed,
                Platform = PlatformType.Instagram,
                Caption = captionResult.Caption ?? string.Empty,
                ScheduledAt = await GetNextAvailableSlotAsync(),
                Status = PostStatus.Agendado,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow,
                ImagePath = artPath,
                AffiliateLink = product.AffiliateUrl
            };

            // 4. Salvar post
            var postId = _dbManager.SavePost(post);
            post.Id = postId;

            // 5. Publicar (se auto-publish habilitado)
            if (_settings.AutoPublish)
            {
                var publishResult = await PublishPostAsync(post, product);
                if (publishResult.Success)
                {
                    return new CycleResult { Success = true, PostId = postId };
                }
                else
                {
                    return new CycleResult { Success = false, Error = publishResult.Error };
                }
            }

            return new CycleResult { Success = true, PostId = postId };
        }
        catch (Exception ex)
        {
            return new CycleResult { Success = false, Error = ex.Message };
        }
    }

    /// <summary>
    /// Gera arte para o produto
    /// </summary>
    private async Task<string?> GenerateArtAsync(Product product)
    {
        try
        {
            var mediaPath = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "AfiliadoPro", "media", $"{product.Id}_{DateTime.UtcNow:yyyyMMddHHmmss}.png");

            Directory.CreateDirectory(Path.GetDirectoryName(mediaPath)!);

            if (_artCreator != null)
            {
                return await _artCreator.CreateFeedArtAsync(product, mediaPath);
            }

            return mediaPath;
        }
        catch
        {
            return null;
        }
    }

    /// <summary>
    /// Obtém o próximo slot disponível para publicação
    /// </summary>
    private async Task<DateTime?> GetNextAvailableSlotAsync()
    {
        await Task.CompletedTask; // Simulação assíncrona

        // Publicar no horário definido no settings
        var now = DateTime.UtcNow;
        var startTime = ParseTime(_settings.CycleStartTime ?? "09:00");
        var endTime = ParseTime(_settings.CycleEndTime ?? "21:00");

        // Ajustar para o dia atual ou seguinte
        var todayStart = now.Date + startTime;
        if (now > todayStart) todayStart = now.Date.AddDays(1) + startTime;

        // Adicionar 30 minutos entre posts
        return todayStart.AddMinutes(30);
    }

    private TimeSpan ParseTime(string timeStr)
    {
        if (TimeSpan.TryParse(timeStr, out var ts))
            return ts;
        return new TimeSpan(9, 0, 0); // Default 09:00
    }

    /// <summary>
    /// Publica o post nas plataformas configuradas
    /// </summary>
    private async Task<CycleResult> PublishPostAsync(Post post, Product product)
    {
        try
        {
            var publishedCount = 0;
            var externalIds = new List<string>();

            // Publicar no Instagram (se habilitado)
            if (!string.IsNullOrEmpty(_loadedSettings.InstagramAccessToken) &&
                post.Platform == PlatformType.Instagram &&
                post.ImagePath != null && File.Exists(post.ImagePath))
            {
                if (_instagramPublisher != null)
                {
                    var igResult = await _instagramPublisher.PublishFeedAsync(
                        product, post.Caption, post.ImagePath!);
                    if (!string.IsNullOrEmpty(igResult))
                    {
                        publishedCount++;
                        externalIds.Add(igResult);
                    }
                }
            }

            // Publicar no Telegram (se configurado)
            if (!string.IsNullOrEmpty(_loadedSettings.TelegramBotToken) &&
                post.Platform == PlatformType.Telegram)
            {
                if (_telegramPublisher != null && File.Exists(post.ImagePath ?? ""))
                {
                    var tgResult = await _telegramPublisher.PublishAsync(
                        product, post.Caption, post.ImagePath!);
                    if (!string.IsNullOrEmpty(tgResult))
                    {
                        publishedCount++;
                        externalIds.Add(tgResult);
                    }
                }
            }

            // Atualizar status do post
            if (publishedCount > 0)
            {
                post.Status = PostStatus.Publicado;
                post.PublishedAt = DateTime.UtcNow;
                post.ExternalPostId = string.Join(";", externalIds);
                _dbManager.UpdatePost(post);
            }

            return new CycleResult { Success = true, PostId = post.Id };
        }
        catch (Exception ex)
        {
            _dbManager.Log("Error", "AfiliadoProEngine", $"Erro ao publicar: {ex.Message}");
            return new CycleResult { Success = false, Error = ex.Message };
        }
    }

    /// <summary>
    /// Lê produto do DataReader
    /// </summary>
    private Product? ReadProductFromReader(Microsoft.Data.Sqlite.SqliteDataReader reader)
    {
        try
        {
            return new Product
            {
                Id = reader.GetInt32(0),
                Marketplace = reader.GetString(2),
                ExternalId = reader.GetString(3),
                Title = reader.GetString(4),
                Price = reader.IsDBNull(6) ? 0 : reader.GetDecimal(6),
                ImageUrl = reader.IsDBNull(15) ? null : reader.GetString(15),
                ProductUrl = reader.IsDBNull(16) ? null : reader.GetString(16),
                AffiliateUrl = reader.IsDBNull(17) ? null : reader.GetString(17),
                DiscountPct = reader.IsDBNull(8) ? 0 : reader.GetDecimal(8),
                Rating = reader.IsDBNull(9) ? 0 : reader.GetDecimal(9),
                SalesCount = reader.IsDBNull(11) ? 0 : reader.GetInt32(11),
                ScoreCalculated = reader.IsDBNull(19) ? 0 : reader.GetDecimal(19),
                CreatedAt = DateTime.Parse(reader.GetString(22)),
                UpdatedAt = DateTime.Parse(reader.GetString(23))
            };
        }
        catch
        {
            return null;
        }
    }

    /// <summary>
    /// Converte ShopeeProduct para Product do banco de dados
    /// </summary>
    private Product ConvertShopeeProduct(ShopeeProduct sp)
    {
        var now = DateTime.Now;
        return new Product
        {
            Marketplace = "SHOPEE",
            ExternalId = $"{sp.ShopId}_{sp.ExternalId}",
            Title = sp.Title,
            Price = sp.Price,
            DiscountPct = sp.DiscountPct,
            Rating = sp.Rating,
            SalesCount = sp.SalesCount,
            ImageUrl = sp.ImageUrl,
            ProductUrl = sp.ProductUrl,
            Status = ProductStatus.Candidato,
            CreatedAt = now,
            UpdatedAt = now
        };
    }

    /// <summary>
    /// Verifica se pode publicar hoje
    /// </summary>
    public bool CanPublishToday()
    {
        var todayPublished = _deduplication.GetTodayPublished();
        var maxPosts = _settings.MaxPostsPerDay;
        return todayPublished.Count < maxPosts;
    }

    /// <summary>
    /// Conta quantos posts foram publicados hoje
    /// </summary>
    public int GetTodayPublishedCount()
    {
        return _deduplication.GetTodayPublished().Count;
    }

    /// <summary>
    /// Processa posts agendados que já estão na hora de serem publicados
    /// </summary>
    public async Task<SchedulingResult> ProcessScheduledPostsAsync(CancellationToken ct = default)
    {
        var result = new SchedulingResult();

        try
        {
            var scheduledPosts = _dbManager.GetPostsReadyToPublish();
            result.TotalScheduled = scheduledPosts.Count;

            // Se auto-publish está desativado, não processa os posts
            if (!_settings.AutoPublish)
            {
                result.Success = true;
                return result;
            }

            foreach (var post in scheduledPosts)
            {
                if (ct.IsCancellationRequested)
                {
                    result.Canceled = true;
                    break;
                }

                try
                {
                    // Obter o produto associado
                    var product = _dbManager.GetProductById(post.ProductId);
                    if (product == null)
                    {
                        result.Skipped++;
                        continue;
                    }

                    // Publicar o post
                    var publishResult = await PublishPostAsync(post, product);

                    if (publishResult.Success)
                    {
                        result.Published++;
                    }
                    else
                    {
                        result.Failed++;
                    }
                }
                catch (Exception ex)
                {
                    _dbManager.Log("Error", "AfiliadoProEngine", $"Erro ao processar post agendado {post.Id}: {ex.Message}");
                    result.Failed++;
                }
            }

            result.Success = true;
        }
        catch (Exception ex)
        {
            result.ErrorMessage = ex.Message;
            result.Success = false;
        }

        return result;
    }

    /// <summary>
    /// Limpa recursos
    /// </summary>
    public void Dispose()
    {
        _httpClient?.Dispose();
    }
}

/// <summary>
/// Resultado do ciclo do motor
/// </summary>
public class EngineResult
{
    public bool Success { get; set; }
    public int ProductsFetched { get; set; }
    public int ProductsFiltered { get; set; }
    public int ProductsUnique { get; set; }
    public int SuccessfulPosts { get; set; }
    public int FailedPosts { get; set; }
    public string? ErrorMessage { get; set; }
}

/// <summary>
/// Resultado do ciclo para um produto
/// </summary>
public class CycleResult
{
    public bool Success { get; set; }
    public int PostId { get; set; }
    public string? Error { get; set; }
}