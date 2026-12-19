# Estado da Fase 1 - AfiliadoPro Desktop

**Data:** 17 de dezembro de 2026

## Resumo

Fase 1 concluída: Auditoria do legado, estrutura do repositório, protótipo técnico e funções do núcleo implementadas.

## Estado Atual

### Core (AfiliadoPro.Core)
- ✅ Modelos de domínio: `Product`, `Post`, `Settings`, `Settings`
- ✅ `LoadedSettings` - separa credenciais dos Settings
- ✅ `Copywriter` - geração de legendas
- ✅ `ProductScorer` - scoring de produtos
- ✅ `SchedulingResult` - resultado de agendamento
- ✅ Interface `IUpdateService` (placeholder)
- ✅ `ICredentialStore` - abstração para armazenamento de credenciais

### Data (AfiliadoPro.Data) - **COMPLETADO**
- ✅ `DatabaseManager` - gerenciamento de conexões SQLite
- ✅ `DbInitializer` - inicialização do banco
- ✅ `BackupService` - backup automático usando API nativa SQLite
- ✅ `ImportExportService` - exportação/importação via ZIP
- ✅ Migrações V001-V006 versionadas
- ✅ **CORREÇÃO DE SEGURANÇA:** V001 NÃO cria colunas sensíveis (`shopee_secret`, `instagram_access_token`, `telegram_bot_token`)
- ✅ V006 limpa credenciais legados de bancos antigos
- ✅ `SettingsRepository` - repositório de configurações
- ✅ `PostRepository` - repositório de posts
- ✅ `ProductRepository` - repositório de produtos
- ✅ `CredentialsMigrationService` - migração de credenciais
- ✅ `DeduplicationService` - previne publicações duplicadas
- ✅ `Logger` - logging estruturado

### Platform (AfiliadoPro.Platform)
- ✅ `CredentialStore` - implementação para Windows Credential Manager
- ✅ `AppHost` - inicialização da aplicação
- ⏳ Implementação para Linux/macOS (stubs com `NotSupportedException`)

### Integrations (AfiliadoPro.Integrations)
- ✅ `ShopeeApiClient` - integração com API da Shopee
- ✅ `InstagramPublisher` - publicação no Instagram
- ✅ `TelegramPublisher` - publicação no Telegram

### App (AfiliadoPro.App)
- ✅ `MainWindow` - janela principal
- ✅ `AfiliadoProEngine` - motor principal
- ✅ `BackgroundService` - processamento em background
- ✅ `EventBus` - comunicação entre componentes
- ✅ `HttpService` - chamadas HTTP

### Testes (AfiliadoPro.Tests)
- ✅ 81 testes passando
- ✅ Testes de segurança que verificam:
  - V001 não cria colunas sensíveis
  - V006 limpa credenciais legados
  - Credenciais NÃO vazam em exports
- ✅ Testes de performance
- ✅ Testes de deduplicação
- ✅ Testes de agendamento

## Correções de Segurança Aplicadas

### Problema Encontrado
Na fase anterior, migrações V001-V006 estavam tentando manipular colunas sensíveis (`shopee_secret`, `instagram_access_token`, `telegram_bot_token`) que **não devem existir** no SQLite conforme regras de segurança.

### Solução Aplicada
1. **V001**: Removidas colunas sensíveis do schema - elas nunca deveriam existir no SQLite. Credenciais vão para o Credential Store.

2. **V006**: Modificado para detectar dinamicamente se as colunas existem antes de tentar atualizá-las, evitando erros em bancos novos.

3. **ExecuteMigrationSafely**: Adicionado tratamento para erro "no such column".

## Tarefas Restantes para Fase 2

### Obligatórias (antes de publicar)
- [ ] Implementar Velopack: instalação e atualização automática
- [ ] Criar interface `IUpdateService` no Core
- [ ] Implementar WindowsUpdater no Platform
- [ ] Criar scripts de build (`tools/build.ps1`)
- [ ] Criar `docs/assinatura.md` para assinatura digital
- [ ] Verificar e atualizar versões de dependências (SQLitePCLRaw vulnerável)

### Opcionais
- [ ] CI/CD workflows para GitHub Actions
- [ ] Configurar canais Beta/Stable

## Dependências com Alertas de Segurança

| Pacote | Versão | Risco | Ação |
|--------|--------|-------|------|
| SQLitePCLRaw.lib.e_sqlite3 | 2.1.11 | Alto (GHSA-2m69-gcr7-jv3q) | Verificar atualização para 2.1.12+ |
| Tmds.DBus.Protocol | 0.16.0 | Alto (GHSA-xrw6-gwf8-vvr9) | Verificar atualização |

## Decisões Arquiteturais Importantes

1. **Credenciais no Credential Store, não no SQLite**
   - Windows: Credential Manager via DPAPI
   - Linux/macOS: stubs com NotSupportedException (até implementados)

2. **Migrações versionadas**
   - NUNCA usar DROP TABLE
   - Backup automático antes de qualquer migração

3. **SQL sempre parametrizado**
   - Nenhuma concatenação de strings em queries

4. **Velopack para updates**
   - Dois canais: stable e beta
   - Dados separados por canal
   - Backup antes de atualização

## Próximos Passos

1. Fixar .NET 11.0 → 10.0 no projeto de testes ✅
2. Implementar Velopack
3. Criar scripts de build
4. Testar em VM Windows limpa