// Database/CredentialService.cs - Serviço de gerenciamento de credenciais sensíveis

using System;
using System.Text.Json;
using System.IO;
using AfiliadoPro.Core;
using AfiliadoPro.Platform;

namespace AfiliadoPro.Data;

/// <summary>
/// Serviço responsável por armazenar e recuperar credenciais sensíveis
/// Usa o ICredentialStore (Windows Credential Manager) para tokens sensíveis
/// </summary>
public class CredentialService
{
    private readonly ICredentialStore _credentialStore;
    private readonly string _preferencesPath;

    // Chaves para armazenamento no Credential Store
    private const string SHOPEE_SECRET_KEY = "shopee_secret";
    private const string INSTAGRAM_ACCESS_TOKEN_KEY = "instagram_access_token";
    private const string TELEGRAM_BOT_TOKEN_KEY = "telegram_bot_token";

    // Chaves adicionais para credenciais complementares
    private const string INSTAGRAM_ACCOUNT_ID_KEY = "instagram_account_id";
    private const string SHOPEE_SHOP_ID_KEY = "shopee_shop_id";
    private const string TELEGRAM_CHANNEL_ID_KEY = "telegram_channel_id";

    public CredentialService(string appDataPath)
    {
        _credentialStore = Platform.CredentialStoreFactory.GetInstance();
        _preferencesPath = Path.Combine(appDataPath, "config", "preferences.json");
    }

    #region Shopee Credentials

    /// <summary>
    /// Salva o secret da Shopee no Credential Store
    /// </summary>
    public bool SaveShopeeSecret(string secret)
    {
        if (string.IsNullOrEmpty(secret))
            return false;

        return _credentialStore.SaveToken(SHOPEE_SECRET_KEY, secret);
    }

    /// <summary>
    /// Recupera o secret da Shopee do Credential Store
    /// </summary>
    public string? GetShopeeSecret()
    {
        return _credentialStore.GetToken(SHOPEE_SECRET_KEY);
    }

    /// <summary>
    /// Verifica se existe secret da Shopee armazenado
    /// </summary>
    public bool HasShopeeSecret()
    {
        try
        {
            return _credentialStore.HasToken(SHOPEE_SECRET_KEY);
        }
        catch (NotSupportedException)
        {
            return false;
        }
        catch
        {
            return false;
        }
    }

    /// <summary>
    /// Remove o secret da Shopee
    /// </summary>
    public bool DeleteShopeeSecret()
    {
        return _credentialStore.DeleteToken(SHOPEE_SECRET_KEY);
    }

    #endregion

    #region Instagram Credentials

    /// <summary>
    /// Salva o access token do Instagram no Credential Store
    /// </summary>
    public bool SaveInstagramAccessToken(string accessToken)
    {
        if (string.IsNullOrEmpty(accessToken))
            return false;

        return _credentialStore.SaveToken(INSTAGRAM_ACCESS_TOKEN_KEY, accessToken);
    }

    /// <summary>
    /// Recupera o access token do Instagram do Credential Store
    /// </summary>
    public string? GetInstagramAccessToken()
    {
        return _credentialStore.GetToken(INSTAGRAM_ACCESS_TOKEN_KEY);
    }

    /// <summary>
    /// Verifica se existe access token do Instagram armazenado
    /// </summary>
    public bool HasInstagramAccessToken()
    {
        try
        {
            return _credentialStore.HasToken(INSTAGRAM_ACCESS_TOKEN_KEY);
        }
        catch (NotSupportedException)
        {
            return false;
        }
        catch
        {
            return false;
        }
    }

    /// <summary>
    /// Remove o access token do Instagram
    /// </summary>
    public bool DeleteInstagramAccessToken()
    {
        return _credentialStore.DeleteToken(INSTAGRAM_ACCESS_TOKEN_KEY);
    }

    #endregion

    #region Telegram Credentials

    /// <summary>
    /// Salva o token do bot do Telegram no Credential Store
    /// </summary>
    public bool SaveTelegramBotToken(string botToken)
    {
        if (string.IsNullOrEmpty(botToken))
            return false;

        return _credentialStore.SaveToken(TELEGRAM_BOT_TOKEN_KEY, botToken);
    }

    /// <summary>
    /// Recupera o token do bot do Telegram do Credential Store
    /// </summary>
    public string? GetTelegramBotToken()
    {
        return _credentialStore.GetToken(TELEGRAM_BOT_TOKEN_KEY);
    }

    /// <summary>
    /// Verifica se existe token do bot do Telegram armazenado
    /// </summary>
    public bool HasTelegramBotToken()
    {
        try
        {
            return _credentialStore.HasToken(TELEGRAM_BOT_TOKEN_KEY);
        }
        catch (NotSupportedException)
        {
            return false;
        }
        catch
        {
            return false;
        }
    }

    /// <summary>
    /// Remove o token do bot do Telegram
    /// </summary>
    public bool DeleteTelegramBotToken()
    {
        return _credentialStore.DeleteToken(TELEGRAM_BOT_TOKEN_KEY);
    }

    #endregion

    #region Preferences (Non-Sensitive Settings)

    /// <summary>
    /// Salva preferências não sensíveis em arquivo local
    /// </summary>
    public void SavePreferences(Preferences preferences)
    {
        var directory = Path.GetDirectoryName(_preferencesPath);
        if (!string.IsNullOrEmpty(directory) && !Directory.Exists(directory))
        {
            Directory.CreateDirectory(directory);
        }

        var json = JsonSerializer.Serialize(preferences, new JsonSerializerOptions { WriteIndented = true });
        File.WriteAllText(_preferencesPath, json);
    }

    /// <summary>
    /// Carrega preferências não sensíveis de arquivo local
    /// </summary>
    public Preferences? LoadPreferences()
    {
        if (!File.Exists(_preferencesPath))
            return null;

        try
        {
            var json = File.ReadAllText(_preferencesPath);
            return JsonSerializer.Deserialize<Preferences>(json);
        }
        catch
        {
            return null;
        }
    }

    /// <summary>
    /// Verifica se existem preferências salvas
    /// </summary>
    public bool HasPreferences()
    {
        return File.Exists(_preferencesPath);
    }

    #endregion

    #region Settings Repository

    /// <summary>
    /// Carrega settings da database e complementa com credenciais do Credential Store
    /// </summary>
    public LoadedSettings LoadSettingsWithCredentials(Settings settings)
    {
        return new LoadedSettings(settings)
        {
            ShopeeSecret = TryGetToken(SHOPEE_SECRET_KEY, out var shopeeSecret) ? shopeeSecret : null,
            InstagramAccessToken = TryGetToken(INSTAGRAM_ACCESS_TOKEN_KEY, out var instagramToken) ? instagramToken : null,
            TelegramBotToken = TryGetToken(TELEGRAM_BOT_TOKEN_KEY, out var telegramToken) ? telegramToken : null
        };
    }

    /// <summary>
    /// Tenta obter um token do Credential Store, retornando false se não for suportado ou não encontrado
    /// </summary>
    private bool TryGetToken(string key, out string? token)
    {
        token = null;
        try
        {
            token = _credentialStore.GetToken(key);
            return !string.IsNullOrEmpty(token);
        }
        catch (NotSupportedException)
        {
            // Plataforma não suportada (ex: Linux/macOS ainda não implementado)
            return false;
        }
        catch
        {
            return false;
        }
    }

    /// <summary>
    /// Verifica se credenciais sensíveis estão disponíveis
    /// </summary>
    public bool HasAllCredentials()
    {
        return HasShopeeSecret() && HasInstagramAccessToken() && HasTelegramBotToken();
    }

    #endregion
}

/// <summary>
/// Preferências do usuário (dados não sensíveis)
/// </summary>
public class Preferences
{
    public int CycleIntervalMinutes { get; set; } = 60;
    public int MaxPostsPerDay { get; set; } = 5;
    public bool AutoPublish { get; set; } = true;
    public bool ShowDiscounts { get; set; } = true;
    public int ScheduledPostsIntervalSeconds { get; set; } = 60;
    public string? CycleStartTime { get; set; } = "09:00";
    public string? CycleEndTime { get; set; } = "21:00";
}

/// <summary>
/// Settings carregados com credenciais separados
/// Esta classe contém todos os campos de Settings mais os campos sensíveis
/// que são carregados do Credential Store, não do banco de dados
/// </summary>
public class LoadedSettings
{
    // Campos de Settings (não sensíveis)
    public int Id { get; set; } = 1;
    public int UserId { get; set; } = 1;

    // Shopee
    public string? ShopeeAppId { get; set; }
    public long? ShopeeShopId { get; set; }
    public List<string>? TargetCategories { get; set; }

    // Instagram
    public string? InstagramUserId { get; set; }
    public string? InstagramAccountId { get; set; }
    public int InstagramApiVersion { get; set; } = 2024;

    // Telegram
    public string? TelegramChannelId { get; set; }
    public string? TelegramChatId => TelegramChannelId;

    // Ciclo de Publicação
    public int CycleIntervalMinutes { get; set; } = 60;
    public string? CycleStartTime { get; set; } = "09:00";
    public string? CycleEndTime { get; set; } = "21:00";
    public int MaxPostsPerDay { get; set; } = 5;
    public int MaxFeedPostsPerDay { get; set; } = 6;
    public int MaxStoryPostsPerDay { get; set; } = 10;

    // Scoring
    public ScoringConfig? ScoringConfig { get; set; }
    public FilterConfig? FilterConfig { get; set; }

    // Background Service
    public int ScheduledPostsIntervalSeconds { get; set; } = 60;

    // Interface Features
    public bool AutoPublish { get; set; } = true;
    public bool ShowDiscounts { get; set; } = true;
    public bool UseCustomMessages { get; set; } = false;
    public bool UseTelegramDescriptions { get; set; } = false;

    // Backup
    public int AutoBackupMinutes { get; set; } = 15;
    public int MaxBackups { get; set; } = 20;

    // Directories
    public string? ImagesDownloadDir { get; set; }
    public string? LogsDir { get; set; }

    // Timestamps
    public DateTime CreatedAt { get; set; } = DateTime.Now;
    public DateTime UpdatedAt { get; set; } = DateTime.Now;

    // ==================== CAMPOS SENSÍVEIS ====================
    // Estes campos são carregados do Credential Store, NÃO do banco de dados
    // NUNCA devem ser salvos no SQLite

    /// <summary>
    /// Secret da Shopee - armazenado no Credential Store
    /// </summary>
    public string? ShopeeSecret { get; set; }

    /// <summary>
    /// Access Token do Instagram - armazenado no Credential Store
    /// </summary>
    public string? InstagramAccessToken { get; set; }

    /// <summary>
    /// Bot Token do Telegram - armazenado no Credential Store
    /// </summary>
    public string? TelegramBotToken { get; set; }

    /// <summary>
    /// Flag indicando se o Shopee Secret está disponível
    /// </summary>
    public bool HasShopeeSecret { get; set; }

    /// <summary>
    /// Flag indicando se o Instagram Access Token está disponível
    /// </summary>
    public bool HasInstagramAccessToken { get; set; }

    /// <summary>
    /// Flag indicando se o Telegram Bot Token está disponível
    /// </summary>
    public bool HasTelegramBotToken { get; set; }

    /// <summary>
    /// Construtor padrão
    /// </summary>
    public LoadedSettings() { }

    /// <summary>
    /// Cria LoadedSettings a partir de um Settings não sensível
    /// </summary>
    public LoadedSettings(Settings original)
    {
        UserId = original.UserId;
        ShopeeAppId = original.ShopeeAppId;
        ShopeeShopId = original.ShopeeShopId;
        InstagramUserId = original.InstagramUserId;
        InstagramAccountId = original.InstagramAccountId;
        InstagramApiVersion = original.InstagramApiVersion;
        TelegramChannelId = original.TelegramChannelId;
        CycleIntervalMinutes = original.CycleIntervalMinutes;
        MaxPostsPerDay = original.MaxPostsPerDay;
        AutoPublish = original.AutoPublish;
        ShowDiscounts = original.ShowDiscounts;
        UseCustomMessages = original.UseCustomMessages;
        UseTelegramDescriptions = original.UseTelegramDescriptions;
        ScheduledPostsIntervalSeconds = original.ScheduledPostsIntervalSeconds;
        AutoBackupMinutes = original.AutoBackupMinutes;
        MaxBackups = original.MaxBackups;
        ScoringConfig = original.ScoringConfig;
        FilterConfig = original.FilterConfig;
        CreatedAt = original.CreatedAt;
        UpdatedAt = original.UpdatedAt;

        // Valores por padrão - credenciais devem ser carregadas separadamente
        HasShopeeSecret = false;
        HasInstagramAccessToken = false;
        HasTelegramBotToken = false;
    }
}