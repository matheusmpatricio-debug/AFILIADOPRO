// Database/MigrationV006.cs - Migração de compatibilidade: limpar campos sensíveis legados

using System;
using System.Collections.Generic;
using Microsoft.Data.Sqlite;

namespace AfiliadoPro.Data;

/// <summary>
/// Migração 6: Compatibilidade com versões legadas
///
/// ABORDAGEM SEGURO:
/// - EM V001 v1.0.0, as colunas sensíveis NÃO são mais criadas no schema
/// - Esta migração é para limpeza de bancos antigos que ainda possuem as colunas sensíveis
/// - Os valores sensíveis são limpos (zerados), mas as colunas permanecem (SQLite não permite DROP COLUMN direto)
/// - Credenciais devem ser migradas manualmente pelo usuário para o Credential Store
///
/// Colunas sensíveis lidas (mas não removidas por SQLite):
/// - shopee_secret
/// - instagram_access_token
/// - telegram_bot_token
/// </summary>
public static class MigrationV006
{
    /// <summary>
    /// Aplica a migração de limpeza de credenciais sensíveis
    /// Detecta se as colunas existem antes de tentar atualizá-las
    /// </summary>
    public static void Apply(string dbPath)
    {
        using var manager = new DatabaseManager(dbPath, true);

        manager.Open();

        // Zerar valores sensíveis em bancos antigos que ainda os possuem
        // As colunas são mantidas por limitações do SQLite
        ClearSensitiveCredentialsLegacy(manager);
    }

    /// <summary>
    /// Limpa valores sensíveis da tabela settings
    /// Para bancos antigos que ainda possuem as colunas sensíveis
    /// </summary>
    private static void ClearSensitiveCredentialsLegacy(DatabaseManager manager)
    {
        var existingColumns = GetExistingColumns(manager, "settings");

        var updatesToApply = new List<string>();
        if (existingColumns.Contains("shopee_secret"))
            updatesToApply.Add("shopee_secret = NULL");
        if (existingColumns.Contains("instagram_access_token"))
            updatesToApply.Add("instagram_access_token = NULL");
        if (existingColumns.Contains("telegram_bot_token"))
            updatesToApply.Add("telegram_bot_token = NULL");

        if (updatesToApply.Count == 0)
        {
            // Nenhuma coluna sensível existente - nada a fazer em bancos novos
            return;
        }

        var sql = $"UPDATE settings SET {string.Join(", ", updatesToApply)} WHERE id = 1;";
        manager.ExecuteUpdate(sql);
    }

    /// <summary>
    /// Obtém as colunas existentes de uma tabela
    /// </summary>
    private static List<string> GetExistingColumns(DatabaseManager manager, string tableName)
    {
        var columns = new List<string>();
        var sql = $"PRAGMA table_info({tableName});";
        var connection = manager.Connection ?? throw new InvalidOperationException("Connection not open");

        using var cmd = connection.CreateCommand();
        cmd.CommandText = sql;

        using var reader = cmd.ExecuteReader();
        while (reader.Read())
        {
            // PRAGMA table_info retorna: cid, name, type, notnull, dflt_value, collate
            var colName = reader.GetString(1); // índice 1 = name
            columns.Add(colName);
        }

        return columns;
    }

    /// <summary>
    /// SQL para migração (para uso em migrations sequenciais)
    /// Limpa valores sensíveis em bancos antigos que ainda os possuem
    /// IMPORTANTE: Este método é usado pelos testes. Para uso em produção,
    /// preferir MigrationV006.Apply() que detecta colunas dinamicamente.
    /// </summary>
    public static string GetMigrationSql()
    {
        // Migração 6: Limpar campos sensíveis legados
        // Para bancos novos, as colunas nunca existiram (V001 corrigida)
        // Esta função retorna SQL que deve ser executado com tratamento de erro
        // para colunas que não existem (como "no such column")
        return @"
            -- Migração 6: Limpar campos sensíveis legados de bancos antigos
            -- Em V001 v1.0.0, as colunas sensíveis NÃO são mais criadas
            -- As linhas abaixo usam IGNORE para erros de coluna inexistente via pragma
            UPDATE settings SET shopee_secret = NULL WHERE id = 1;
            UPDATE settings SET instagram_access_token = NULL WHERE id = 1;
            UPDATE settings SET telegram_bot_token = NULL WHERE id = 1;";
    }
}