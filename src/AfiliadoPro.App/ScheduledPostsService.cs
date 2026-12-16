// App/ScheduledPostsService.cs - Serviço de background para processamento de posts agendados

using System;
using System.Threading;
using System.Threading.Tasks;
using System.Timers;
using Timer = System.Timers.Timer;
using AfiliadoPro.Data;
using AfiliadoPro.Core;

namespace AfiliadoPro.App;

/// <summary>
/// Interface mínima para logging
/// </summary>
public interface ILogger
{
    void LogInformation(string source, string message);
    void LogWarning(string source, string message);
    void LogError(string source, string message);
}

/// <summary>
/// Serviço de background para processamento automático de posts agendados
/// Executa a cada intervalo configurável (padrão: 1 minuto)
/// </summary>
public class ScheduledPostsService : IDisposable
{
    private readonly AfiliadoProEngine _engine;
    private readonly DatabaseManager _dbManager;
    private readonly Timer _timer;
    private readonly int _intervalSeconds;
    private bool _disposed = false;
    private bool _isProcessing = false;
    private ILogger? _logger;

    public event Action<SchedulingResult>? OnProcessingComplete;
    public event Action<string, string>? OnError;

    public ScheduledPostsService(
        DatabaseManager dbManager,
        AfiliadoProEngine engine,
        int intervalSeconds = 60,
        ILogger? logger = null)
    {
        _dbManager = dbManager;
        _engine = engine;
        _intervalSeconds = intervalSeconds;

        _timer = new Timer(intervalSeconds * 1000);
        _timer.Elapsed += OnTimerElapsed;

        _logger = logger;
    }

    /// <summary>
    /// Inicia o processamento periódico de posts agendados
    /// </summary>
    public void Start()
    {
        LogInformation("Iniciando ScheduledPostsService", $"Intervalo: {_intervalSeconds}s");
        _timer.Start();
    }

    /// <summary>
    /// Para o processamento periódico
    /// </summary>
    public void Stop()
    {
        LogInformation("Parando ScheduledPostsService", "Timer desativado");
        _timer.Stop();
    }

    /// <summary>
    /// Processa imediatamente os posts agendados
    /// </summary>
    public async Task<SchedulingResult> ProcessNowAsync(CancellationToken ct = default)
    {
        if (_isProcessing)
        {
            LogWarning("Processamento em andamento", "Ignorando solicitação de processamento simultâneo");
            return new SchedulingResult { Success = false, ErrorMessage = "Processamento já em andamento" };
        }

        _isProcessing = true;
        try
        {
            var result = await _engine.ProcessScheduledPostsAsync(ct);
            OnProcessingComplete?.Invoke(result);

            if (result.Success)
            {
                LogInformation("Processamento concluído",
                    $"Total: {result.TotalScheduled}, Publicados: {result.Published}, Falhos: {result.Failed}");
            }
            else
            {
                LogError("Falha no processamento", result.ErrorMessage ?? "Erro desconhecido");
            }

            return result;
        }
        catch (Exception ex)
        {
            LogError("Exceção no processamento", ex.Message);
            OnError?.Invoke("ProcessingError", ex.Message);

            return new SchedulingResult
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
        finally
        {
            _isProcessing = false;
        }
    }

    private async void OnTimerElapsed(object? sender, ElapsedEventArgs e)
    {
        // Não processar se já estiver processando
        if (_isProcessing)
            return;

        _ = Task.Run(async () => await ProcessNowAsync());
    }

    private void LogInformation(string source, string message)
    {
        _logger?.LogInformation(source, message);
    }

    private void LogWarning(string source, string message)
    {
        _logger?.LogWarning(source, message);
    }

    private void LogError(string source, string message)
    {
        _logger?.LogError(source, message);
    }

    public void Dispose()
    {
        if (!_disposed)
        {
            _timer?.Dispose();
            _disposed = true;
        }
    }
}