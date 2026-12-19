// Core/IUpdateService.cs - Interface para serviço de atualizações
// Baseado no conceito de Velopack, mas abstraído para o núcleo

using System;
using System.Threading;
using System.Threading.Tasks;

namespace AfiliadoPro.Core;

/// <summary>
/// Interface para serviço de atualizações automáticas.
/// Implementação específica para cada plataforma em AfiliadoPro.Platform.
/// </summary>
public interface IUpdateService : IDisposable
{
    /// <summary>
    /// Versão atual do aplicativo
    /// </summary>
    Version CurrentVersion { get; }

    /// <summary>
    /// Canal atual (stable ou beta)
    /// </summary>
    string Channel { get; }

    /// <summary>
    /// Verifica se há atualização disponível em background.
    /// Não bloqueia a UI, executa de forma assíncrona.
    /// </summary>
    /// <param name="cancellationToken">Token de cancelamento</param>
    /// <returns>True se houver atualização disponível</returns>
    Task<bool> CheckForUpdateAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Obtém informações sobre a atualização disponível (sem baixar)
    /// </summary>
    /// <returns>Informações da atualização ou null se não houver</returns>
    Task<UpdateInfo?> GetPendingUpdateInfoAsync();

    /// <summary>
    /// Inicia o processo de atualização.
    /// O app será reiniciado automaticamente após a instalação.
    /// </summary>
    /// <param name="cancellationToken">Token de cancelamento</param>
    /// <returns>Task que completa quando a atualização for concluída</returns>
    Task ApplyUpdateAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Cancela qualquer verificação ou atualização em andamento
    /// </summary>
    void Cancel();

    /// <summary>
    /// Evento disparado quando uma atualização é encontrada
    /// Execute na thread da UI
    /// </summary>
    event Action<UpdateInfo>? UpdateAvailable;

    /// <summary>
    /// Evento disparado quando a atualização é aplicada com sucesso
    /// </summary>
    event Action? UpdateApplied;

    /// <summary>
    /// Evento disparado em caso de erro durante a verificação ou atualização
    /// </summary>
    event Action<Exception>? UpdateError;

    /// <summary>
    /// Evento disparado quando a verificação é concluída (sem atualização ou com erro)
    /// </summary>
    event Action? UpdateCheckCompleted;
}

/// <summary>
/// Informações sobre uma atualização disponível
/// </summary>
public class UpdateInfo
{
    /// <summary>
    /// Versão da nova release
    /// </summary>
    public Version Version { get; init; } = default!;

    /// <summary>
    /// Canal da versão (stable ou beta)
    /// </summary>
    public string Channel { get; init; } = string.Empty;

    /// <summary>
    /// URL do pacote de download
    /// </summary>
    public string PackageUrl { get; init; } = string.Empty;

    /// <summary>
    /// Nome do arquivo do pacote
    /// </summary>
    public string PackageName { get; init; } = string.Empty;

    /// <summary>
    /// Tamanho do pacote em bytes
    /// </summary>
    public long PackageSize { get; init; }

    /// <summary>
    /// Data/hora da release
    /// </summary>
    public DateTime PublishedAt { get; init; }

    /// <summary>
    /// Notas de lançamento (release notes)
    /// </summary>
    public string? ReleaseNotes { get; init; }

    /// <summary>
    /// Diferença de tamanho entre versões atuais e anteriores
    /// </summary>
    public long? DeltaSize { get; init; }
}