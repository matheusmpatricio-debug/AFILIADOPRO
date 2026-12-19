// Core/ICredentialStore.cs - Interface de armazenamento de credenciais
// MIGRADO DE Platform para quebrar ciclo de dependência

namespace AfiliadoPro.Core;

/// <summary>
/// Interface para armazenamento seguro de credenciais
/// Implementação usa o Credential Store do sistema operacional
/// </summary>
public interface ICredentialStore
{
    /// <summary>
    /// Salva um token/credencial de forma segura
    /// </summary>
    /// <param name="key">Identificador único da credencial</param>
    /// <param name="token">Valor da credencial a ser armazenado</param>
    /// <returns>True se salvo com sucesso</returns>
    bool SaveToken(string key, string token);

    /// <summary>
    /// Recupera um token/credencial armazenada
    /// </summary>
    /// <param name="key">Identificador da credencial</param>
    /// <returns>Valor da credencial ou null se não existir</returns>
    string? GetToken(string key);

    /// <summary>
    /// Verifica se uma credencial existe
    /// </summary>
    /// <param name="key">Identificador da credencial</param>
    /// <returns>True se existir</returns>
    bool HasToken(string key);

    /// <summary>
    /// Remove uma credencial
    /// </summary>
    /// <param name="key">Identificador da credencial</param>
    /// <returns>True se removido com sucesso</returns>
    bool DeleteToken(string key);
}