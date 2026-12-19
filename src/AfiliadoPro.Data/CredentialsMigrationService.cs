// Database/CredentialsMigrationService.cs - Serviço de migração de credenciais

using System;
using System.Data;
using Microsoft.Data.Sqlite;

namespace AfiliadoPro.Data;

/// <summary>
/// Serviço responsável por migrar credenciais sensíveis do Settings antigo
/// para o Credential Store durante a primeira inicialização após a migração V006
/// </summary>
public class CredentialsMigrationService
{
    private readonly string _connectionString;
    private readonly CredentialService _credentialService;

    public CredentialsMigrationService(string dbPath, CredentialService credentialService)
    {
        _connectionString = new SqliteConnectionStringBuilder
        {
            DataSource = dbPath,
            Mode = SqliteOpenMode.ReadWriteCreate,
            Cache = SqliteCacheMode.Default
        }.ConnectionString;
        _credentialService = credentialService;
    }

    /// <summary>
    /// Verifica se há credenciais sensíveis no banco que precisam ser migrados
    /// </summary>
    public bool HasCredentialsToMigrate()
    {
        using var connection = new SqliteConnection(_connectionString);
        connection.Open();

        // Verificar colunas antigas existentes
        var sql = @"
            SELECT COUNT(*) FROM pragma_table_info('settings')
            WHERE name = 'shopee_secret' OR name = 'instagram_access_token' OR name = 'telegram_bot_token';";

        using var cmd = connection.CreateCommand();
        cmd.CommandText = sql;

        var hasColumns = (long)cmd.ExecuteScalar() > 0;
        if (!hasColumns)
            return false;

        // Verificar se existem valores sensíveis
        sql = @"
            SELECT COUNT(*) FROM settings
            WHERE shopee_secret IS NOT NULL
               OR instagram_access_token IS NOT NULL
               OR telegram_bot_token IS NOT NULL;";

        cmd.CommandText = sql;
        var count = (long)cmd.ExecuteScalar();
        return count > 0;
    }

    /// <summary>
    /// Migra credenciais do banco para o Credential Store
    /// </summary>
    public bool MigrateCredentials()
    {
        using var connection = new SqliteConnection(_connectionString);
        connection.Open();

        // Verificar se as colunas sensíveis existem (banco antigo)
        var columnsExistSql = @"
            SELECT COUNT(*) FROM pragma_table_info('settings')
            WHERE name = 'shopee_secret';";

        using var checkCmd = connection.CreateCommand();
        checkCmd.CommandText = columnsExistSql;
        var hasShopeeSecretColumn = (long)checkCmd.ExecuteScalar() > 0;

        if (!hasShopeeSecretColumn)
        {
            // Colunas sensíveis já foram removidas - nada a migrar
            return true;
        }

        // Ler credenciais do banco antigo
        var selectSql = @"
            SELECT shopee_secret, instagram_access_token, telegram_bot_token
            FROM settings WHERE id = 1;";

        using var cmd = connection.CreateCommand();
        cmd.CommandText = selectSql;

        using var reader = cmd.ExecuteReader();
        if (reader.Read())
        {
            // Migrar Shopee Secret
            if (!reader.IsDBNull("shopee_secret") && !string.IsNullOrEmpty(reader.GetString("shopee_secret")))
            {
                _credentialService.SaveShopeeSecret(reader.GetString("shopee_secret"));
            }

            // Migrar Instagram Access Token
            if (!reader.IsDBNull("instagram_access_token") && !string.IsNullOrEmpty(reader.GetString("instagram_access_token")))
            {
                _credentialService.SaveInstagramAccessToken(reader.GetString("instagram_access_token"));
            }

            // Migrar Telegram Bot Token
            if (!reader.IsDBNull("telegram_bot_token") && !string.IsNullOrEmpty(reader.GetString("telegram_bot_token")))
            {
                _credentialService.SaveTelegramBotToken(reader.GetString("telegram_bot_token"));
            }
        }

        return true;
    }

    /// <summary>
    /// Gera SQL para limpar credenciais sensíveis após migração
    /// (Chamar após garantir que estão no Credential Store)
    /// </summary>
    public string GetCleanupSql()
    {
        return @"
            -- Zerar valores sensíveis após migração
            UPDATE settings SET
                shopee_secret = NULL,
                instagram_access_token = NULL,
                telegram_bot_token = NULL
            WHERE id = 1;";
    }
}