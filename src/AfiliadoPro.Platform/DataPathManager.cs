// Platform/DataPathManager.cs - Data path manager

using System;
using System.IO;
using System.Runtime.InteropServices;

namespace AfiliadoPro.Platform;

/// <summary>
/// Manages user data paths across platforms
/// Windows: %LOCALAPPDATA%\AfiliadoPro\
/// Linux:   ~/.local/share/AfiliadoPro/
/// macOS:   ~/Library/Application Support/AfiliadoPro/
/// </summary>
public class DataPathManager
{
    private static readonly Lazy<string> _appDataPath = new(GetAppDataPath());

    public static string AppDataPath => _appDataPath.Value;
    public static string DatabasePath => Path.Combine(AppDataPath, "database");
    public static string DbFilePath => Path.Combine(DatabasePath, "afiliadopro.db");
    public static string BackupsPath => Path.Combine(AppDataPath, "backups", "automatic");
    public static string RecoveryPath => Path.Combine(BackupsPath, "recovery");
    public static string ConfigPath => Path.Combine(AppDataPath, "config");
    public static string LogsPath => Path.Combine(AppDataPath, "logs");
    public static string MediaPath => Path.Combine(AppDataPath, "media");

    /// <summary>
    /// Gets the base data path for the user
    /// </summary>
    private static string GetAppDataPath()
    {
        var baseDir = "AfiliadoPro";

        if (RuntimeInformation.IsOSPlatform(OSPlatform.Windows))
        {
            var localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            return Path.Combine(localAppData, baseDir);
        }
        else if (RuntimeInformation.IsOSPlatform(OSPlatform.Linux))
        {
            return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Personal),
                               ".local", "share", baseDir);
        }
        else if (RuntimeInformation.IsOSPlatform(OSPlatform.OSX))
        {
            return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Personal),
                               "Library", "Application Support", baseDir);
        }

        // Fallback for other platforms
        return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Personal),
                           "." + baseDir.ToLowerInvariant());
    }

    /// <summary>
    /// Creates necessary directories if they don't exist
    /// </summary>
    public static void EnsureDirectories()
    {
        var directories = new[]
        {
            DatabasePath,
            BackupsPath,
            RecoveryPath,
            ConfigPath,
            LogsPath,
            MediaPath
        };

        foreach (var dir in directories)
        {
            if (!Directory.Exists(dir))
            {
                Directory.CreateDirectory(dir);
            }
        }
    }

    /// <summary>
    /// Checks if there is sufficient disk space
    /// </summary>
    public static (bool HasSpace, long AvailableBytes, long RequiredBytes) CheckDiskSpace(long requiredBytes)
    {
        try
        {
            var rootPath = Path.GetPathRoot(AppDataPath);
            if (string.IsNullOrEmpty(rootPath))
            {
                rootPath = Environment.GetFolderPath(Environment.SpecialFolder.Personal);
            }

            var drive = new DriveInfo(rootPath);
            var available = drive.AvailableFreeSpace;

            return (available >= requiredBytes, available, requiredBytes);
        }
        catch
        {
            return (false, 0, requiredBytes);
        }
    }
}