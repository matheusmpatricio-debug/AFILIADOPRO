// Platform/CredentialStorageNotSupportedException.cs

namespace AfiliadoPro.Platform;

/// <summary>
/// Exceção lançada quando tentativa de usar Credential Store em plataforma não suportada
/// </summary>
public class CredentialStorageNotSupportedException : NotSupportedException
{
    public CredentialStorageNotSupportedException()
        : base("Credential storage is not yet implemented for this platform. Currently, only Windows (via Credential Manager) is supported.")
    {
    }

    public CredentialStorageNotSupportedException(string message) : base(message) { }
}