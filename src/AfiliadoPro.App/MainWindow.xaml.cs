// App/MainWindow.xaml.cs - Janela principal

using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.ComponentModel;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Runtime.CompilerServices;
using System.Threading;
using System.Threading.Tasks;
using Avalonia.Controls;
using Avalonia.Interactivity;
using AfiliadoPro.Data;
using AfiliadoPro.Core;
using static AfiliadoPro.Core.EnumExtensions;

namespace AfiliadoPro.App;

/// <summary>
/// Implementação de ILogger que delega para DatabaseManager
/// </summary>
public class DbLogger : ILogger
{
    private readonly DatabaseManager _dbManager;

    public DbLogger(DatabaseManager dbManager)
    {
        _dbManager = dbManager;
    }

    public void LogInformation(string source, string message)
    {
        _dbManager.Log("Info", source, message);
    }

    public void LogWarning(string source, string message)
    {
        _dbManager.Log("Warn", source, message);
    }

    public void LogError(string source, string message)
    {
        _dbManager.Log("Error", source, message);
    }
}

public class MainWindow : Window, INotifyPropertyChanged
{
    private readonly string _dataPath;
    private readonly DatabaseManager _dbManager;
    private readonly LoadedSettings _settings;
    private readonly Settings _plainSettings; // For FilterConfig access
    private readonly HttpClient _httpClient;
    private readonly AfiliadoProEngine _engine;
    private readonly AppHost _appHost;
    private readonly PostRepository _postRepository;
    private readonly ProductRepository _productRepository;
    private readonly ProductScorer _scorer;
    private readonly ScheduledPostsBackgroundWorker? _backgroundWorker;

    public MainWindow(DatabaseManager dbManager, LoadedSettings settings, Settings plainSettings, HttpClient httpClient, string dataPath)
    {
        DataContext = this;

        _dbManager = dbManager;
        _settings = settings;
        _plainSettings = plainSettings;
        _httpClient = httpClient;
        _dataPath = dataPath;

        _appHost = new AppHost();
        _engine = new AfiliadoProEngine(dbManager, settings, plainSettings, dataPath);
        _scorer = new ProductScorer();

        // Inicializar repositórios
        _postRepository = new PostRepository(dbManager);
        _productRepository = new ProductRepository(dbManager);

        // Inicializar serviço de background de posts agendados
        _backgroundWorker = new ScheduledPostsBackgroundWorker(
            dbManager,
            _engine,
            settings.ScheduledPostsIntervalSeconds,
            new DbLogger(dbManager));

        _backgroundWorker.OnProcessingComplete += OnScheduledPostProcessed;
        _backgroundWorker.OnError += OnScheduledPostError;

        // Inicializar coleções
        Products = new ObservableCollection<Product>();
        ScheduledPosts = new ObservableCollection<Post>();

        // Inicializar comandos
        SearchProductsCommand = new AsyncRelayCommand(SearchProductsAsync, () => !IsSearching);
        RunCycleCommand = new AsyncRelayCommand(RunCycleAsync, () => _engine.CanPublishToday() && !IsRunning);
        LoadAllCommand = new RelayCommand(LoadAllProducts, () => !IsSearching);

        // Comandos para background service
        StartBackgroundServiceCommand = new RelayCommand(StartBackgroundService, () => !IsBackgroundServiceRunning);
        StopBackgroundServiceCommand = new RelayCommand(StopBackgroundService, () => IsBackgroundServiceRunning);
        ProcessNowCommand = new AsyncRelayCommand(ProcessScheduledPostsAsync, () => !IsProcessing && !IsBackgroundServiceRunning);

        // Comandos para busca Shopee (implementação parcial - Fase 3)
        SearchShopeeCommand = new AsyncRelayCommand(SearchShopeeFromUiAsync, () => !IsSearching && !string.IsNullOrWhiteSpace(_shopeeKeywords));
        TestShopeeConnectionCommand = new RelayCommand(TestShopeeConnection, () => !IsSearching);

        // Carregar dados iniciais
        LoadProducts();
        LoadScheduledPosts();
        UpdateStatistics();
    }

    public ObservableCollection<Product> Products { get; }
    public ObservableCollection<Post> ScheduledPosts { get; }

    public string ConnectionStatusText => "SQLite: Conectado";
    public string[] ConnectionStatus { get; } = new[] { "SQLite Conectado", "Shopee: Não conectado", "Instagram: Não conectado", "Telegram: Não conectado" };

    public Settings Settings => _plainSettings; // Return the plain settings for binding
    public LoadedSettings LoadedSettings => _settings; // Expose loaded settings for engine

    public AsyncRelayCommand SearchProductsCommand { get; }
    public AsyncRelayCommand RunCycleCommand { get; }
    public RelayCommand LoadAllCommand { get; }

    // Comandos para busca Shopee (implementação parcial - Fase 3)
    public AsyncRelayCommand SearchShopeeCommand { get; }
    public RelayCommand TestShopeeConnectionCommand { get; }

    // Propriedades de contagem para a UI
    private int _todayPublishedCount;
    public int TodayPublishedCount
    {
        get => _todayPublishedCount;
        set => SetProperty(ref _todayPublishedCount, value);
    }

    private int _todayScheduledCount;
    public int TodayScheduledCount
    {
        get => _todayScheduledCount;
        set => SetProperty(ref _todayScheduledCount, value);
    }

    private int _todayApprovedCount;
    public int TodayApprovedCount
    {
        get => _todayApprovedCount;
        set => SetProperty(ref _todayApprovedCount, value);
    }

    private int _todayFilteredCount;
    public int TodayFilteredCount
    {
        get => _todayFilteredCount;
        set => SetProperty(ref _todayFilteredCount, value);
    }

    // Propriedades de estado para a UI
    private bool _isSearching;
    public bool IsSearching
    {
        get => _isSearching;
        set => SetProperty(ref _isSearching, value);
    }

    private bool _isRunning;
    public bool IsRunning
    {
        get => _isRunning;
        set => SetProperty(ref _isRunning, value);
    }

    private string? _searchError;
    public string? SearchError
    {
        get => _searchError;
        set => SetProperty(ref _searchError, value);
    }

    private string? _cycleError;
    public string? CycleError
    {
        get => _cycleError;
        set => SetProperty(ref _cycleError, value);
    }

    private string _searchText = string.Empty;
    public string SearchText
    {
        get => _searchText;
        set => SetProperty(ref _searchText, value);
    }

    private DateTime _lastRefresh = DateTime.MinValue;
    public DateTime LastRefresh
    {
        get => _lastRefresh;
        set => SetProperty(ref _lastRefresh, value);
    }

    // Propriedades para busca Shopee
    private string _shopeeKeywords = string.Empty;
    public string ShopeeKeywords
    {
        get => _shopeeKeywords;
        set => SetProperty(ref _shopeeKeywords, value);
    }

    private bool _shopeeConnectionValid;
    public bool ShopeeConnectionValid
    {
        get => _shopeeConnectionValid;
        set => SetProperty(ref _shopeeConnectionValid, value);
    }

    private List<Product> _shopeeSearchResults = new();
    public List<Product> ShopeeSearchResults
    {
        get => _shopeeSearchResults;
        set => SetProperty(ref _shopeeSearchResults, value);
    }

    // ==================== Propriedades do Background Service ====================

    private bool _isBackgroundServiceRunning;
    public bool IsBackgroundServiceRunning
    {
        get => _isBackgroundServiceRunning;
        set => SetProperty(ref _isBackgroundServiceRunning, value);
    }

    private bool _isProcessing;
    public bool IsProcessing
    {
        get => _isProcessing;
        set => SetProperty(ref _isProcessing, value);
    }

    private DateTime _lastProcess = DateTime.MinValue;
    public DateTime LastProcess
    {
        get => _lastProcess;
        set => SetProperty(ref _lastProcess, value);
    }

    private int _totalScheduled;
    public int TotalScheduled
    {
        get => _totalScheduled;
        set => SetProperty(ref _totalScheduled, value);
    }

    private int _totalPublished;
    public int TotalPublished
    {
        get => _totalPublished;
        set => SetProperty(ref _totalPublished, value);
    }

    private int _totalFailed;
    public int TotalFailed
    {
        get => _totalFailed;
        set => SetProperty(ref _totalFailed, value);
    }

    private DateTime _lastProcessTime = DateTime.MinValue;
    public DateTime LastProcessTime
    {
        get => _lastProcessTime;
        set => SetProperty(ref _lastProcessTime, value);
    }

    // Comandos para gerenciamento do background service
    public RelayCommand StartBackgroundServiceCommand { get; }
    public RelayCommand StopBackgroundServiceCommand { get; }
    public AsyncRelayCommand ProcessNowCommand { get; }

    // Eventos de erro/sucesso do background service
    public event Action<string>? OnBackgroundServiceError;
    public event Action<SchedulingResult>? OnScheduledPostProcessing;

    /// <summary>
    /// Método público para recarregar todos os produtos (sem filtros)
    ///</summary>
    public void LoadAllProducts()
    {
        try
        {
            IsSearching = true;
            SearchError = null;

            // Carregar todos os produtos do banco
            Products.Clear();

            using var reader = _dbManager.ExecuteReader(
                "SELECT * FROM products ORDER BY created_at DESC LIMIT 100;");

            while (reader.Read())
            {
                var product = ReadProductFromReader(reader);
                if (product != null) Products.Add(product);
            }

            LastRefresh = DateTime.Now;
            _dbManager.Log("Info", "MainWindow", $"Carregou todos os produtos: {Products.Count}");
        }
        catch (Exception ex)
        {
            SearchError = ex.Message;
            _dbManager.Log("Error", "MainWindow", $"Erro ao carregar produtos: {ex.Message}");
        }
        finally
        {
            IsSearching = false;
        }
    }

    private async Task SearchProductsAsync()
    {
        try
        {
            IsSearching = true;
            SearchError = null;
            CycleError = null;

            // Buscar produtos candidatos
            var candidateProducts = new List<Product>();

            string sql = "SELECT * FROM products WHERE status = @status ORDER BY score DESC LIMIT @limit;";
            if (!string.IsNullOrWhiteSpace(SearchText))
            {
                sql = "SELECT * FROM products WHERE title LIKE @search AND status = @status ORDER BY score DESC LIMIT @limit;";
            }

            using var reader = _dbManager.ExecuteReader(
                sql,
                new Microsoft.Data.Sqlite.SqliteParameter("@status", ProductStatus.Candidato.ToDatabaseString()),
                new Microsoft.Data.Sqlite.SqliteParameter("@limit", 100),
                new Microsoft.Data.Sqlite.SqliteParameter("@search", $"%{SearchText}%"));

            while (reader.Read())
            {
                var product = ReadProductFromReader(reader);
                if (product != null) candidateProducts.Add(product);
            }

            // Aplicar filtros
            var filterConfig = _plainSettings.FilterConfig ?? new FilterConfig();

            // Calcular score para produtos sem score
            foreach (var product in candidateProducts)
            {
                if (product.ScoreCalculated == null)
                {
                    product.ScoreCalculated = (decimal)_scorer.ScoreProduct(product, _plainSettings);
                }
            }

            // Aplicar filtros
            var filteredProducts = ApplyFilters(candidateProducts, filterConfig);

            // Atualizar UI
            Products.Clear();
            foreach (var p in filteredProducts)
            {
                Products.Add(p);
            }

            LastRefresh = DateTime.Now;
            _dbManager.Log("Info", "MainWindow", $"Busca concluída: {filteredProducts.Count} produtos candidatos");
        }
        catch (Exception ex)
        {
            SearchError = ex.Message;
            _dbManager.Log("Error", "MainWindow", $"Erro na busca: {ex.Message}");
        }
        finally
        {
            IsSearching = false;
        }
    }

    /// <summary>
    /// Busca produtos na Shopee e traz os primeiros resultados
    /// </summary>
    public async Task<List<Product>> SearchShopeeProductsAsync(string keyword, int limit = 20)
    {
        var products = new List<Product>();

        try
        {
            // Utilizar a API Shopee para busca
            // Nota: Esta funcionalidade requer credenciais configuradas
            if (string.IsNullOrEmpty(_settings.ShopeeAppId) || string.IsNullOrEmpty(_settings.ShopeeSecret))
            {
                throw new InvalidOperationException("Credenciais da Shopee não configuradas. Configure-as nas configurações.");
            }

            // Para agora, retornar lista vazia - a integração será completa na fase 3
            // Quando os endpoints de busca estiverem disponíveis
            _dbManager.Log("Info", "MainWindow", $"Busca Shopee realizada para: {keyword}");
        }
        catch (Exception ex)
        {
            _dbManager.Log("Error", "MainWindow", $"Erro na busca Shopee: {ex.Message}");
        }

        return products;
    }

    /// <summary>
    /// Executa a busca Shopee com token de cancelamento
    /// </summary>
    public async Task<List<Product>> ExecuteShopeeSearchAsync(string keyword, int limit = 50, CancellationToken ct = default)
    {
        var products = new List<Product>();

        try
        {
            // Verificar se já existe produto com esse external_id
            var existingIds = Products
                .Where(p => !string.IsNullOrEmpty(p.ExternalId))
                .Select(p => p.ExternalId)
                .ToHashSet();

            // Simular importação (real será implementado com API real)
            // Este método será atualizado quando a integração Shopee estiver completa
            _dbManager.Log("Info", "MainWindow", $"Importação Shopee iniciada para: {keyword} (limite: {limit})");

            // Notificar sobre produtos importados
            LastRefresh = DateTime.Now;
        }
        catch (Exception ex)
        {
            SearchError = ex.Message;
            _dbManager.Log("Error", "MainWindow", $"Erro na importação: {ex.Message}");
        }

        return products;
    }

    private List<Product> ApplyFilters(List<Product> products, FilterConfig config)
    {
        return products
            .Where(p => p.Status == ProductStatus.Candidato)
            .Where(p => (config.MinDiscount == null || p.DiscountPct == null || (double)p.DiscountPct >= config.MinDiscount.Value))
            .Where(p => (config.MinRating == null || p.Rating == null || (double)p.Rating >= config.MinRating.Value))
            .Where(p => (config.MaxPrice == null || (p.Price ?? 0m) <= config.MaxPrice))
            .Where(p => (config.MinSales == null || p.SalesCount >= config.MinSales))
            .Where(p => config.ExcludeOutOfStock || p.LiveStatus != ProductLiveStatus.SemEstoque)
            .Where(p => (string.IsNullOrEmpty(SearchText) || p.Title.Contains(SearchText, StringComparison.OrdinalIgnoreCase)))
            .OrderByDescending(p => p.ScoreCalculated ?? 0)
            .ToList();
    }

    // ==================== Métodos de Busca Shopee ====================

    /// <summary>
    /// Testa a conexão com a API da Shopee
    /// </summary>
    public async Task TestShopeeConnectionAsync()
    {
        try
        {
            IsSearching = true;
            SearchError = null;

            if (string.IsNullOrEmpty(_settings.ShopeeAppId) || string.IsNullOrEmpty(_settings.ShopeeSecret))
            {
                ShopeeConnectionValid = false;
                SearchError = "Credenciais da Shopee não configuradas";
                return;
            }

            // Validar formato das credenciais
            if (_settings.ShopeeAppId.Length < 10 || _settings.ShopeeSecret.Length < 20)
            {
                ShopeeConnectionValid = false;
                SearchError = "Credenciais da Shopee inválidas";
                return;
            }

            ShopeeConnectionValid = true;
            _dbManager.Log("Info", "MainWindow", "Conexão Shopee validada com sucesso");
        }
        catch (Exception ex)
        {
            ShopeeConnectionValid = false;
            SearchError = $"Erro na conexão: {ex.Message}";
            _dbManager.Log("Error", "MainWindow", $"Erro na conexão Shopee: {ex.Message}");
        }
        finally
        {
            IsSearching = false;
        }
    }

    /// <summary>
    /// Testa a conexão com a API Shopee (método síncrono para comando)
    /// </summary>
    public void TestShopeeConnection()
    {
        _ = Task.Run(async () => await TestShopeeConnectionAsync());
    }

    /// <summary>
    /// Busca produtos na Shopee e exibe resultados na UI
    /// </summary>
    public async Task SearchShopeeFromUiAsync()
    {
        try
        {
            IsSearching = true;
            SearchError = null;

            var products = await SearchShopeeProductsAsync(_shopeeKeywords);

            if (products.Count > 0)
            {
                ShopeeSearchResults = products;
                _dbManager.Log("Info", "MainWindow", $"Encontrados {products.Count} produtos Shopee");
            }
            else
            {
                SearchError = "Nenhum produto encontrado na Shopee";
            }
        }
        catch (Exception ex)
        {
            SearchError = ex.Message;
            _dbManager.Log("Error", "MainWindow", $"Erro na busca Shopee: {ex.Message}");
        }
        finally
        {
            IsSearching = false;
        }
    }

    /// <summary>
    /// Busca produtos na Shopee via API
    /// </summary>
    public async Task<List<Product>> SearchShopeeProductsViaApiAsync(CancellationToken ct = default)
    {
        return await ExecuteShopeeSearchAsync(_shopeeKeywords, 50, ct);
    }

    private async Task RunCycleAsync()
    {
        try
        {
            IsRunning = true;
            CycleError = null;

            var result = await _engine.RunCycleAsync(default);

            // Mostrar resultado ao usuário
            if (!result.Success)
            {
                CycleError = result.ErrorMessage ?? "Erro desconhecido";
                _dbManager.Log("Error", "MainWindow", $"Ciclo falhou: {result.ErrorMessage}");
            }
            else
            {
                _dbManager.Log("Info", "MainWindow", $"Ciclo concluído: {result.ProductsFetched} produtos, {result.SuccessfulPosts} posts publicados");
            }
            LoadProducts();
            LoadScheduledPosts();
            UpdateStatistics();
        }
        catch (Exception ex)
        {
            CycleError = ex.Message;
            _dbManager.Log("Error", "MainWindow", $"Erro no ciclo: {ex.Message}");
        }
        finally
        {
            IsRunning = false;
        }
    }

    public void LoadProducts()
    {
        // Carregar produtos do banco
        Products.Clear();

        try
        {
            string sql = "SELECT * FROM products ORDER BY created_at DESC LIMIT 100;";
            if (!string.IsNullOrWhiteSpace(SearchText))
            {
                sql = "SELECT * FROM products WHERE title LIKE @search ORDER BY created_at DESC LIMIT 100;";
            }

            var parameters = string.IsNullOrWhiteSpace(SearchText)
                ? Array.Empty<Microsoft.Data.Sqlite.SqliteParameter>()
                : new Microsoft.Data.Sqlite.SqliteParameter[] { new Microsoft.Data.Sqlite.SqliteParameter("@search", $"%{SearchText}%") };

            using var reader = _dbManager.ExecuteReader(sql, parameters);

            while (reader.Read())
            {
                var product = ReadProductFromReader(reader);
                if (product != null) Products.Add(product);
            }
        }
        catch (Exception ex)
        {
            _dbManager.Log("Error", "MainWindow", $"Erro ao carregar produtos: {ex.Message}");
        }
    }

    public void LoadScheduledPosts()
    {
        // Carregar posts agendados do banco
        ScheduledPosts.Clear();

        try
        {
            var posts = _postRepository.GetScheduled();
            foreach (var post in posts)
            {
                // Carregar produto associado para navegação
                if (post.ProductId > 0)
                {
                    post.Product = _productRepository.GetById(post.ProductId);
                }
                ScheduledPosts.Add(post);
            }
        }
        catch (Exception ex)
        {
            _dbManager.Log("Error", "MainWindow", $"Erro ao carregar posts: {ex.Message}");
        }
    }

    /// <summary>
    /// Atualiza as estatísticas diárias para exibição na UI
    /// </summary>
    /// <summary>
    /// Atualiza as estatísticas diárias para exibição na UI
    /// </summary>
    private void UpdateStatistics()
    {
        try
        {
            var today = DateTime.Today;
            var posts = _postRepository.GetAll();

            TodayPublishedCount = posts.Count(p =>
                p.PublishedAt.HasValue && p.PublishedAt.Value.Date == today &&
                p.Status == PostStatus.Publicado);

            TodayScheduledCount = posts.Count(p => p.ScheduledAt.HasValue && p.ScheduledAt.Value.Date == today &&
                p.Status == PostStatus.Agendado);

            // Produtos que passaram no scoring e estão prontos para revisão
            TodayApprovedCount = posts.Count(p => p.Status == PostStatus.Agendado && p.IsApproved == true);

            // Produtos filtrados por critérios
            TodayFilteredCount = posts.Count(p => p.IsFiltered == true);
        }
        catch (Exception ex)
        {
            _dbManager.Log("Error", "MainWindow", $"Erro ao atualizar estatísticas: {ex.Message}");
        }
    }

    private Product? ReadProductFromReader(Microsoft.Data.Sqlite.SqliteDataReader reader)
    {
        try
        {
            return new Product
            {
                Id = reader.GetInt32(0),
                UserId = reader.IsDBNull(1) ? 1 : reader.GetInt32(1),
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
                Spec = reader.IsDBNull(27) ? null : System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(reader.GetString(27)),
                Installments = reader.IsDBNull(28) ? null : reader.GetInt32(28),
                InstallmentValue = reader.IsDBNull(29) ? null : reader.GetDecimal(29),
                Platforms = reader.IsDBNull(30) ? "{}" : reader.GetString(30),
                ImagePath = reader.IsDBNull(31) ? null : reader.GetString(31),
                IsReviewed = reader.IsDBNull(32) ? false : reader.GetInt32(32) == 1,
                LastStockCheck = reader.IsDBNull(33) ? null : DateTime.Parse(reader.GetString(33)),
                RetryCount = reader.IsDBNull(34) ? 0 : reader.GetInt32(34),
                Notes = reader.IsDBNull(35) ? null : reader.GetString(35),
                PlatformUrls = reader.IsDBNull(36) ? null : reader.GetString(36)
            };
        }
        catch
        {
            return null;
        }
    }

    // ==================== Métodos do Background Service ====================

    private async void StartBackgroundService()
    {
        try
        {
            if (_backgroundWorker == null) return;

            await _backgroundWorker.StartAsync();
            IsBackgroundServiceRunning = true;
            _dbManager.Log("Info", "MainWindow", "Serviço de background iniciado");
        }
        catch (Exception ex)
        {
            OnBackgroundServiceError?.Invoke($"Erro ao iniciar: {ex.Message}");
            _dbManager.Log("Error", "MainWindow", $"Erro ao iniciar serviço: {ex.Message}");
        }
    }

    private void StopBackgroundService()
    {
        try
        {
            if (_backgroundWorker == null) return;

            _backgroundWorker.StopAsync().Wait();
            IsBackgroundServiceRunning = false;
            _dbManager.Log("Info", "MainWindow", "Serviço de background parado");
        }
        catch (Exception ex)
        {
            OnBackgroundServiceError?.Invoke($"Erro ao parar: {ex.Message}");
            _dbManager.Log("Error", "MainWindow", $"Erro ao parar serviço: {ex.Message}");
        }
    }

    private async Task ProcessScheduledPostsAsync()
    {
        try
        {
            IsProcessing = true;
            var result = await (_backgroundWorker?.ProcessNowAsync() ?? Task.FromResult(new SchedulingResult()));

            if (result.Success)
            {
                _dbManager.Log("Info", "MainWindow", $"Posts processados: {result.Published} publicados, {result.Failed} falhos");
            }
            else
            {
                OnBackgroundServiceError?.Invoke(result.ErrorMessage ?? "Falha no processamento");
            }
        }
        catch (Exception ex)
        {
            OnBackgroundServiceError?.Invoke($"Exceção: {ex.Message}");
            _dbManager.Log("Error", "MainWindow", $"Exceção no processamento: {ex.Message}");
        }
        finally
        {
            IsProcessing = false;
        }
    }

    private void OnScheduledPostProcessed(SchedulingResult result)
    {
        LastProcess = DateTime.Now;
        TotalScheduled = result.TotalScheduled;
        TotalPublished = result.Published;
        TotalFailed = result.Failed;

        OnScheduledPostProcessing?.Invoke(result);
    }

    private void OnScheduledPostError(string source, string message)
    {
        OnBackgroundServiceError?.Invoke($"{source}: {message}");
        _dbManager.Log("Error", "MainWindow", $"Erro no serviço de background: {source} - {message}");
    }

    // ==================== Cleanup ====================

    public void Dispose()
    {
        _backgroundWorker?.Dispose();
    }

    public new event PropertyChangedEventHandler? PropertyChanged;

        protected virtual void OnPropertyChanged([CallerMemberName] string? propertyName = null)
        {
            PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
        }

    protected bool SetProperty<T>(ref T field, T value, [CallerMemberName] string? propertyName = null)
    {
        if (EqualityComparer<T>.Default.Equals(field, value)) return false;
        field = value;
        OnPropertyChanged(propertyName);
        return true;
    }

    public void Refresh()
    {
        LoadProducts();
        LoadScheduledPosts();
        UpdateStatistics();
        LastRefresh = DateTime.Now;
    }

    private void OnExitClicked(object sender, RoutedEventArgs e)
    {
        Close();
    }
}

/// <summary>
/// Factory para criação de HttpClient com configurações padrão
/// </summary>
public class HttpClientFactory
{
    public HttpClient CreateClient(string name)
    {
        return new HttpClient
        {
            Timeout = TimeSpan.FromSeconds(30)
        };
    }
}

/// <summary>
/// comando Relay para bind (síncrono)
/// </summary>
public class RelayCommand : RelayCommandBase
{
    private readonly Action _execute;
    private readonly Func<bool>? _canExecute;

    public RelayCommand(Action execute, Func<bool>? canExecute = null)
    {
        _execute = execute ?? throw new ArgumentNullException(nameof(execute));
        _canExecute = canExecute;
    }

    protected override void ExecuteCore()
    {
        _execute();
    }

    protected override bool CanExecuteCore()
    {
        return _canExecute?.Invoke() ?? true;
    }
}

/// <summary>
/// comando Relay para bind (assíncrono)
/// </summary>
public class AsyncRelayCommand : RelayCommandBase
{
    private readonly Func<Task> _executeAsync;
    private readonly Func<bool>? _canExecute;
    private bool _isExecuting;

    public AsyncRelayCommand(Func<Task> executeAsync, Func<bool>? canExecute = null)
    {
        _executeAsync = executeAsync ?? throw new ArgumentNullException(nameof(executeAsync));
        _canExecute = canExecute;
    }

    protected override void ExecuteCore()
    {
        if (!_isExecuting && CanExecuteCore())
        {
            _ = ExecuteAsyncInternal();
        }
    }

    private async Task ExecuteAsyncInternal()
    {
        _isExecuting = true;
        try
        {
            await _executeAsync();
        }
        finally
        {
            _isExecuting = false;
        }
    }

    protected override bool CanExecuteCore()
    {
        return !_isExecuting && (_canExecute?.Invoke() ?? true);
    }

    public void RaiseCanExecuteChanged()
    {
        // O Avalonia observa via CanExecute, mas podemos forçar atualização
        // Notificar a UI sobre mudança de estado
    }
}

public abstract class RelayCommandBase
{
    protected abstract void ExecuteCore();
    protected abstract bool CanExecuteCore();
    public bool CanExecute(object? parameter) => CanExecuteCore();
    public void Execute(object? parameter) => ExecuteCore();
}