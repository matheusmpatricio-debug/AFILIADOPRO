// Platform/VelopackUpdateService.cs - Implementação do serviço de atualizações usando Velopack
// Este arquivo é Windows-only devido ao uso do WindowsVelopackLocator

using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;
using System.Threading.Tasks;
using Velopack;
using Velopack.Sources;
using Velopack.Locators;
using Velopack.Logging;

namespace AfiliadoPro.Platform;

using AfiliadoPro.Core;

/// <summary>
/// Implementação do IUpdateService usando Velopack para atualizações automáticas.
/// </summary>
public class VelopackUpdateService : Core.IUpdateService, IDisposable
{
    private readonly string _appChannel;
    private readonly string _githubOwner;
    private readonly string _githubRepo;
    private UpdateManager? _updateManager;
    private Velopack.UpdateInfo? _velopackUpdateInfo;
    private SemanticVersion _currentVersion = new SemanticVersion(0, 0, 0);
    private readonly CancellationTokenSource _cancellationTokenSource = new();
    private bool _disposed;

    // Eventos expostos
    public event Action<UpdateInfo>? UpdateAvailable;
    public event Action? UpdateApplied;
    public event Action<Exception>? UpdateError;
    public event Action? UpdateCheckCompleted;

    public Version CurrentVersion => new(_currentVersion?.Major ?? 0, _currentVersion?.Minor ?? 0, _currentVersion?.Patch ?? 0);
    public string Channel => _appChannel;

    public VelopackUpdateService(
        string channel = "stable",
        string githubOwner = "matheusmpatricio-debug",
        string githubRepo = "AFILIADOPRO")
    {
        _appChannel = channel?.ToLowerInvariant() ?? "stable";
        _githubOwner = githubOwner;
        _githubRepo = githubRepo;
    }

    public async Task<bool> CheckForUpdateAsync(CancellationToken cancellationToken = default)
    {
        if (_disposed) return false;

        try
        {
            await InitializeVelopackAsync(cancellationToken).ConfigureAwait(false);

            if (_updateManager == null) return false;

            // Notar: o InitializeVelopackAsync já verifica se o app está instalado
            // Se for portátil (IsPortable == true), não há atualizações automáticas

            // Verificar se atualização está disponível
            // Nota: CheckForUpdates() é síncrono em Velopack 1.0.1
            // A API síncrona é usada com Task.Run para manter compatibilidade com interface async
            var result = await Task.Run(() => _updateManager.CheckForUpdates(), cancellationToken).ConfigureAwait(false);

            if (result != null)
            {
                _velopackUpdateInfo = result;

                // Comparar versões usando CompareTo (SemanticVersion implementa IComparable)
                if (result.TargetFullRelease != null &&
                    result.TargetFullRelease.Version.CompareTo(_currentVersion) > 0)
                {
                    UpdateAvailable?.Invoke(ConvertToUpdateInfo(result));
                    return true;
                }
            }

            return false;
        }
        catch (OperationCanceledException)
        {
            // Verificação cancelada
            return false;
        }
        catch (InvalidOperationException ex) when (ex.Message.Contains("not installed", StringComparison.OrdinalIgnoreCase))
        {
            // App não está instalado via Velopack - ignore silenciosamente
            // Isso é esperado quando rodando de pasta compactada/descompactada
            return false;
        }
        catch (Exception ex)
        {
            UpdateError?.Invoke(ex);
            return false;
        }
        finally
        {
            UpdateCheckCompleted?.Invoke();
        }
    }

    public Task<UpdateInfo?> GetPendingUpdateInfoAsync()
    {
        var info = _velopackUpdateInfo != null ? ConvertToUpdateInfo(_velopackUpdateInfo) : null;
        return Task.FromResult(info);
    }

    public async Task ApplyUpdateAsync(CancellationToken cancellationToken = default)
    {
        if (_disposed) return;

        try
        {
            if (_updateManager == null || _velopackUpdateInfo == null)
                throw new InvalidOperationException("Nenhuma atualização disponível para aplicar");

            // Baixar e instalar a atualização
            var asset = _velopackUpdateInfo.TargetFullRelease;
            if (asset == null)
                throw new InvalidOperationException("Atualização não tem release alvo");

            // Aplicar atualização e reiniciar
            _updateManager.ApplyUpdatesAndRestart(asset, new[] { "--skip-update-check" });
        }
        catch (Exception ex)
        {
            UpdateError?.Invoke(ex);
        }
    }

    public void Cancel()
    {
        _cancellationTokenSource.Cancel();
    }

    private async Task InitializeVelopackAsync(CancellationToken cancellationToken = default)
    {
        if (_updateManager != null && !_disposed) return;

        // Verificar se o app está rodando em modo portátil (não instalado)
        // Antes de tentar criar o WindowsVelopackLocator, que lança exceção para apps não instalados
        if (!RuntimeInformation.IsOSPlatform(OSPlatform.Windows))
        {
            throw new PlatformNotSupportedException(
                "VelopackUpdateService requer Windows. Linux e macOS não são suportados atualmente.");
        }

        // Verificar se está em modo portátil antes de inicializar o Velopack
        // O WindowsVelopackLocator lança InvalidOperationException se não estiver instalado
        // Podemos prevenir isso verificando se a pasta de atualizações existe
        var appDir = AppContext.BaseDirectory;
        var updatesDir = Path.Combine(appDir, "updates");

        if (!Directory.Exists(updatesDir))
        {
            // App não está instalado - não há diretório de atualizações
            // Neste caso, não tente inicializar o Velopack
            throw new InvalidOperationException("This operation can not be performed in an application that is not installed.");
        }

        // Criar diretório temporário para Velopack
        var tempDir = Path.Combine(Path.GetTempPath(), "AfiliadoPro", "updates");
        if (!Directory.Exists(tempDir))
        {
            Directory.CreateDirectory(tempDir);
        }

        // Criar process impl e logger
        var logger = NullVelopackLogger.Instance;
        var processImpl = new DefaultProcessImpl(logger);

        // Criar o locator usando o construtor correto do WindowsVelopackLocator
        var locator = new WindowsVelopackLocator(processImpl, logger);

        // Configurar o canal através do UpdateOptions
        var includePrerelease = _appChannel == "beta";
        var source = new GithubSource(
            $"https://github.com/{_githubOwner}/{_githubRepo}",
            accessToken: string.Empty,
            prerelease: includePrerelease,
            downloader: null);

        // Criar UpdateOptions - o canal é definido aqui
        var options = new UpdateOptions
        {
            AllowVersionDowngrade = false,
            ExplicitChannel = _appChannel
        };

        // Criar UpdateManager
        _updateManager = new UpdateManager(source, options, locator);

        // Obter versão atual do UpdateManager
        _currentVersion = _updateManager.CurrentVersion ?? new SemanticVersion(0, 0, 0);
    }

    /// <summary>
    /// Converte Velopack.UpdateInfo para a classe de domínio UpdateInfo
    /// </summary>
    private UpdateInfo ConvertToUpdateInfo(Velopack.UpdateInfo velopackInfo)
    {
        var asset = velopackInfo.TargetFullRelease;

        return new UpdateInfo
        {
            Version = asset?.Version?.Version ?? new Version(0, 0, 0),
            Channel = _appChannel,
            PackageUrl = $"https://github.com/{_githubOwner}/{_githubRepo}/releases",
            PackageName = asset?.FileName ?? string.Empty,
            PackageSize = asset?.Size ?? 0,
            PublishedAt = DateTime.UtcNow, // GitHub não fornece data exata no download
            ReleaseNotes = asset?.NotesMarkdown ?? string.Empty,
            DeltaSize = null // Não suportado diretamente pelo Velopack
        };
    }

    public void Dispose()
    {
        if (_disposed) return;
        _disposed = true;

        _cancellationTokenSource.Cancel();
        _cancellationTokenSource.Dispose();
    }
}