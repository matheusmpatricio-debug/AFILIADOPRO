// App/HttpService.cs - Serviço HTTP reutilizado

using System;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;

namespace AfiliadoPro.App;

/// <summary>
/// Serviço HTTP com cliente reutilizado
/// </summary>
public class HttpService : IDisposable
{
    private static readonly Lazy<HttpClient> _httpClient = new(() =>
    {
        var client = new HttpClient(new HttpClientHandler
        {
            // Configurações de segurança
            UseProxy = true,
            AutomaticDecompression = System.Net.DecompressionMethods.All
        });

        // Timeout padrão
        client.Timeout = TimeSpan.FromSeconds(30);

        // Headers padrão
        client.DefaultRequestHeaders.Add("User-Agent", "AfiliadoPro/1.0");

        return client;
    });

    public HttpClient Client => _httpClient.Value;

    public HttpService()
    {
        // Configurações adicionais se necessário
    }

    /// <summary>
    /// Executa requisição GET
    /// </summary>
    public async Task<string> GetAsync(string url, CancellationToken cancellationToken = default)
    {
        var response = await Client.GetAsync(url, cancellationToken).ConfigureAwait(false);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadAsStringAsync().ConfigureAwait(false);
    }

    /// <summary>
    /// Executa requisição POST
    /// </summary>
    public async Task<string> PostAsync(string url, StringContent content, CancellationToken cancellationToken = default)
    {
        var response = await Client.PostAsync(url, content, cancellationToken).ConfigureAwait(false);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadAsStringAsync().ConfigureAwait(false);
    }

    public void Dispose()
    {
        // Não dispor do HttpClient - é singleton
    }
}