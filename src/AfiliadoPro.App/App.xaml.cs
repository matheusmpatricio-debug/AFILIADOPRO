// App/App.xaml.cs - Inicialização do aplicativo

using System;
using System.IO;
using System.Net.Http;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Avalonia;
using Avalonia.Controls.ApplicationLifetimes;
using Avalonia.Markup.Xaml;
using AfiliadoPro.Core;
using AfiliadoPro.Data;
using AfiliadoPro.Platform;

namespace AfiliadoPro.App;

public class App : Application
{
    private string _dataPath = string.Empty;
    private DatabaseManager? _dbManager;
    private Settings? _settings;
    private LoadedSettings? _loadedSettings;
    private HttpClient? _httpClient;
    private CredentialService? _credentialService;
    private IUpdateService? _updateService;
    private readonly CancellationTokenSource _appCancellationTokenSource = new();

    public override void Initialize()
    {
        // Carregar XAML - usa AvaloniaXamlLoader que lê de recursos incorporados
        AvaloniaXamlLoader.Load(this);
    }

    public override void OnFrameworkInitializationCompleted()
    {
        if (ApplicationLifetime is IClassicDesktopStyleApplicationLifetime desktop)
        {
            // Determinar caminho dos dados
            _dataPath = GetDataPath();

            // Inicializar banco de dados
            InitializeDatabase();

            // Inicializar serviço de credenciais
            _credentialService = new CredentialService(_dataPath);

            // Carregar configurações
            _settings = LoadSettings();

            // Carregar settings com credenciais do Credential Store
            _loadedSettings = _credentialService.LoadSettingsWithCredentials(_settings!);

            // Criar HttpClient reutilizado
            _httpClient = new HttpClient
            {
                Timeout = TimeSpan.FromSeconds(30)
            };
            _httpClient.DefaultRequestHeaders.UserAgent.ParseAdd("AfiliadoPro/1.0");

            // Criar janela principal com referências
            desktop.MainWindow = new MainWindow(_dbManager!, _loadedSettings, _settings, _httpClient, _dataPath);

            // Inicializar serviço de atualizações (em segundo plano)
            InitializeUpdateService();

            // Iniciar verificação de atualização após a janela estar carregada
            _ = RunBackgroundUpdateCheckAsync();
        }

        base.OnFrameworkInitializationCompleted();
    }

    private void InitializeUpdateService()
    {
        // Determinar o canal (stable por padrão, beta se versão Beta)
        var channel = _settings?.UpdateChannel ?? "stable";

        _updateService = new VelopackUpdateService(channel);

        // Subscrier eventos do serviço de atualização
        _updateService.UpdateAvailable += OnUpdateAvailable;
        _updateService.UpdateError += OnUpdateError;
        _updateService.UpdateCheckCompleted += OnUpdateCheckCompleted;
    }

    private async Task RunBackgroundUpdateCheckAsync()
    {
        try
        {
            // Verificar se não está sendo reiniciado após atualização
            if (Environment.GetCommandLineArgs().Contains("--skip-update-check"))
                return;

            if (_updateService != null)
            {
                try
                {
                    await _updateService.CheckForUpdateAsync(_appCancellationTokenSource.Token);
                }
                catch (PlatformNotSupportedException)
                {
                    // Velopack não funciona em ambientes não-Windows - ignorar silenciosamente
                    // O aplicativo continua normalmente
                }
                catch (InvalidOperationException ex) when (ex.Message.Contains("not installed", StringComparison.OrdinalIgnoreCase))
                {
                    // Velopack não funciona quando o app não foi instalado via instalador
                    // Isso é esperado quando rodando de pasta compactada/descompactada
                    // O aplicativo continua normalmente sem atualizações automáticas
                }
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[App] Erro ao verificar atualizações: {ex.Message}");
        }
    }

    private void OnUpdateAvailable(UpdateInfo info)
    {
        // Notificar a UI sobre atualização disponível
        // A janela principal deve observar este evento
        Console.WriteLine($"[App] Atualização disponível: {info.Version}");
    }

    private void OnUpdateError(Exception ex)
    {
        // Log de erro, mas não falhar a inicialização
        Console.WriteLine($"[App] Erro ao verificar atualizações: {ex.Message}");
    }

    private void OnUpdateCheckCompleted()
    {
        // Verificação concluída
    }

    private string GetDataPath()
    {
        // Windows: %LOCALAPPDATA%\AfiliadoPro\
        var localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        var appDataPath = Path.Combine(localAppData, "AfiliadoPro");

        // Subdiretórios
        var subdirs = new[] { "database", "backups", "config", "logs", "media", "automatic", "recovery" };
        foreach (var subdir in subdirs)
        {
            var path = Path.Combine(appDataPath, subdir);
            if (!Directory.Exists(path))
            {
                Directory.CreateDirectory(path);
            }
        }

        return appDataPath;
    }

    private void InitializeDatabase()
    {
        var dbPath = Path.Combine(_dataPath, "database", "afiliadopro.db");

        try
        {
            DbInitializer.Initialize(dbPath);
            _dbManager = new DatabaseManager(dbPath, true);

            // Carregar ou criar configurações default
            var settingsPath = Path.Combine(_dataPath, "config", "settings.json");
            if (File.Exists(settingsPath))
            {
                var json = File.ReadAllText(settingsPath);
                _settings = JsonSerializer.Deserialize<Settings>(json);
            }

            // Se não houver configuração, usar defaults
            if (_settings == null)
            {
                _settings = new Settings
                {
                    UserId = 1,
                    CycleIntervalMinutes = 60,
                    MaxPostsPerDay = 5,
                    AutoPublish = true,
                    CreatedAt = DateTime.UtcNow,
                    UpdatedAt = DateTime.UtcNow
                };
            }
        }
        catch (Exception ex)
        {
            // Log de erro crítico
            Console.Error.WriteLine($"Falha ao inicializar banco: {ex.Message}");
            Environment.Exit(1);
        }
    }

    private Settings LoadSettings()
    {
        if (_settings != null) return _settings;

        var settingsPath = Path.Combine(_dataPath, "config", "settings.json");
        if (File.Exists(settingsPath))
        {
            try
            {
                var json = File.ReadAllText(settingsPath);
                var loadedSettings = JsonSerializer.Deserialize<Settings>(json);
                if (loadedSettings != null) return loadedSettings;
            }
            catch
            {
                // Ignorar erros de carregamento
            }
        }

        // Retornar configurações padrão
        return new Settings
        {
            UserId = 1,
            CycleIntervalMinutes = 60,
            MaxPostsPerDay = 5,
            AutoPublish = true,
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow
        };
    }

    /// <summary>
    /// Salva as configurações
    /// </summary>
    public void SaveSettings(Settings settings)
    {
        var settingsPath = Path.Combine(_dataPath, "config", "settings.json");
        var json = JsonSerializer.Serialize(settings, new JsonSerializerOptions { WriteIndented = true });
        File.WriteAllText(settingsPath, json);
    }
}