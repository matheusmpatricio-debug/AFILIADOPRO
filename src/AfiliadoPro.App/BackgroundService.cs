// App/BackgroundService.cs - Serviço de execução em background

using System;
using System.Threading;
using System.Threading.Tasks;

namespace AfiliadoPro.App;

/// <summary>
/// Serviço de execução em background para tarefas periódicas
/// </summary>
public class BackgroundService : IDisposable
{
    private readonly CancellationTokenSource _cancellationTokenSource = new();
    private Task? _runningTask;
    private bool _disposed = false;

    public event Action<Exception>? OnError;

    /// <summary>
    /// Inicia o serviço com o intervalo especificado
    /// </summary>
    public void Start(TimeSpan interval, Func<CancellationToken, Task> work)
    {
        if (_runningTask != null)
            throw new InvalidOperationException("Serviço já está em execução");

        _runningTask = ExecuteAsync(interval, work, _cancellationTokenSource.Token);
    }

    /// <summary>
    /// Loop principal do serviço
    /// </summary>
    private async Task ExecuteAsync(TimeSpan interval, Func<CancellationToken, Task> work, CancellationToken cancellationToken)
    {
        while (!cancellationToken.IsCancellationRequested)
        {
            try
            {
                await work(cancellationToken);
            }
            catch (Exception ex)
            {
                OnError?.Invoke(ex);
            }

            try
            {
                await Task.Delay(interval, cancellationToken);
            }
            catch (TaskCanceledException)
            {
                // Serviço foi cancelado
            }
        }
    }

    /// <summary>
    /// Para o serviço
    /// </summary>
    public async Task StopAsync()
    {
        _cancellationTokenSource.Cancel();

        if (_runningTask != null)
        {
            try
            {
                await _runningTask.ConfigureAwait(false);
            }
            catch (OperationCanceledException)
            {
                // Normal para serviço cancelado
            }
        }
    }

    public void Dispose()
    {
        if (!_disposed)
        {
            _cancellationTokenSource.Dispose();
            _disposed = true;
        }
    }
}