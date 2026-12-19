// Core/EnumExtensions.cs - Conversões de enum para armazenamento no banco

using System;

namespace AfiliadoPro.Core;

/// <summary>
/// Extensões para conversão de enums para strings de armazenamento
/// Os valores são armazenados como texto em português em letras minúsculas
/// conforme definido no schema do banco de dados
/// </summary>
public static class EnumExtensions
{
    /// <summary>
    /// Converte ProductStatus para o valor de texto armazenado no banco
    /// </summary>
    public static string ToDatabaseString(this ProductStatus status)
    {
        return status switch
        {
            ProductStatus.Candidato => "candidato",
            ProductStatus.Ativo => "ativo",
            ProductStatus.Aprovado => "aprovado",
            ProductStatus.Publicado => "publicado",
            ProductStatus.Arquivado => "arquivado",
            ProductStatus.SemEstoque => "sem_estoque",
            ProductStatus.Removido => "removido",
            ProductStatus.PrecoAlterado => "preco_alterado",
            _ => status.ToString().ToLowerInvariant()
        };
    }

    /// <summary>
    /// Converte ProductLiveStatus para o valor de texto armazenado no banco
    /// </summary>
    public static string ToDatabaseString(this ProductLiveStatus status)
    {
        return status switch
        {
            ProductLiveStatus.Ativo => "ativo",
            ProductLiveStatus.SemEstoque => "sem_estoque",
            ProductLiveStatus.Removido => "removido",
            ProductLiveStatus.PrecoAlterado => "preco_alterado",
            _ => status.ToString().ToLowerInvariant()
        };
    }

    /// <summary>
    /// Converte PostStatus para o valor de texto armazenado no banco
    /// </summary>
    public static string ToDatabaseString(this PostStatus status)
    {
        return status switch
        {
            PostStatus.Agendado => "agendado",
            PostStatus.Publicado => "publicado",
            PostStatus.Falhou => "falhou",
            PostStatus.Cancelado => "cancelado",
            PostStatus.Excluido => "excluido",
            _ => status.ToString().ToLowerInvariant()
        };
    }

    /// <summary>
    /// Converte PostType para o valor de texto armazenado no banco
    /// </summary>
    public static string ToDatabaseString(this PostType type)
    {
        return type switch
        {
            PostType.Feed => "feed",
            PostType.Story => "story",
            _ => type.ToString().ToLowerInvariant()
        };
    }

    /// <summary>
    /// Converte PlatformType para o valor de texto armazenado no banco
    /// </summary>
    public static string ToDatabaseString(this PlatformType platform)
    {
        return platform switch
        {
            PlatformType.Instagram => "instagram",
            PlatformType.Telegram => "telegram",
            _ => platform.ToString().ToLowerInvariant()
        };
    }
}