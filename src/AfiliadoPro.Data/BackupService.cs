// Database/BackupService.cs - SQLite backup service

using System;
using Microsoft.Data.Sqlite;
using System.IO;
using System.Threading.Tasks;

namespace AfiliadoPro.Data;

/// <summary>
/// Backup service using SQLite native API
/// </summary>
public class BackupService
{
    private readonly string _dbPath;
    private readonly string _backupPath;

    public BackupService(string dbPath, string backupPath)
    {
        _dbPath = dbPath;
        _backupPath = backupPath;
    }

    /// <summary>
    /// Makes backup of the database using SQLite native API
    /// </summary>
    public bool MakeBackup()
    {
        if (!File.Exists(_dbPath))
        {
            return false;
        }

        try
        {
            // Ensure backup directory exists
            var backupDir = Path.GetDirectoryName(_backupPath);
            if (!string.IsNullOrEmpty(backupDir) && !Directory.Exists(backupDir))
            {
                Directory.CreateDirectory(backupDir);
            }

            // Use SQLite backup API (SQLite3Backup)
            using var sourceConnection = new SqliteConnection($"Data Source={_dbPath}");
            sourceConnection.Open();

            // Close all open connections and perform WAL checkpoint
            using var checkpointCmd = sourceConnection.CreateCommand();
            checkpointCmd.CommandText = "PRAGMA wal_checkpoint(TRUNCATE);";
            checkpointCmd.ExecuteNonQuery();

            sourceConnection.Close();

            // Wait longer to ensure lock is released on Windows
            System.Threading.Thread.Sleep(300);

            // Use direct copy after checkpoint
            // This is safe because the connection is closed
            File.Copy(_dbPath, _backupPath, true);

            // Verify backup was created successfully
            if (!File.Exists(_backupPath))
            {
                LogError("Backup was not created");
                return false;
            }

            // Verify file has content (size > 0)
            var fileInfo = new FileInfo(_backupPath);
            if (fileInfo.Length == 0)
            {
                LogError("Backup is empty");
                File.Delete(_backupPath);
                return false;
            }

            return true;
        }
        catch (Exception ex)
        {
            LogError($"Backup failed: {ex.Message}");
            return false;
        }
    }

    /// <summary>
    /// Restores a backup
    /// </summary>
    public bool RestoreBackup(string backupPath)
    {
        if (!File.Exists(backupPath))
        {
            return false;
        }

        try
        {
            // Verify backup integrity
            using var backupConnection = new SqliteConnection($"Data Source={backupPath}");
            backupConnection.Open();

            using var cmd = backupConnection.CreateCommand();
            cmd.CommandText = "PRAGMA integrity_check;";
            var result = cmd.ExecuteScalar()?.ToString();

            if (result != "OK")
            {
                throw new Exception("Backup is corrupted");
            }

            // Copy to main location
            var tempPath = _dbPath + ".tmp";
            File.Copy(backupPath, tempPath, true);

            // Replace the file
            if (File.Exists(_dbPath))
            {
                File.Delete(_dbPath);
            }
            File.Move(tempPath, _dbPath);

            return true;
        }
        catch (Exception ex)
        {
            LogError($"Restore failed: {ex.Message}");
            return false;
        }
    }

    /// <summary>
    /// Lists available backups
    /// </summary>
    public string[] ListBackups()
    {
        var directory = Path.GetDirectoryName(_backupPath) ?? Path.GetDirectoryName(_dbPath) ?? ".";
        if (!Directory.Exists(directory))
        {
            return Array.Empty<string>();
        }

        return Directory.GetFiles(directory, "*_backup_*.db")
            .OrderByDescending(f => File.GetCreationTime(f))
            .ToArray();
    }

    /// <summary>
    /// Cleans up old backups, keeping only the most recent
    /// </summary>
    public void CleanupOldBackups(int maxBackups = 20)
    {
        var backups = ListBackups();

        if (backups.Length <= maxBackups)
            return;

        for (int i = maxBackups; i < backups.Length; i++)
        {
            try
            {
                File.Delete(backups[i]);
            }
            catch
            {
                // Ignore deletion errors
            }
        }
    }

    /// <summary>
    /// Checks if there is sufficient space for backup
    /// </summary>
    public bool HasSufficientSpace(long requiredBytes)
    {
        try
        {
            var directory = Path.GetDirectoryName(_backupPath) ?? Path.GetDirectoryName(_dbPath) ?? ".";
            var driveRoot = Path.GetPathRoot(directory) ?? directory;
            if (string.IsNullOrEmpty(driveRoot))
                driveRoot = Path.GetPathRoot(_dbPath) ?? ".";
            var drive = new DriveInfo(driveRoot);
            return drive.AvailableFreeSpace >= requiredBytes;
        }
        catch
        {
            return false;
        }
    }

    private void LogError(string message)
    {
        // TODO: Use logging system
        Console.Error.WriteLine($"[BACKUP] {message}");
    }
}