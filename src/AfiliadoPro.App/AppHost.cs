// App/AppHost.cs - Host do aplicativo com gerenciamento de threads

using System;
using System.Globalization;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Avalonia;
using Avalonia.Controls.ApplicationLifetimes;
using Avalonia.Threading;

namespace AfiliadoPro.App;

/// <summary>
/// Host do aplicativo que gerencia ciclo de vida e recursos
/// </summary>
public class AppHost
{
    private readonly CancellationTokenSource _cancellationTokenSource = new();

    public AppHost()
    {
        IsRunning = false;
        IsBackgroundRunning = false;
    }

    public bool IsRunning { get; private set; }
    public bool IsBackgroundRunning { get; private set; }

    /// <summary>
    /// Inicia o aplicativo
    /// </summary>
    public Task Start(CultureInfo? culture = null)
    {
        if (culture != null)
        {
            Thread.CurrentThread.CurrentCulture = culture;
            Thread.CurrentThread.CurrentUICulture = culture;
        }

        IsRunning = true;
        return Task.CompletedTask;
    }

    /// <summary>
    /// Para o loop principal
    /// </summary>
    public void Stop()
    {
        IsRunning = false;
        _cancellationTokenSource.Cancel();
    }

    /// <summary>
    /// Executa tarefa na thread da UI
    /// </summary>
    public Task InvokeAsync(Action action)
    {
        Dispatcher.UIThread.InvokeAsync(action);
        return Task.CompletedTask;
    }

    /// <summary>
    /// Executa tarefa em thread de fundo
    /// </summary>
    public Task RunBackground(Func<CancellationToken, Task> taskFunc)
    {
        IsBackgroundRunning = true;
        return taskFunc(_cancellationTokenSource.Token);
    }

    /// <summary>
    /// Aguarda conclusão de tarefas
    /// </summary>
    public void WaitForExit()
    {
        // Fechar janela principal (deve ser chamado via App.xaml.cs)
        // Este método é mantido para compatibilidade
    }

    /// <summary>
    /// Libera recursos
    /// </summary>
    public void Dispose()
    {
        _cancellationTokenSource.Dispose();
        IsRunning = false;
        IsBackgroundRunning = false;
    }
}