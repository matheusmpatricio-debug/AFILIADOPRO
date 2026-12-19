// Database/ImportExportService.cs - Serviço de exportação e importação

using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Security.Cryptography;
using System.Text.Json;
using System.Threading;
using AfiliadoPro.Core;
using Microsoft.Data.Sqlite;

namespace AfiliadoPro.Data;

/// <summary>
/// Manifesto para exportação
/// </summary>
public class ExportManifest
{
    public string AppVersion { get; set; } = string.Empty;
    public string SchemaVersion { get; set; } = string.Empty;
    public DateTime ExportDate { get; set; }
    public List<FileEntry> Files { get; set; } = new();
}

/// <summary>
/// Entry de arquivo no manifesto
/// </summary>
public class FileEntry
{
    public string Path { get; set; } = string.Empty;
    public string Sha256 { get; set; } = string.Empty;
    public long Size { get; set; }
}

/// <summary>
/// Serviço de exportação e importação
/// </summary>
public class ImportExportService
{
    private readonly string _appVersion;

    public ImportExportService(string appVersion = "1.0.0")
    {
        _appVersion = appVersion;
    }

    /// <summary>
    /// Exporta os dados para um arquivo ZIP
    /// Usa backup API do SQLite para evitar file locking
    /// Conteúdo: database/, media/, configuration/preferences.json, manifest.json
    /// </summary>
    public string Export(string dataPath, string exportPath)
    {
        var zipPath = Path.Combine(exportPath, $"afiliadopro_export_{DateTime.Now:yyyyMMdd_HHmmss}.zip");

        // Garantir que o diretório de exportação existe
        if (!Directory.Exists(exportPath))
        {
            Directory.CreateDirectory(exportPath);
        }

        // Coletar arquivos para o manifesto
        var filesForManifest = new List<(string path, string fullPath)>();
        var entriesToCreate = new List<(string entryName, string sourcePath)>();

        // Primeiro, criar backup do banco de dados usando o BackupService
        var dbPath = Path.Combine(dataPath, "afiliadopro.db");
        if (File.Exists(dbPath))
        {
            var tempDbPath = Path.Combine(Path.GetTempPath(), $"afiliadopro_export_{Guid.NewGuid():N}.db");
            var backupService = new BackupService(dbPath, tempDbPath);
            if (backupService.MakeBackup())
            {
                filesForManifest.Add(("database/afiliadopro.db", tempDbPath));
                entriesToCreate.Add(("database/afiliadopro.db", tempDbPath));
            }
        }

        // Adicionar configurações ao ZIP
        var prefsPath = Path.Combine(dataPath, "config", "preferences.json");
        if (File.Exists(prefsPath))
        {
            filesForManifest.Add(("configuration/preferences.json", prefsPath));
            entriesToCreate.Add(("configuration/preferences.json", prefsPath));
        }

        // Adicionar pasta media/ (imagens baixadas) - sem credenciais
        var mediaPath = Path.Combine(dataPath, "media");
        if (Directory.Exists(mediaPath))
        {
            var mediaFiles = Directory.GetFiles(mediaPath, "*", SearchOption.AllDirectories);
            foreach (var mediaFile in mediaFiles)
            {
                var relativePath = Path.GetRelativePath(mediaPath, mediaFile);
                entriesToCreate.Add(("media/" + relativePath, mediaFile));
                filesForManifest.Add(("media/" + relativePath, mediaFile));
            }
        }

        // Calcular hashes antes de criar o ZIP
        var manifest = CreateManifest(filesForManifest);
        var json = JsonSerializer.Serialize(manifest, new JsonSerializerOptions { WriteIndented = true });

        // Criar o ZIP em um bloco separado para garantir liberação de recursos
        using (var zip = ZipFile.Open(zipPath, ZipArchiveMode.Create))
        {
            // Adicionar todos os arquivos
            foreach (var (entryName, sourcePath) in entriesToCreate)
            {
                if (File.Exists(sourcePath))
                {
                    var entry = zip.CreateEntry(entryName);
                    using var fileStream = File.OpenRead(sourcePath);
                    using var entryStream = entry.Open();
                    fileStream.CopyTo(entryStream);
                    entryStream.Flush();
                }
            }

            // Adicionar manifesto
            var manifestEntry = zip.CreateEntry("manifest.json");
            using var manifestStream = manifestEntry.Open();
            using var sw = new System.IO.StreamWriter(manifestStream);
            sw.Write(json);
            sw.Flush();
        }

        // Limpar arquivos temporários (exceto preferences.json que está no original)
        foreach (var (_, fullPath) in filesForManifest)
        {
            // Não deletar o preferences.json original
            if (File.Exists(fullPath) && fullPath != prefsPath)
            {
                try { File.Delete(fullPath); } catch { }
            }
        }

        // Aguardar para liberar locks do sistema de arquivos
        System.Threading.Thread.Sleep(300);

        return zipPath;
    }

    /// <summary>
    /// Importa dados de um arquivo ZIP
    /// </summary>
    public string Import(string zipPath, string dataPath, out List<string> errors)
    {
        errors = new List<string>();

        if (!File.Exists(zipPath))
        {
            errors.Add("Arquivo de exportação não encontrado");
            return string.Empty;
        }

        using var zip = ZipFile.OpenRead(zipPath);

        // Validar manifesto
        var manifestEntry = zip.GetEntry("manifest.json");
        if (manifestEntry == null)
        {
            errors.Add("Manifesto não encontrado");
            return string.Empty;
        }

        ExportManifest manifest;
        using (var stream = manifestEntry.Open())
        using (var sr = new System.IO.StreamReader(stream))
        {
            var json = sr.ReadToEnd();
            manifest = JsonSerializer.Deserialize<ExportManifest>(json) ?? new ExportManifest();
        }

        // Verificar versão
        if (manifest.AppVersion != _appVersion)
        {
            errors.Add($"Versão do aplicativo diferente: exportado em {manifest.AppVersion}, atual { _appVersion}");
        }

        // Verificar integridade dos arquivos
        foreach (var file in manifest.Files)
        {
            var entry = zip.GetEntry(file.Path);
            if (entry == null)
            {
                errors.Add($"Arquivo ausente no ZIP: {file.Path}");
                continue;
            }

            // Calcular hash do conteúdo do entry
            using var entryStream = entry.Open();
            using var sha256 = SHA256.Create();
            var hash = BitConverter.ToString(sha256.ComputeHash(entryStream)).Replace("-", "").ToLowerInvariant();

            if (hash != file.Sha256.ToLowerInvariant())
            {
                errors.Add($"Hash incompatível para: {file.Path}");
            }
        }

        if (errors.Count > 0)
        {
            return string.Empty;
        }

        // Criar diretório temporário
        var tempDir = Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString());
        Directory.CreateDirectory(tempDir);

        try
        {
            // Extrair arquivos
            foreach (var entry in zip.Entries)
            {
                if (entry.FullName == "manifest.json")
                    continue; // Não extrair manifesto

                var extractPath = Path.Combine(tempDir, entry.FullName);
                var directory = Path.GetDirectoryName(extractPath);
                if (!string.IsNullOrEmpty(directory))
                {
                    Directory.CreateDirectory(directory);
                }
                // Só extrair arquivos, não diretórios
                if (!entry.FullName.EndsWith("/"))
                {
                    entry.ExtractToFile(extractPath, true);
                }
            }

            // Verificar integridade do banco
            var dbPathTemp = Path.Combine(tempDir, "database", "afiliadopro.db");
            if (File.Exists(dbPathTemp))
            {
                using var connection = new SqliteConnection($"Data Source={dbPathTemp}");
                connection.Open();
                using var cmd = connection.CreateCommand();
                cmd.CommandText = "PRAGMA integrity_check;";
                var result = cmd.ExecuteScalar()?.ToString();
                if (result != "OK")
                {
                    errors.Add("Integridade do banco de dados falhou após importação");
                    return string.Empty;
                }
            }

            // Backup do estado atual
            var targetDbPath = Path.Combine(dataPath, "afiliadopro.db");
            if (File.Exists(targetDbPath))
            {
                var backupFile = Path.Combine(dataPath, "backups", "recovery", $"afiliadopro_backup_{DateTime.Now:yyyyMMdd_HHmmss}.db");
                var backupService = new BackupService(targetDbPath, backupFile);
                backupService.MakeBackup();
            }

            // Substituir dados atuais
            var targetPath = Path.Combine(dataPath, "afiliadopro.db");
            if (File.Exists(targetPath))
            {
                File.Delete(targetPath);
            }
            File.Copy(dbPathTemp, targetPath);

            // Copiar preferences.json se existir
            var tempPrefsPath = Path.Combine(tempDir, "configuration", "preferences.json");
            if (File.Exists(tempPrefsPath))
            {
                var targetConfigDir = Path.Combine(dataPath, "config");
                Directory.CreateDirectory(targetConfigDir);
                var targetPrefsPath = Path.Combine(dataPath, "config", "preferences.json");
                File.Copy(tempPrefsPath, targetPrefsPath, true);
            }

            // Copiar pasta media/ se existir
            var tempMediaPath = Path.Combine(tempDir, "media");
            if (Directory.Exists(tempMediaPath))
            {
                var targetMediaPath = Path.Combine(dataPath, "media");
                if (Directory.Exists(targetMediaPath))
                {
                    Directory.Delete(targetMediaPath, true);
                }
                DirectoryCopy(tempMediaPath, targetMediaPath, true);
            }

            return "Importação concluída com sucesso";
        }
        catch (Exception ex)
        {
            errors.Add($"Erro na importação: {ex.Message}");
            return string.Empty;
        }
        finally
        {
            // Limpar diretório temporário
            if (Directory.Exists(tempDir))
            {
                try { Directory.Delete(tempDir, true); } catch { }
            }
        }
    }

    /// <summary>
    /// Cria o manifesto para exportação
    /// </summary>
    private ExportManifest CreateManifest(List<(string path, string fullPath)> files)
    {
        var manifest = new ExportManifest
        {
            AppVersion = _appVersion,
            SchemaVersion = "1.0.0",
            ExportDate = DateTime.Now,
            Files = new List<FileEntry>()
        };

        // Calcular hashes para cada arquivo
        foreach (var (path, fullPath) in files)
        {
            if (!File.Exists(fullPath))
                continue;

            var entry = new FileEntry
            {
                Path = path,
                Size = new FileInfo(fullPath).Length
            };
            using var fileStream = File.OpenRead(fullPath);
            using var sha256 = SHA256.Create();
            var hash = BitConverter.ToString(sha256.ComputeHash(fileStream)).Replace("-", "").ToLowerInvariant();
            entry.Sha256 = hash;
            manifest.Files.Add(entry);
        }

        return manifest;
    }

    /// <summary>
    /// Verifica se a exportação contém segredos
    /// </summary>
    public bool ContainsSecrets(string zipPath)
    {
        if (!File.Exists(zipPath))
            return true;

        using var zip = ZipFile.OpenRead(zipPath);

        foreach (var entry in zip.Entries)
        {
            using var stream = entry.Open();
            using var reader = new StreamReader(stream);
            var content = reader.ReadToEnd();

            // Padrões de segredos comuns
            var secrets = new[]
            {
                "access_token", "secret_key", "password", "token",
                "api_key", "auth_token", "credential", "private_key",
                "bot_token", "telegram_bot_token", "instagram_access_token"
            };

            foreach (var secret in secrets)
            {
                if (content.Contains(secret, StringComparison.OrdinalIgnoreCase))
                {
                    return true;
                }
            }
        }

        return false;
    }

    /// <summary>
    /// Copia recursivamente um diretório
    /// </summary>
    private static void DirectoryCopy(string sourceDirToCopy, string destDirToCopy, bool copySubDirs)
    {
        var dir = new DirectoryInfo(sourceDirToCopy);
        if (!dir.Exists)
        {
            throw new DirectoryNotFoundException($"Diretório não encontrado: {sourceDirToCopy}");
        }

        var dirs = dir.GetDirectories();
        Directory.CreateDirectory(destDirToCopy);

        foreach (var subdir in dirs)
        {
            var destTarget = Path.Combine(destDirToCopy, subdir.Name);
            DirectoryCopy(subdir.FullName, destTarget, copySubDirs);
        }

        var files = dir.GetFiles();
        foreach (var file in files)
        {
            var targetFilePath = Path.Combine(destDirToCopy, file.Name);
            file.CopyTo(targetFilePath, true);
        }
    }
}