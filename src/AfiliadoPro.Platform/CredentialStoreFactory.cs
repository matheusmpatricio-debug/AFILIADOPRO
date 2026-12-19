// Platform/CredentialStoreFactory.cs - Factory para obter o CredentialStore apropriado

using System;
using System.Runtime.InteropServices;
using AfiliadoPro.Core;

namespace AfiliadoPro.Platform;

/// <summary>
/// Factory para obter a implementação correta do ICredentialStore
/// baseado na plataforma do sistema operacional
/// </summary>
public static class CredentialStoreFactory
{
    private static readonly Lazy<ICredentialStore> _instance = new(CreateCredentialStore);

    /// <summary>
    /// Obtém a instância singleton do ICredentialStore apropriado para a plataforma atual
    /// </summary>
    public static ICredentialStore GetInstance() => _instance.Value;

    /// <summary>
    /// Cria e retorna o ICredentialStore apropriado para a plataforma atual
    /// </summary>
    private static ICredentialStore CreateCredentialStore()
    {
        if (RuntimeInformation.IsOSPlatform(OSPlatform.Windows))
        {
            return new Windows.WindowsCredentialStore();
        }
        else
        {
            return new NotSupportedCredentialStore();
        }
    }
}