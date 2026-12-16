// App/ScheduledPostsBackgroundWorker.cs - Worker para processamento em background de posts agendados

using System;
using System.Threading;
using System.Threading.Tasks;
using System.Timers;
using Timer = System.Timers.Timer;
using AfiliadoPro.Data;
using AfiliadoPro.Core;

namespace AfiliadoPro.App;

/// <summary>
/// Worker de fundo para processamento de posts agendados
/// Implementa o padrão IHostedService para integração com BackgroundService do .NET
/// </summary>
public class ScheduledPostsBackgroundWorker : IDisposable
{
    private readonly ScheduledPostsService _scheduledPostsService;
    private readonly Timer _timer;
    private bool _disposed = false;
    private bool _isRunning = false;

    public event Action<SchedulingResult>? OnProcessingComplete;
    public event Action<string, string>? OnError;

    public ScheduledPostsBackgroundWorker(
        DatabaseManager dbManager,
        AfiliadoProEngine engine,
        int intervalSeconds = 60,
        ILogger? logger = null)
    {
        _scheduledPostsService = new ScheduledPostsService(
            dbManager,
            engine,
            intervalSeconds,
            logger);

        _timer = new Timer(intervalSeconds * 1000);
        _timer.Elapsed += OnTimerElapsed;

        _scheduledPostsService.OnProcessingComplete += (result) => OnProcessingComplete?.Invoke(result);
        _scheduledPostsService.OnError += (source, message) => OnError?.Invoke(source, message);
    }

    /// <summary>
    /// Inicia o processamento periódico
    /// </summary>
    public Task StartAsync(CancellationToken cancellationToken = default)
    {
        if (_isRunning)
            return Task.CompletedTask;

        _isRunning = true;
        _timer.Start();

        return Task.CompletedTask;
    }

    /// <summary>
    /// Para o processamento
    /// </summary>
    public Task StopAsync(CancellationToken cancellationToken = default)
    {
        if (!_isRunning)
            return Task.CompletedTask;

        _isRunning = false;
        _timer.Stop();

        return Task.CompletedTask;
    }

    private async void OnTimerElapsed(object? sender, ElapsedEventArgs e)
    {
        if (!_isRunning)
            return;

        try
        {
            var result = await _scheduledPostsService.ProcessNowAsync();

            // Notificar sobre o resultado
            if (!result.Success && !string.IsNullOrEmpty(result.ErrorMessage))
            {
                OnError?.Invoke("Processing", result.ErrorMessage);
            }
            else if (result.Success)
            {
                OnProcessingComplete?.Invoke(result);
            }
        }
        catch (Exception ex)
        {
            OnError?.Invoke("Processing", ex.Message);
        }
    }

    /// <summary>
    /// Processa imediatamente os posts agendados
    /// </summary>
    public Task<SchedulingResult> ProcessNowAsync(CancellationToken cancellationToken = default)
    {
        return _scheduledPostsService.ProcessNowAsync(cancellationToken);
    }

    public void Dispose()
    {
        if (!_disposed)
        {
            _timer?.Dispose();
            _scheduledPostsService?.Dispose();
            _disposed = true;
        }
    }
}