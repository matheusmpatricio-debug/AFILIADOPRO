// Core/Models.cs - Modelos de domínio
// Movidos de AfiliadoPro.Data.Models para quebrar ciclo de dependência

using System;
using System.Collections.Generic;

namespace AfiliadoPro.Core;

/// <summary>
/// Configurações do usuário
///
/// IMPORTANTE: Campos sensíveis (tokens, secrets) NÃO são armazenados aqui.
/// Eles devem ser armazenados no Credential Store (Windows Credential Manager).
/// </summary>
public class Settings
{
    /// <summary>
    /// ID único (sempre 1)
    /// </summary>
    public int Id { get; set; } = 1;

    /// <summary>
    /// ID do usuário (para multi-usuário futuro)
    /// </summary>
    public int UserId { get; set; } = 1;

    // ==================== Shopee API ====================

    /// <summary>
    /// App ID da Shopee (não é sensível)
    /// </summary>
    public string? ShopeeAppId { get; set; }

    /// <summary>
    /// Shop ID da Shopee (não é sensível)
    /// </summary>
    public long? ShopeeShopId { get; set; }

    /// <summary>
    /// Categoria alvo (para filtros)
    /// </summary>
    public List<string>? TargetCategories { get; set; }

    // ==================== Instagram ====================

    /// <summary>
    /// User ID do Instagram Business (não é sensível)
    /// </summary>
    public string? InstagramUserId { get; set; }

    /// <summary>
    /// Account ID do Instagram (para Graph API, não é sensível)
    /// </summary>
    public string? InstagramAccountId { get; set; }

    /// <summary>
    /// Versão da API do Instagram
    /// </summary>
    public int InstagramApiVersion { get; set; } = 2024;

    // ==================== Telegram ====================

    /// <summary>
    /// Chat ID do canal (TelegramChannelId)
    /// </summary>
    public string? TelegramChannelId { get; set; }

    /// <summary>
    /// Chat ID do canal (alias)
    /// </summary>
    public string? TelegramChatId => TelegramChannelId;

    // ==================== Ciclo de Publicação ====================

    /// <summary>
    /// Intervalo do ciclo de publicação em minutos
    /// </summary>
    public int CycleIntervalMinutes { get; set; } = 60;

    /// <summary>
    /// Hora de início do ciclo (HH:mm)
    /// </summary>
    public string? CycleStartTime { get; set; } = "09:00";

    /// <summary>
    /// Hora de término do ciclo (HH:mm)
    /// </summary>
    public string? CycleEndTime { get; set; } = "21:00";

    /// <summary>
    /// Máximo de posts por dia
    /// </summary>
    public int MaxPostsPerDay { get; set; } = 5;

    /// <summary>
    /// Posts de feed por dia (limite Instagram)
    /// </summary>
    public int MaxFeedPostsPerDay { get; set; } = 6;

    /// <summary>
    /// Posts de story por dia (limite Instagram)
    /// </summary>
    public int MaxStoryPostsPerDay { get; set; } = 10;

    // ==================== Scoring ====================

    /// <summary>
    /// Pesos para cálculo de score
    /// </summary>
    public ScoringConfig? ScoringConfig { get; set; }

    /// <summary>
    /// Filtros de produtos
    /// </summary>
    public FilterConfig? FilterConfig { get; set; }

    // ==================== Serviço de Background ====================

    /// <summary>
    /// Intervalo do serviço de processamento de posts agendados em segundos
    /// </summary>
    public int ScheduledPostsIntervalSeconds { get; set; } = 60;

    // ==================== Atualizações ====================

    /// <summary>
    /// Canal de atualização (stable ou beta)
    /// </summary>
    public string UpdateChannel { get; set; } = "stable";

    // ==================== Características da Interface ====================

    /// <summary>
    /// Ativar publicação automática
    /// </summary>
    public bool AutoPublish { get; set; } = true;

    /// <summary>
    /// Incluir descontos na legenda
    /// </summary>
    public bool ShowDiscounts { get; set; } = true;

    /// <summary>
    /// Usar mensagens personalizadas
    /// </summary>
    public bool UseCustomMessages { get; set; } = false;

    /// <summary>
    /// Usar descrições personalizadas para Telegram
    /// </summary>
    public bool UseTelegramDescriptions { get; set; } = false;

    // ==================== Backup ====================

    /// <summary>
    /// Frequência de backup automático em minutos
    /// 0 = desativado
    /// </summary>
    public int AutoBackupMinutes { get; set; } = 15;

    /// <summary>
    /// Número máximo de backups a manter
    /// </summary>
    public int MaxBackups { get; set; } = 20;

    // ==================== Diretórios ====================

    /// <summary>
    /// Diretório para downloads de imagens
    /// </summary>
    public string? ImagesDownloadDir { get; set; }

    /// <summary>
    /// Diretório para logs
    /// </summary>
    public string? LogsDir { get; set; }

    // ==================== Timestamps ====================

    /// <summary>
    /// Data de criação
    /// </summary>
    public DateTime CreatedAt { get; set; } = DateTime.Now;

    /// <summary>
    /// Data da última atualização
    /// </summary>
    public DateTime UpdatedAt { get; set; } = DateTime.Now;
}

/// <summary>
/// Configurações de scoring de produtos
/// </summary>
public class ScoringConfig
{
    /// <summary>
    /// Peso do rating (0-100)
    /// </summary>
    public double RatingWeight { get; set; } = 30.0;

    /// <summary>
    /// Peso das avaliações (0-100)
    /// </summary>
    public double ReviewsCountWeight { get; set; } = 20.0;

    /// <summary>
    /// Peso das vendas (0-100)
    /// </summary>
    public double SalesCountWeight { get; set; } = 25.0;

    /// <summary>
    /// Peso do desconto (0-100)
    /// </summary>
    public double DiscountWeight { get; set; } = 15.0;

    /// <summary>
    /// Peso da reputação do vendedor (0-100)
    /// </summary>
    public double SellerReputationWeight { get; set; } = 10.0;

    /// <summary>
    /// Threshold mínimo para aprovação
    /// </summary>
    public double ApprovalThreshold { get; set; } = 70.0;
}

/// <summary>
/// Configurações de filtragem de produtos
/// </summary>
public class FilterConfig
{
    /// <summary>
    /// Rating mínimo (0-5)
    /// </summary>
    public double? MinRating { get; set; } = 4.0;

    /// <summary>
    /// Preço máximo
    /// </summary>
    public decimal? MaxPrice { get; set; }

    /// <summary>
    /// Percentual de desconto mínimo
    /// </summary>
    public double? MinDiscount { get; set; } = 10.0;

    /// <summary>
    /// Vendas mínimas
    /// </summary>
    public int? MinSales { get; set; }

    /// <summary>
    /// Excluir produtos sem estoque
    /// </summary>
    public bool ExcludeOutOfStock { get; set; } = true;

    /// <summary>
    /// Frete grátis obrigatório
    /// </summary>
    public bool RequireFreeShipping { get; set; } = false;

    /// <summary>
    /// Vendedores excluídos (IDs)
    /// </summary>
    public List<long>? ExcludedSellers { get; set; }

    /// <summary>
    /// Máximo de produtos por ciclo de publicação
    /// </summary>
    public int? MaxProductsPerCycle { get; set; } = 20;

    /// <summary>
    /// Máximo de posts por dia (alias para MaxProductsPerCycle)
    /// </summary>
    public int? MaxPostsPerDay => MaxProductsPerCycle;
}

/// <summary>
/// Resultado do scoring
/// </summary>
public class ScoringResult
{
    /// <summary>
    /// Produto avaliado
    /// </summary>
    public int ProductId { get; set; }

    /// <summary>
    /// Score total (0-100)
    /// </summary>
    public double Score { get; set; }

    /// <summary>
    /// Componentes do score
    /// </summary>
    public Dictionary<string, double> Components { get; set; } = new();

    /// <summary>
    /// Aprovado ou não
    /// </summary>
    public bool IsApproved { get; set; }

    /// <summary>
    /// Motivo da rejeição (se não aprovado)
    /// </summary>
    public string? RejectionReason { get; set; }
}

// ==================== Enums ====================

/// <summary>
/// Status do produto no sistema
/// Candidato é o status inicial (não aprovado ainda)
/// </summary>
public enum ProductStatus
{
    Candidato = 0, // Ainda não aprovado
    Ativo = 1,     // Ativo e em ciclo de publicação
    Aprovado,    // Passou no scoring e filtros
    Publicado,   // Link já publicado
    Arquivado,   // Removido do ciclo de publicação
    SemEstoque,  // Fora de estoque
    Removido,    // Produto removido do marketplace
    PrecoAlterado // Preço mudou desde o último post
}

/// <summary>
/// Status de vida do produto (monitoramento)
/// </summary>
public enum ProductLiveStatus
{
    Ativo,
    SemEstoque,
    Removido,
    PrecoAlterado
}

/// <summary>
/// Status do post no sistema
/// </summary>
public enum PostStatus
{
    Agendado,    // Ainda não publicado, mas agendado
    Publicado,   // Publicado com sucesso
    Falhou,      // Falha na publicação
    Cancelado,   // Cancelado pelo usuário
    Excluido     // Removido
}

/// <summary>
/// Tipo de publicação
/// </summary>
public enum PostType
{
    Feed,        // Post do feed
    Story        // Story do Instagram
}

/// <summary>
/// Plataforma de publicação
/// </summary>
public enum PlatformType
{
    Instagram,
    Telegram
}

// ==================== Models ====================

/// <summary>
/// Produto do marketplace
/// </summary>
public class Product
{
    /// <summary>
    /// ID único no banco
    /// </summary>
    public int Id { get; set; }

    /// <summary>
    /// ID do usuário (para multi-usuário futuro)
    /// </summary>
    public int UserId { get; set; } = 1;

    /// <summary>
    /// Marketplace (SHOPEE, ML)
    /// </summary>
    public string Marketplace { get; set; } = string.Empty;

    /// <summary>
    /// ID externo do marketplace (formato: "12345_67890" para Shopee)
    /// </summary>
    public string ExternalId { get; set; } = string.Empty;

    /// <summary>
    /// Título do produto
    /// </summary>
    public string Title { get; set; } = string.Empty;

    /// <summary>
    /// Categoria do produto
    /// </summary>
    public string? Category { get; set; }

    /// <summary>
    /// Preço atual
    /// </summary>
    public decimal? Price { get; set; }

    /// <summary>
    /// Preço original (antes do desconto)
    /// </summary>
    public decimal? OriginalPrice { get; set; }

    /// <summary>
    /// Percentual de desconto calculado
    /// </summary>
    public decimal? DiscountPct { get; set; }

    /// <summary>
    /// Rating de 0 a 5
    /// </summary>
    public decimal? Rating { get; set; }

    /// <summary>
    /// Número de avaliações
    /// </summary>
    public int? ReviewsCount { get; set; }

    /// <summary>
    /// Número de vendas
    /// </summary>
    public int? SalesCount { get; set; }

    /// <summary>
    /// Nome do vendedor
    /// </summary>
    public string? SellerName { get; set; }

    /// <summary>
    /// Reputação do vendedor (Gold, Silver, Platinum, etc.)
    /// </summary>
    public string? SellerReputation { get; set; }

    /// <summary>
    /// 1 se frete grátis, 0 caso contrário
    /// </summary>
    public int FreeShipping { get; set; } = 0;

    /// <summary>
    /// URL da imagem do produto
    /// </summary>
    public string? ImageUrl { get; set; }

    /// <summary>
    /// URL do produto no marketplace
    /// </summary>
    public string? ProductUrl { get; set; }

    /// <summary>
    /// Link de afiliado oficial
    /// </summary>
    public string? AffiliateUrl { get; set; }

    /// <summary>
    /// Código curto único (hash do external_id)
    /// </summary>
    public string? ShortCode { get; set; }

    /// <summary>
    /// Score de 0 a 100 calculado pelo algoritmo
    /// </summary>
    public decimal? ScoreCalculated { get; set; }

    /// <summary>
    /// Status atual do produto
    /// </summary>
    public ProductStatus Status { get; set; } = ProductStatus.Candidato;

    /// <summary>
    /// Status de vida (monitoramento)
    /// </summary>
    public ProductLiveStatus LiveStatus { get; set; } = ProductLiveStatus.Ativo;

    /// <summary>
    /// Data de criação no banco
    /// </summary>
    public DateTime CreatedAt { get; set; } = DateTime.Now;

    /// <summary>
    /// Data da última atualização
    /// </summary>
    public DateTime UpdatedAt { get; set; } = DateTime.Now;

    /// <summary>
    /// Texto de resposta para comentários
    /// </summary>
    public string? CommentResponse { get; set; }

    /// <summary>
    /// Mensagem personalizada para o cliente
    /// </summary>
    public string? ClientMessage { get; set; }

    /// <summary>
    /// Descrição para Telegram
    /// </summary>
    public string? TelegramDescription { get; set; }

    /// <summary>
    /// Plataformas ativas (JSON)
    /// </summary>
    public string? Platforms { get; set; } = "{}";

    /// <summary>
    /// Ficha técnica do produto (specifications)
    /// </summary>
    public Dictionary<string, object>? Spec { get; set; }

    /// <summary>
    /// Número de parcelas (para exibir parcelamento)
    /// </summary>
    public int? Installments { get; set; }

    /// <summary>
    /// Valor da parcela
    /// </summary>
    public decimal? InstallmentValue { get; set; }

    /// <summary>
    /// Caminho local da imagem baixada
    /// </summary>
    public string? ImagePath { get; set; }

    /// <summary>
    /// Indica se o produto foi revisado/manualmente
    /// </summary>
    public bool IsReviewed { get; set; } = false;

    /// <summary>
    /// Data da última verificação de estoque
    /// </summary>
    public DateTime? LastStockCheck { get; set; }

    /// <summary>
    /// Número de tentativas de busca/revisão
    /// </summary>
    public int RetryCount { get; set; } = 0;

    /// <summary>
    /// Notas anotadas pelo usuário
    /// </summary>
    public string? Notes { get; set; }

    /// <summary>
    /// Preço formatado para exibição
    /// </summary>
    public string FormattedPrice => Price.HasValue ? Price.Value.ToString("C", System.Globalization.CultureInfo.CurrentCulture) : "R$ 0,00";

    /// <summary>
    /// Título abreviado para exibição em cards
    /// </summary>
    public string ShortTitle => Title.Length > 50 ? Title[..50] + "..." : Title;

    /// <summary>
    /// URLs separadas por plataforma (JSON)
    /// </summary>
    public string? PlatformUrls { get; set; }
}

/// <summary>
/// Representa uma publicação agendada ou publicada
/// </summary>
public class Post
{
    /// <summary>
    /// ID único no banco
    /// </summary>
    public int Id { get; set; }

    /// <summary>
    /// ID do produto associado
    /// </summary>
    public int ProductId { get; set; }

    /// <summary>
    /// Produto relacionado (navegação)
    /// </summary>
    public Product? Product { get; set; }

    /// <summary>
    /// Tipo de publicação (Feed, Story)
    /// </summary>
    public PostType Type { get; set; }

    /// <summary>
    /// Plataforma (Instagram, Telegram)
    /// </summary>
    public PlatformType Platform { get; set; }

    /// <summary>
    /// Legenda/caption gerada
    /// </summary>
    public string Caption { get; set; } = string.Empty;

    /// <summary>
    /// Data/hora agendada para publicação
    /// </summary>
    public DateTime? ScheduledAt { get; set; }

    /// <summary>
    /// Data/hora real de publicação
    /// </summary>
    public DateTime? PublishedAt { get; set; }

    /// <summary>
    /// ID externo no marketplace da publicação
    /// Exemplo: Instagram Media ID, Telegram message ID
    /// </summary>
    public string? ExternalPostId { get; set; }

    /// <summary>
    /// Status atual do post
    /// </summary>
    public PostStatus Status { get; set; } = PostStatus.Agendado;

    /// <summary>
    /// Mensagem de erro (se falhou)
    /// </summary>
    public string? ErrorMessage { get; set; }

    /// <summary>
    /// Número de tentativas de publicação
    /// </summary>
    public int RetryCount { get; set; } = 0;

    /// <summary>
    /// Índice de tentativa atual (para reprocessamento)
    /// </summary>
    public int Attempt { get; set; } = 1;

    /// <summary>
    /// Caminho local da imagem utilizada
    /// </summary>
    public string? ImagePath { get; set; }

    /// <summary>
    /// Link do afiliado usado na publicação
    /// </summary>
    public string? AffiliateLink { get; set; }

    /// <summary>
    /// Configurações específicas para este post (JSON)
    /// </summary>
    public string? Config { get; set; }

    /// <summary>
    /// Data de criação no sistema
    /// </summary>
    public DateTime CreatedAt { get; set; } = DateTime.Now;

    /// <summary>
    /// Data da última atualização
    /// </summary>
    public DateTime UpdatedAt { get; set; } = DateTime.Now;

    /// <summary>
    /// Tags personalizadas para filtros
    /// </summary>
    public List<string>? Tags { get; set; }

    /// <summary>
    /// URL do preview da publicação
    /// </summary>
    public string? PreviewUrl { get; set; }

    /// <summary>
    /// Métricas de engajamento (após publicação)
    /// </summary>
    public int LikeCount { get; set; } = 0;
    public int CommentCount { get; set; } = 0;
    public int ShareCount { get; set; } = 0;

    /// <summary>
    /// Título do produto (propriedade de navegação)
    /// </summary>
    public string ProductTitle => Product?.Title ?? string.Empty;

    /// <summary>
    /// Indica se o post foi aprovado pelo scoring
    /// </summary>
    public bool IsApproved { get; set; } = false;

    /// <summary>
    /// Indica se o post foi filtrado por critérios
    /// </summary>
    public bool IsFiltered { get; set; } = false;
}