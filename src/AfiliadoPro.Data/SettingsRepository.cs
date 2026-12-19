// Database/SettingsRepository.cs - Repositório de Configurações

using System;
using System.Data;
using Microsoft.Data.Sqlite;
using System.Text.Json;
using AfiliadoPro.Core;

namespace AfiliadoPro.Data;

/// <summary>
/// Repositório para gerenciar configurações do usuário
/// Os campos sensíveis (tokens, secrets) são gerenciados pelo CredentialService
/// </summary>
public class SettingsRepository
{
    private readonly string _connectionString;

    public SettingsRepository(string dbPath)
    {
        _connectionString = new SqliteConnectionStringBuilder
        {
            DataSource = dbPath,
            Mode = SqliteOpenMode.ReadWriteCreate,
            Cache = SqliteCacheMode.Default
        }.ConnectionString;
    }

    /// <summary>
    /// Carrega as configurações do usuário (sem credenciais sensíveis)
    /// </summary>
    public Settings LoadSettings()
    {
        using var connection = new SqliteConnection(_connectionString);
        connection.Open();

        var sql = @"
            SELECT
                id, user_id, shopee_app_id, shopee_shop_id, instagram_user_id,
                instagram_account_id, instagram_api_version, telegram_channel_id,
                cycle_interval_minutes, max_posts_per_day, max_feed_posts_per_day,
                max_story_posts_per_day, cycle_start_time, cycle_end_time,
                auto_publish, show_discounts, use_custom_messages, use_telegram_descriptions,
                scheduled_posts_interval_seconds, auto_backup_minutes, max_backups,
                images_download_dir, logs_dir, scoring_config, filter_config,
                created_at, updated_at
            FROM settings WHERE id = 1;";

        using var cmd = connection.CreateCommand();
        cmd.CommandText = sql;

        using var reader = cmd.ExecuteReader();
        if (reader.Read())
        {
            var settings = new Settings
            {
                Id = reader.GetInt32("id"),
                UserId = reader.IsDBNull("user_id") ? 1 : reader.GetInt32("user_id"),
                ShopeeAppId = reader.IsDBNull("shopee_app_id") ? null : reader.GetString("shopee_app_id"),
                ShopeeShopId = reader.IsDBNull("shopee_shop_id") ? null : reader.GetInt64("shopee_shop_id"),
                InstagramUserId = reader.IsDBNull("instagram_user_id") ? null : reader.GetString("instagram_user_id"),
                InstagramAccountId = reader.IsDBNull("instagram_account_id") ? null : reader.GetString("instagram_account_id"),
                InstagramApiVersion = reader.IsDBNull("instagram_api_version") ? 2024 : reader.GetInt32("instagram_api_version"),
                TelegramChannelId = reader.IsDBNull("telegram_channel_id") ? null : reader.GetString("telegram_channel_id"),
                CycleIntervalMinutes = reader.IsDBNull("cycle_interval_minutes") ? 60 : reader.GetInt32("cycle_interval_minutes"),
                MaxPostsPerDay = reader.IsDBNull("max_posts_per_day") ? 5 : reader.GetInt32("max_posts_per_day"),
                MaxFeedPostsPerDay = reader.IsDBNull("max_feed_posts_per_day") ? 6 : reader.GetInt32("max_feed_posts_per_day"),
                MaxStoryPostsPerDay = reader.IsDBNull("max_story_posts_per_day") ? 10 : reader.GetInt32("max_story_posts_per_day"),
                CycleStartTime = reader.IsDBNull("cycle_start_time") ? "09:00" : reader.GetString("cycle_start_time"),
                CycleEndTime = reader.IsDBNull("cycle_end_time") ? "21:00" : reader.GetString("cycle_end_time"),
                AutoPublish = reader.IsDBNull("auto_publish") ? true : reader.GetInt32("auto_publish") == 1,
                ShowDiscounts = reader.IsDBNull("show_discounts") ? true : reader.GetInt32("show_discounts") == 1,
                UseCustomMessages = reader.IsDBNull("use_custom_messages") ? false : reader.GetInt32("use_custom_messages") == 1,
                UseTelegramDescriptions = reader.IsDBNull("use_telegram_descriptions") ? false : reader.GetInt32("use_telegram_descriptions") == 1,
                ScheduledPostsIntervalSeconds = reader.IsDBNull("scheduled_posts_interval_seconds") ? 60 : reader.GetInt32("scheduled_posts_interval_seconds"),
                AutoBackupMinutes = reader.IsDBNull("auto_backup_minutes") ? 15 : reader.GetInt32("auto_backup_minutes"),
                MaxBackups = reader.IsDBNull("max_backups") ? 20 : reader.GetInt32("max_backups"),
                ImagesDownloadDir = reader.IsDBNull("images_download_dir") ? null : reader.GetString("images_download_dir"),
                LogsDir = reader.IsDBNull("logs_dir") ? null : reader.GetString("logs_dir"),
                ScoringConfig = DeserializeScoringConfig(reader.IsDBNull("scoring_config") ? null : reader.GetString("scoring_config")),
                FilterConfig = DeserializeFilterConfig(reader.IsDBNull("filter_config") ? null : reader.GetString("filter_config")),
                CreatedAt = reader.IsDBNull("created_at") ? DateTime.Now : reader.GetDateTime("created_at"),
                UpdatedAt = reader.IsDBNull("updated_at") ? DateTime.Now : reader.GetDateTime("updated_at")
            };

            // Credenciais NÃO são carregadas do banco - vêm do CredentialService
            return settings;
        }

        // Se não existir, criar configuração padrão
        return CreateDefaultSettings();
    }

    /// <summary>
    /// Salva as configurações do usuário (sem credenciais sensíveis)
    /// </summary>
    public void SaveSettings(Settings settings)
    {
        using var connection = new SqliteConnection(_connectionString);
        connection.Open();

        using var transaction = connection.BeginTransaction();

        try
        {
            var sql = @"
                INSERT OR REPLACE INTO settings (
                    id, user_id, shopee_app_id, shopee_shop_id, instagram_user_id,
                    instagram_account_id, instagram_api_version, telegram_channel_id,
                    cycle_interval_minutes, max_posts_per_day, max_feed_posts_per_day,
                    max_story_posts_per_day, cycle_start_time, cycle_end_time,
                    auto_publish, show_discounts, use_custom_messages, use_telegram_descriptions,
                    scheduled_posts_interval_seconds, auto_backup_minutes, max_backups,
                    images_download_dir, logs_dir, scoring_config, filter_config,
                    created_at, updated_at
                ) VALUES (
                    1, @user_id, @shopee_app_id, @shopee_shop_id, @instagram_user_id,
                    @instagram_account_id, @instagram_api_version, @telegram_channel_id,
                    @cycle_interval_minutes, @max_posts_per_day, @max_feed_posts_per_day,
                    @max_story_posts_per_day, @cycle_start_time, @cycle_end_time,
                    @auto_publish, @show_discounts, @use_custom_messages, @use_telegram_descriptions,
                    @scheduled_posts_interval_seconds, @auto_backup_minutes, @max_backups,
                    @images_download_dir, @logs_dir, @scoring_config, @filter_config,
                    @created_at, @updated_at
                );";

            using var cmd = connection.CreateCommand();
            cmd.CommandText = sql;
            cmd.Transaction = transaction;

            cmd.Parameters.AddWithValue("@user_id", settings.UserId);
            cmd.Parameters.AddWithValue("@shopee_app_id", (object?)settings.ShopeeAppId ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@shopee_shop_id", (object?)settings.ShopeeShopId ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@instagram_user_id", (object?)settings.InstagramUserId ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@instagram_account_id", (object?)settings.InstagramAccountId ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@instagram_api_version", settings.InstagramApiVersion);
            cmd.Parameters.AddWithValue("@telegram_channel_id", (object?)settings.TelegramChannelId ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@cycle_interval_minutes", settings.CycleIntervalMinutes);
            cmd.Parameters.AddWithValue("@max_posts_per_day", settings.MaxPostsPerDay);
            cmd.Parameters.AddWithValue("@max_feed_posts_per_day", settings.MaxFeedPostsPerDay);
            cmd.Parameters.AddWithValue("@max_story_posts_per_day", settings.MaxStoryPostsPerDay);
            cmd.Parameters.AddWithValue("@cycle_start_time", (object?)settings.CycleStartTime ?? "09:00");
            cmd.Parameters.AddWithValue("@cycle_end_time", (object?)settings.CycleEndTime ?? "21:00");
            cmd.Parameters.AddWithValue("@auto_publish", settings.AutoPublish ? 1 : 0);
            cmd.Parameters.AddWithValue("@show_discounts", settings.ShowDiscounts ? 1 : 0);
            cmd.Parameters.AddWithValue("@use_custom_messages", settings.UseCustomMessages ? 1 : 0);
            cmd.Parameters.AddWithValue("@use_telegram_descriptions", settings.UseTelegramDescriptions ? 1 : 0);
            cmd.Parameters.AddWithValue("@scheduled_posts_interval_seconds", settings.ScheduledPostsIntervalSeconds);
            cmd.Parameters.AddWithValue("@auto_backup_minutes", settings.AutoBackupMinutes);
            cmd.Parameters.AddWithValue("@max_backups", settings.MaxBackups);
            cmd.Parameters.AddWithValue("@images_download_dir", (object?)settings.ImagesDownloadDir ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@logs_dir", (object?)settings.LogsDir ?? DBNull.Value);
            cmd.Parameters.AddWithValue("@scoring_config", SerializeScoringConfig(settings.ScoringConfig));
            cmd.Parameters.AddWithValue("@filter_config", SerializeFilterConfig(settings.FilterConfig));
            cmd.Parameters.AddWithValue("@created_at", settings.CreatedAt.ToString("o"));
            cmd.Parameters.AddWithValue("@updated_at", settings.UpdatedAt.ToString("o"));

            cmd.ExecuteNonQuery();
            transaction.Commit();
        }
        catch
        {
            transaction.Rollback();
            throw;
        }
    }

    private static ScoringConfig DeserializeScoringConfig(string? json)
    {
        if (string.IsNullOrEmpty(json))
            return new ScoringConfig();

        try
        {
            return JsonSerializer.Deserialize<ScoringConfig>(json) ?? new ScoringConfig();
        }
        catch
        {
            return new ScoringConfig();
        }
    }

    private static FilterConfig DeserializeFilterConfig(string? json)
    {
        if (string.IsNullOrEmpty(json))
            return new FilterConfig();

        try
        {
            return JsonSerializer.Deserialize<FilterConfig>(json) ?? new FilterConfig();
        }
        catch
        {
            return new FilterConfig();
        }
    }

    private static string SerializeScoringConfig(ScoringConfig? config)
    {
        if (config == null)
            return "{}";

        return JsonSerializer.Serialize(config, new JsonSerializerOptions { WriteIndented = false });
    }

    private static string SerializeFilterConfig(FilterConfig? config)
    {
        if (config == null)
            return "{}";

        return JsonSerializer.Serialize(config, new JsonSerializerOptions { WriteIndented = false });
    }

    private static Settings CreateDefaultSettings()
    {
        var now = DateTime.Now;
        return new Settings
        {
            Id = 1,
            UserId = 1,
            CycleIntervalMinutes = 60,
            MaxPostsPerDay = 5,
            MaxFeedPostsPerDay = 6,
            MaxStoryPostsPerDay = 10,
            CycleStartTime = "09:00",
            CycleEndTime = "21:00",
            AutoPublish = true,
            ShowDiscounts = true,
            UseCustomMessages = false,
            UseTelegramDescriptions = false,
            ScheduledPostsIntervalSeconds = 60,
            AutoBackupMinutes = 15,
            MaxBackups = 20,
            CreatedAt = now,
            UpdatedAt = now,
            ScoringConfig = new ScoringConfig(),
            FilterConfig = new FilterConfig()
        };
    }
}