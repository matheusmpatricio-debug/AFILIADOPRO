// Database/DbInitializer.cs - Inicialização do banco de dados

using System;
using Microsoft.Data.Sqlite;
using System.IO;
using AfiliadoPro.Core;

namespace AfiliadoPro.Data;

/// <summary>
/// Inicializa o banco de dados, criando tabelas se necessário
/// </summary>
public static class DbInitializer
{
    /// <summary>
    /// Inicializa o banco de dados
    /// </summary>
    public static void Initialize(string dbPath)
    {
        var directory = Path.GetDirectoryName(dbPath);
        if (!string.IsNullOrEmpty(directory) && !Directory.Exists(directory))
        {
            Directory.CreateDirectory(directory);
        }

        // Verificar se o arquivo existe
        var exists = File.Exists(dbPath);

        if (!exists)
        {
            // Criar novo banco
            CreateDatabase(dbPath);
        }
        else
        {
            // Executar migrações pendentes
            Migrations.RunAll(dbPath);
        }

        // Garantir que o settings está sempre com dados padrão
        EnsureSettings(dbPath);
    }

    /// <summary>
    /// Cria um novo banco com todas as tabelas
    /// </summary>
    private static void CreateDatabase(string dbPath)
    {
        using var manager = new DatabaseManager(dbPath);
        manager.Open();

        // Executar migração 1 (criação de tabelas)
        var sql = Migrations.GetMigrationSql(1);
        if (!string.IsNullOrEmpty(sql))
        {
            using var transaction = manager.BeginTransaction();
            try
            {
                manager.ExecuteUpdate(sql);
                transaction.Commit();
            }
            catch
            {
                transaction.Rollback();
                throw;
            }
        }

        // Seed inicial
        Migrations.Seed(manager);
    }

    /// <summary>
    /// Garante que há um registro de settings
    /// </summary>
    private static void EnsureSettings(string dbPath)
    {
        using var manager = new DatabaseManager(dbPath);
        var sql = "SELECT id FROM settings WHERE id = 1;";
        var result = manager.ExecuteScalar(sql);

        if (result == null)
        {
            using var connection = new SqliteConnection(manager.ConnectionString);
            connection.Open();

            var insertSql = @"
                INSERT INTO settings (id, created_at, updated_at, cycle_interval_minutes, max_posts_per_day, auto_publish)
                VALUES (1, @now, @now, 60, 5, 1);";

            using var cmd = connection.CreateCommand();
            cmd.CommandText = insertSql;
            cmd.Parameters.AddWithValue("@now", DateTime.Now.ToString("o"));
            cmd.ExecuteNonQuery();
        }
    }

    /// <summary>
    /// Verifica se o banco está pronto para uso
    /// </summary>
    public static bool IsReady(string dbPath)
    {
        try
        {
            if (!File.Exists(dbPath))
                return false;

            using var manager = new DatabaseManager(dbPath, true);
            var integrity = manager.CheckIntegrity();
            return integrity == "OK";
        }
        catch
        {
            return false;
        }
    }
}