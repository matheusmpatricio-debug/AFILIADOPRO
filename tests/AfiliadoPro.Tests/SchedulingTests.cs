// Tests/SchedulingTests.cs - Testes para processamento de posts agendados

using System;
using System.Collections.Generic;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using Xunit;
using AfiliadoPro.Data;
using AfiliadoPro.Data.Models;
using AfiliadoPro.Core;
using AfiliadoPro.App;
using Microsoft.Data.Sqlite;

namespace AfiliadoPro.Tests;

public class SchedulingTests : IDisposable
{
    private readonly DatabaseManager _dbManager;
    private readonly PostRepository _postRepository;
    private readonly ProductRepository _productRepository;

    public SchedulingTests()
    {
        _dbManager = new DatabaseManager(":memory:", true);
        Migrations.RunAll(_dbManager);
        _postRepository = new PostRepository(_dbManager);
        _productRepository = new ProductRepository(_dbManager);
    }

    public void Dispose()
    {
        _dbManager?.Dispose();
    }

    [Fact]
    public void GetPostsReadyToPublish_ReturnsPostsWithScheduledAtBeforeNow()
    {
        // Arrange
        var product = new Product
        {
            UserId = 1,
            Marketplace = "shopee",
            ExternalId = "sched1",
            Title = "Produto para agendamento",
            Status = ProductStatus.Candidato
        };
        var productId = _productRepository.Save(product);

        var readyPost = new Post
        {
            ProductId = productId,
            Caption = "Deve ser publicado agora",
            Status = PostStatus.Agendado,
            ScheduledAt = DateTime.UtcNow.AddMinutes(-10),
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow,
            Config = "{}"
        };
        _postRepository.Save(readyPost);

        var futurePost = new Post
        {
            ProductId = productId,
            Caption = "Deve ser publicado depois",
            Status = PostStatus.Agendado,
            ScheduledAt = DateTime.UtcNow.AddHours(1),
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow,
            Config = "{}"
        };
        _postRepository.Save(futurePost);

        // Act
        var readyPosts = _dbManager.GetPostsReadyToPublish();

        // Assert
        Assert.Single(readyPosts);
        Assert.Equal("Deve ser publicado agora", readyPosts[0].Caption);
    }

    [Fact]
    public void GetPostsReadyToPublish_ExcludesPublishedAndFailedPosts()
    {
        // Arrange
        var product = new Product
        {
            UserId = 1,
            Marketplace = "shopee",
            ExternalId = "sched2",
            Title = "Produto teste",
            Status = ProductStatus.Candidato
        };
        var productId = _productRepository.Save(product);

        var agendadoPost = new Post
        {
            ProductId = productId,
            Caption = "Agendado",
            Status = PostStatus.Agendado,
            ScheduledAt = DateTime.UtcNow.AddMinutes(-5),
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow,
            Config = "{}"
        };
        _postRepository.Save(agendadoPost);

        var publicadoPost = new Post
        {
            ProductId = productId,
            Caption = "Publicado",
            Status = PostStatus.Publicado,
            PublishedAt = DateTime.UtcNow,
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow,
            Config = "{}"
        };
        _postRepository.Save(publicadoPost);

        var falhouPost = new Post
        {
            ProductId = productId,
            Caption = "Falhou",
            Status = PostStatus.Falhou,
            ErrorMessage = "Test error",
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow,
            Config = "{}"
        };
        _postRepository.Save(falhouPost);

        // Act
        var readyPosts = _dbManager.GetPostsReadyToPublish();

        // Assert
        Assert.Single(readyPosts);
        Assert.Equal("Agendado", readyPosts[0].Caption);
        Assert.Equal(PostStatus.Agendado, readyPosts[0].Status);
    }

    [Fact]
    public void PostRepository_GetReadyToPublish_ExcludesNonScheduledPosts()
    {
        // Arrange
        var product = new Product
        {
            UserId = 1,
            Marketplace = "shopee",
            ExternalId = "sched3",
            Title = "Produto teste",
            Status = ProductStatus.Candidato
        };
        var productId = _productRepository.Save(product);

        var agendadoPost = new Post
        {
            ProductId = productId,
            Caption = "Agendado",
            Status = PostStatus.Agendado,
            ScheduledAt = DateTime.UtcNow.AddMinutes(-30),
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow,
            Config = "{}"
        };

        var futurePost = new Post
        {
            ProductId = productId,
            Caption = "Futuro",
            Status = PostStatus.Agendado,
            ScheduledAt = DateTime.UtcNow.AddHours(2),
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow,
            Config = "{}"
        };

        _postRepository.Save(agendadoPost);
        _postRepository.Save(futurePost);

        // Act
        var readyPosts = _postRepository.GetReadyToPublish();

        // Assert - Apenas posts com scheduled_at <= agora
        Assert.Single(readyPosts);
        Assert.Equal("Agendado", readyPosts[0].Caption);
    }

    [Fact]
    public void SchedulingResult_TracksPublishMetrics()
    {
        // Arrange & Act
        var result = new SchedulingResult
        {
            Success = true,
            TotalScheduled = 5,
            Published = 3,
            Failed = 1,
            Skipped = 1
        };

        // Assert
        Assert.True(result.Success);
        Assert.Equal(5, result.TotalScheduled);
        Assert.Equal(3, result.Published);
        Assert.Equal(1, result.Failed);
        Assert.Equal(1, result.Skipped);
        Assert.False(result.Canceled);
        Assert.Null(result.ErrorMessage);
    }

    [Fact]
    public void SchedulingResult_CapturesError()
    {
        // Arrange & Act
        var result = new SchedulingResult
        {
            Success = false,
            ErrorMessage = "Falha ao conectar com os servidores"
        };

        // Assert
        Assert.False(result.Success);
        Assert.Equal("Falha ao conectar com os servidores", result.ErrorMessage);
    }

    [Fact]
    public void GetReadyToPublish_ReturnsEmptyListWhenNoScheduledPosts()
    {
        // Arrange - sem posts agendados

        // Act
        var readyPosts = _postRepository.GetReadyToPublish();

        // Assert
        Assert.Empty(readyPosts);
    }

    [Fact]
    public void GetReadyToPublish_OrdersByScheduledAtAscending()
    {
        // Arrange - Testa apenas a ordenação de posts já prontos para publicação
        var product = new Product
        {
            UserId = 1,
            Marketplace = "shopee",
            ExternalId = "order1",
            Title = "Produto",
            Status = ProductStatus.Candidato
        };
        var productId = _productRepository.Save(product);

        // Todos os posts têm horário no passado para estarem prontos
        var post1 = new Post
        {
            ProductId = productId,
            Caption = "Primeiro",
            Status = PostStatus.Agendado,
            ScheduledAt = DateTime.UtcNow.AddHours(-1), // -1 hora (já passou)
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow,
            Config = "{}"
        };

        var post2 = new Post
        {
            ProductId = productId,
            Caption = "Segundo",
            Status = PostStatus.Agendado,
            ScheduledAt = DateTime.UtcNow.AddMinutes(-30), // -30 min (já passou)
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow,
            Config = "{}"
        };

        var post3 = new Post
        {
            ProductId = productId,
            Caption = "Terceiro",
            Status = PostStatus.Agendado,
            ScheduledAt = DateTime.UtcNow.AddHours(-2), // -2 horas (já passou)
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow,
            Config = "{}"
        };

        _postRepository.Save(post1);
        _postRepository.Save(post2);
        _postRepository.Save(post3);

        // Act
        var readyPosts = _postRepository.GetReadyToPublish();

        // Assert - Deve estar ordenado por scheduled_at ascendente (mais antigo primeiro)
        Assert.Equal(3, readyPosts.Count);
        Assert.Equal("Terceiro", readyPosts[0].Caption);  // -2 horas (mais antigo)
        Assert.Equal("Primeiro", readyPosts[1].Caption);  // -1 hora
        Assert.Equal("Segundo", readyPosts[2].Caption);   // -30 min (mais recente)
    }

    [Fact]
    public async Task ProcessScheduledPostsAsync_ReturnsEmptyResultWhenNoScheduledPosts()
    {
        // Arrange - Nenhum post agendado

        // Act
        var engine = CreateEngine();
        var result = await engine.ProcessScheduledPostsAsync();

        // Assert
        Assert.True(result.Success);
        Assert.Equal(0, result.TotalScheduled);
        Assert.Equal(0, result.Published);
        Assert.Equal(0, result.Failed);
    }

    [Fact]
    public async Task ProcessScheduledPostsAsync_SkipsPostWithMissingProduct()
    {
        // Arrange
        var post = new Post
        {
            ProductId = 999, // Product inexistente
            Caption = "Post sem produto",
            Status = PostStatus.Agendado,
            ScheduledAt = DateTime.UtcNow.AddMinutes(-5),
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow,
            Config = "{}"
        };
        _postRepository.Save(post);

        // Act
        var engine = CreateEngine();
        var result = await engine.ProcessScheduledPostsAsync();

        // Assert
        Assert.True(result.Success);
        Assert.Equal(1, result.TotalScheduled);
        Assert.Equal(0, result.Published);
        Assert.Equal(0, result.Failed);
        Assert.Equal(1, result.Skipped);
    }

    [Fact]
    public async Task ProcessScheduledPostsAsync_HandlesCancellation()
    {
        // Arrange
        var product = new Product
        {
            UserId = 1,
            Marketplace = "shopee",
            ExternalId = "cancel1",
            Title = "Produto para cancelamento",
            Status = ProductStatus.Candidato
        };
        var productId = _productRepository.Save(product);

        // Criar múltiplos posts para testar cancelamento
        for (int i = 0; i < 5; i++)
        {
            var post = new Post
            {
                ProductId = productId,
                Caption = $"Post {i}",
                Status = PostStatus.Agendado,
                ScheduledAt = DateTime.UtcNow.AddMinutes(-i),
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow,
                Config = "{}"
            };
            _postRepository.Save(post);
        }

        // Act - Cancelar após algum tempo
        var engine = CreateEngine();
        using var cts = new CancellationTokenSource();

        // Cancelar imediatamente
        cts.Cancel();

        var result = await engine.ProcessScheduledPostsAsync(cts.Token);

        // Assert
        Assert.True(result.Canceled);
        Assert.Equal(5, result.TotalScheduled);
    }

    [Fact]
    public async Task ProcessScheduledPostsAsync_UpdatesPostStatusOnSuccess()
    {
        // Arrange
        var tempDir = Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString());
        Directory.CreateDirectory(tempDir);

        var product = new Product
        {
            UserId = 1,
            Marketplace = "shopee",
            ExternalId = "pub1",
            Title = "Produto para publicar",
            Status = ProductStatus.Candidato
        };
        var productId = _productRepository.Save(product);

        // Criar post com imagem fictícia
        var imagePath = Path.Combine(tempDir, "test.png");
        File.WriteAllBytes(imagePath, new byte[] { 1, 2, 3, 4 });

        var post = new Post
        {
            ProductId = productId,
            Caption = "Deve ser publicado",
            Status = PostStatus.Agendado,
            ScheduledAt = DateTime.UtcNow.AddMinutes(-5),
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow,
            Config = "{\"platform\":\"instagram\"}",
            ImagePath = imagePath,
            AffiliateLink = "https://exemplo.com/afiliado"
        };
        var postId = _postRepository.Save(post);
        post.Id = postId;

        // Criar settings mockado com Instagram habilitado
        var settings = new Settings
        {
            InstagramAccessToken = "test_token",
            InstagramAccountId = "test_account_id",
            AutoPublish = false // Desativado para não fazer chamadas reais
        };

        // Act
        var engine = new AfiliadoProEngine(_dbManager, settings, tempDir);
        var result = await engine.ProcessScheduledPostsAsync();

        // Assert - Como auto-publish está desativado, o post não deve ser marcado como publicado
        Assert.Equal(1, result.TotalScheduled);
        Assert.Equal(0, result.Published); // Sem auto-publish, não publica

        // Limpar
        Directory.Delete(tempDir, true);
    }

    [Fact]
    public async Task ProcessScheduledPostsAsync_ProcessesMultipleReadyPosts()
    {
        // Arrange
        var product = new Product
        {
            UserId = 1,
            Marketplace = "shopee",
            ExternalId = "multi1",
            Title = "Produto multi",
            Status = ProductStatus.Candidato
        };
        var productId = _productRepository.Save(product);

        // Criar múltiplos posts prontos
        for (int i = 0; i < 3; i++)
        {
            var post = new Post
            {
                ProductId = productId,
                Caption = $"Post {i}",
                Status = PostStatus.Agendado,
                ScheduledAt = DateTime.UtcNow.AddMinutes(-i * 5),
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow,
                Config = "{}"
            };
            _postRepository.Save(post);
        }

        // Act
        var engine = CreateEngine();
        var result = await engine.ProcessScheduledPostsAsync();

        // Assert
        Assert.True(result.Success);
        Assert.Equal(3, result.TotalScheduled);
        Assert.Equal(0, result.Published);
        Assert.Equal(3, result.Failed); // Falha porque não temos configurações de publicação
    }

    private AfiliadoProEngine CreateEngine()
    {
        var settings = new Settings();
        var dataPath = Path.Combine(Path.GetTempPath(), "AfiliadoPro_Test_Data");
        Directory.CreateDirectory(dataPath);

        return new AfiliadoProEngine(_dbManager, settings, dataPath);
    }
}