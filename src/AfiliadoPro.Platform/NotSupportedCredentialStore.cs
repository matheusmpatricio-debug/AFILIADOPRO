// Platform/NotSupportedCredentialStore.cs - Implementação stub para plataformas não suportadas

namespace AfiliadoPro.Platform;

/// <summary>
/// Implementação stub do ICredentialStore para Linux/macOS
/// Lança CredentialStorageNotSupportedException com mensagem clara até que seja implementado
/// </summary>
public class NotSupportedCredentialStore : global::AfiliadoPro.Core.ICredentialStore
{
    public bool SaveToken(string key, string token)
    {
        throw new CredentialStorageNotSupportedException();
    }

    public string? GetToken(string key)
    {
        throw new CredentialStorageNotSupportedException();
    }

    public bool HasToken(string key)
    {
        throw new CredentialStorageNotSupportedException();
    }

    public bool DeleteToken(string key)
    {
        throw new CredentialStorageNotSupportedException();
    }
}