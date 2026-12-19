// Database/Logger.cs - Logging system

using System;
using System.IO;
using System.Text;

namespace AfiliadoPro.Data;

/// <summary>
/// Simple logger for the application
/// </summary>
public class Logger
{
    private static readonly Lazy<Logger> _instance = new(() => new Logger());
    public static Logger Instance => _instance.Value;

    private readonly string _logPath;
    private readonly object _lock = new();

    private Logger()
    {
        var localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        var appDataPath = Path.Combine(localAppData, "AfiliadoPro", "logs");
        Directory.CreateDirectory(appDataPath);
        _logPath = Path.Combine(appDataPath, "afiliadopro.log");
    }

    public enum LogLevel
    {
        Debug,
        Info,
        Warning,
        Error,
        Critical
    }

    /// <summary>
    /// Debug log
    /// </summary>
    public void Debug(string module, string message)
    {
        Log(LogLevel.Debug, module, message);
    }

    /// <summary>
    /// Info log
    /// </summary>
    public void Info(string module, string message)
    {
        Log(LogLevel.Info, module, message);
    }

    /// <summary>
    /// Warning log
    /// </summary>
    public void Warning(string module, string message)
    {
        Log(LogLevel.Warning, module, message);
    }

    /// <summary>
    /// Error log
    /// </summary>
    public void Error(string module, string message, Exception? ex = null)
    {
        var fullMessage = ex != null ? $"{message} - {ex.Message}" : message;
        Log(LogLevel.Error, module, fullMessage);
    }

    /// <summary>
    /// Critical log
    /// </summary>
    public void Critical(string module, string message, Exception? ex = null)
    {
        var fullMessage = ex != null ? $"{message} - {ex.Message}" : message;
        Log(LogLevel.Critical, module, fullMessage);
    }

    /// <summary>
    /// Records log to file
    /// </summary>
    private void Log(LogLevel level, string module, string message)
    {
        var timestamp = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss.fff");
        var levelStr = level.ToString().ToUpper();
        var logLine = $"[{timestamp}] [{levelStr}] [{module}] {message}";

        lock (_lock)
        {
            try
            {
                File.AppendAllText(_logPath, logLine + Environment.NewLine, Encoding.UTF8);
            }
            catch
            {
                // Ignore write errors
            }
        }

        // Also write to console for debug
        Console.WriteLine(logLine);
    }

    /// <summary>
    /// Cleans up old logs (keeps last N days)
    /// </summary>
    public void Cleanup(int daysToKeep = 7)
    {
        if (!File.Exists(_logPath))
            return;

        try
        {
            var info = new FileInfo(_logPath);
            if (info.LastWriteTime < DateTime.Now.AddDays(-daysToKeep))
            {
                File.Delete(_logPath);
            }
        }
        catch
        {
            // Ignore errors
        }
    }

    /// <summary>
    /// Gets recent logs
    /// </summary>
    public string[] GetRecentLogs(int count = 100)
    {
        if (!File.Exists(_logPath))
            return Array.Empty<string>();

        try
        {
            var lines = File.ReadAllLines(_logPath);
            if (lines.Length <= count)
                return lines;

            return lines[^count..];
        }
        catch
        {
            return Array.Empty<string>();
        }
    }
}