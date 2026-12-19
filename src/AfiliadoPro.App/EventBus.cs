// App/EventBus.cs - Event bus para comunicação entre módulos

using System;
using System.Collections.Concurrent;
using System.Threading.Tasks;

namespace AfiliadoPro.App;

/// <summary>
/// Event bus para comunicação entre componentes do aplicativo
/// </summary>
public class EventBus
{
    private static readonly Lazy<EventBus> _instance = new(() => new EventBus());
    public static EventBus Instance => _instance.Value;

    private readonly ConcurrentDictionary<Type, object> _handlers = new();

    private EventBus() { }

    /// <summary>
    /// Registra um handler para um tipo de evento
    /// </summary>
    public void Register<T>(Action<T> handler) where T : class
    {
        var handlers = (ConcurrentBag<Action<T>>)_handlers.GetOrAdd(typeof(T), _ => new ConcurrentBag<Action<T>>());
        handlers.Add(handler);
    }

    /// <summary>
    /// Registra um handler assíncrono para um tipo de evento
    /// </summary>
    public void RegisterAsync<T>(Func<T, Task> handler) where T : class
    {
        var handlers = (ConcurrentBag<Func<T, Task>>)_handlers.GetOrAdd(typeof(T), _ => new ConcurrentBag<Func<T, Task>>());
        // Não implementado ainda
    }

    /// <summary>
    /// Publica um evento
    /// </summary>
    public void Publish<T>(T evt) where T : class
    {
        if (_handlers.TryGetValue(typeof(T), out var handlersObj))
        {
            switch (handlersObj)
            {
                case ConcurrentBag<Action<T>> handlers:
                    foreach (var handler in handlers)
                    {
                        try
                        {
                            handler(evt);
                        }
                        catch (Exception ex)
                        {
                            // Log de erro
                            Console.Error.WriteLine($"Erro ao processar evento: {ex.Message}");
                        }
                    }
                    break;
            }
        }
    }

    /// <summary>
    /// Publica um evento e aguarda processamento
    /// </summary>
    public async Task PublishAndWait<T>(T evt) where T : class
    {
        if (_handlers.TryGetValue(typeof(T), out var handlersObj))
        {
            switch (handlersObj)
            {
                case ConcurrentBag<Func<T, Task>> handlers:
                    var tasks = new List<Task>();
                    foreach (var handler in handlers)
                    {
                        try
                        {
                            tasks.Add(handler(evt));
                        }
                        catch (Exception ex)
                        {
                            Console.Error.WriteLine($"Erro ao processar evento: {ex.Message}");
                        }
                    }
                    await Task.WhenAll(tasks);
                    break;
            }
        }
    }

    /// <summary>
    /// Desregistra um handler
    /// </summary>
    public void Unregister<T>(Action<T> handler) where T : class
    {
        // Implementação simplificada - não remove facilmente do ConcurrentBag
    }
}

/// <summary>
/// Eventos comuns do aplicativo
/// </summary>
public class ProductAddedEvent
{
    public int ProductId { get; set; }
    public string Title { get; set; } = string.Empty;
}

public class PostScheduledEvent
{
    public int PostId { get; set; }
    public int ProductId { get; set; }
    public DateTime ScheduledAt { get; set; }
}

public class PostPublishedEvent
{
    public int PostId { get; set; }
    public string Platform { get; set; } = string.Empty;
}

public class CycleCompletedEvent
{
    public DateTime CompletedAt { get; set; }
    public int ProductsScored { get; set; }
    public int PostsScheduled { get; set; }
}