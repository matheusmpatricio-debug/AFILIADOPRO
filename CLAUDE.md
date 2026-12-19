# CLAUDE.md: AfiliadoPro Desktop

Regras permanentes do projeto. Leia antes de qualquer tarefa. Se uma instrução do usuário conflitar com algo aqui, avise antes de executar.

Repositório: https://github.com/matheusmpatricio-debug/AFILIADOPRO.git (**público**)

## O que é o projeto

Aplicativo desktop **local-first**, leve e de **código aberto**, para gerenciar operações de afiliados: produtos, publicações, comentários, mensagens, agendamentos e relatórios. Integra com Shopee, Instagram e Telegram. Tudo roda e fica armazenado no computador do usuário.

Migração de um site em Python (web, login, SQLite) para aplicativo desktop. O projeto antigo é **somente referência** e nunca deve ser alterado por você.

## Decisões fechadas (não reabrir sem justificativa técnica forte)

- **Stack:** C# + .NET 10 (LTS) + Avalonia UI + SQLite via `Microsoft.Data.Sqlite` (SQL direto, sem ORM pesado).
- **Testes:** xUnit.
- **Publicação:** self-contained, x64, em modo pasta (não single-file).
- **Instalador e atualização:** **Velopack** (instalador + atualização automática). O Inno Setup **não** é usado.
- **Distribuição:** GitHub Releases do repositório, via `GithubSource` do Velopack.
- **Interface:** Avalonia nativo. Sem WebView, sem HTML/JS na UI.
- **Plataforma:** Windows 10 22H2 e Windows 11 x64 primeiro. Linux e macOS são futuros: o núcleo não pode depender de APIs exclusivas do Windows.
- **Banco:** um único `afiliadopro.db`. Tabelas separadas por funcionalidade, repositórios separados no código. **Nunca** um banco por módulo.
- **Sem servidor:** sem backend, login, cadastro, hospedagem, HTTPS próprio ou Docker.
- **Sem IA:** nenhuma integração com IA ou agentes, nem adaptadores, interfaces ou ganchos "para o futuro".

## Hardware alvo

- 4 GB de RAM, CPU x64 antiga, Windows 10/11.
- Não exigir AVX2 nem instruções modernas de CPU.
- Não exigir .NET instalado na máquina do usuário.

### Metas de desempenho (metas de engenharia, medir sempre; não afirmar como resultado sem medir)

| Métrica | Meta |
|---|---|
| RAM ocioso | ≤ 150 MB |
| RAM em uso normal | ≤ 250 MB |
| CPU em repouso | ~0% (sem polling desnecessário) |
| Inicialização (SSD) | ≤ 3 s |
| Inicialização (HDD) | ≤ 6 s (secundária) |
| Instalador | ≤ 150 MB |
| Instalado (sem dados) | ≤ 300 MB |

Se estourar uma meta, investigue (trimming, ReadyToRun, módulos carregados, compressão) antes de aceitar. Reavalie as metas sempre que adicionar dependência relevante (inclusive o Velopack).

## Estrutura da solução

```
src/
  AfiliadoPro.Core/          regras de negócio, modelos, interfaces (inclui IUpdateService)
  AfiliadoPro.Data/          SQLite, migrações, repositórios, backup
  AfiliadoPro.Integrations/  Shopee, Instagram, Telegram
  AfiliadoPro.Platform/      pastas, cofre de credenciais, bandeja, autostart, implementação do atualizador (por SO)
  AfiliadoPro.App/           UI Avalonia
tests/
tools/                       scripts de build e empacotamento
docs/
```

Mantenha simples. Sem camadas artificiais, sem abstrações sem uso real. Diferenças entre sistemas operacionais ficam **somente** em `Platform`. O núcleo e os testes **não** dependem diretamente do Velopack: ele fica atrás de `IUpdateService`.

## Dados do usuário

Nunca dentro da pasta de instalação e **nunca dentro da pasta gerenciada pelo Velopack**. A pasta de dados e a pasta do Velopack são **irmãs, jamais aninhadas**, com nomes que não colidem (o nome definitivo é definido na Fase 2 e centralizado em `Platform`). Estrutura lógica da pasta de dados:

```
database\   afiliadopro.db
backups\    automatic\  recovery\
config\
logs\
media\
```

- Atualizar, reinstalar ou desinstalar o programa **nunca** apaga esses dados. Se algum dia existir opção de apagar dados ao desinstalar, ela exige confirmação explícita.
- O caminho é resolvido em um único lugar (`Platform`). Há teste automatizado garantindo que a pasta de dados não fica dentro da pasta gerenciada pelo Velopack.

## Banco de dados (prioridade máxima: confiabilidade)

- `journal_mode=WAL`, `synchronous=FULL`, `foreign_keys=ON`, `busy_timeout` configurado.
- Transações em toda operação crítica.
- **Ponto único de escrita** centralizado. Módulos não disputam gravação.
- Migrações versionadas e numeradas. **Proibido `DROP TABLE`** em migração.
- Backup obrigatório antes de qualquer migração.
- `PRAGMA integrity_check` periódico e após restauração.
- Consultas **sempre parametrizadas**. Nunca concatenar entrada em SQL.
- Nenhuma configuração elimina o risco de corrupção. O objetivo é minimizar o risco e garantir caminho de recuperação.

## Backup, exportação e importação

**Backup automático**
- Usar a **API de backup nativa do SQLite**. Nunca copiar o `.db` ativo.
- Gatilhos: após operações importantes, a cada 15 min se houver alterações, ao encerrar, antes de migração, antes de restauração, **antes de aplicar uma atualização do aplicativo**.
- Retenção configurável (padrão: 20 cópias).
- Destino padrão: pasta local. Destino adicional opcional (pasta, disco ou pendrive) escolhido no assistente inicial.
- Destino externo ausente: continuar com backup local, sem falhar.
- Verificar espaço livre antes de gravar. Validar cada cópia.

**Exportação (ZIP)**
- Conteúdo: `database/`, `media/`, `configuration/preferences.json`, `manifest.json`.
- `manifest.json`: versão do app, versão do esquema, data, lista de arquivos com **SHA-256**.
- **Nenhuma credencial entra no ZIP.** Isso é coberto por teste automatizado que falha se algum segredo aparecer.

**Importação**
1. Validar ZIP, hashes e versão.
2. Mostrar resumo ao usuário.
3. Backup do estado atual.
4. Restaurar em área temporária.
5. `integrity_check` e migrações.
6. Substituir os dados atuais somente se tudo passar.
7. Pedir ao usuário que recadastre as credenciais.

## Atualizações, canais e releases

**Princípios**
- **Commit não é Release.** O app verifica **somente** as Releases publicadas no GitHub, nunca commits.
- Versionamento **SemVer** (ex.: `0.9.0-beta.1`, `1.0.0`).
- Dois canais, mesmo código: `stable` (padrão, público) e `beta` (testes).
- **Beta e Stable nunca compartilham banco, backups ou configurações.** Cada canal usa diretório de dados próprio. O canal é definido no build/instalação; o usuário comum não migra para Beta por acidente. Se optar por Beta, o app avisa que é versão de testes com dados separados.
- Fluxo de promoção: testar a versão no canal Beta (PC separado ou VM Windows limpa) e só então publicar a versão aprovada no Stable.

**Comportamento do atualizador**
- A verificação roda em **segundo plano**, depois que a janela estiver utilizável, sem bloquear a UI e sem prejudicar a meta de inicialização. Usa `CancellationToken` e timeout.
- Notifica só quando houver versão nova. O usuário escolhe atualizar agora ou depois.
- **Falha de atualização nunca impede a abertura do app**: sem internet, GitHub fora do ar, resposta inválida, download interrompido, disco cheio, pacote corrompido, versão menor que a instalada ou rate limit da API.
- Fluxo: avisar → usuário aceita → baixar → verificar integridade (documentar exatamente o que o Velopack garante, sem inventar garantias) → **backup do banco** → aplicar → reiniciar.
- O atualizador **nunca** modifica, recria ou apaga o banco. A migração de esquema roda na inicialização normal do app, com backup, verificação e transação. Se falhar: preservar o banco original, registrar o erro e oferecer recuperação. Não continuar a inicialização como se estivesse tudo certo.
- O gancho pós-atualização do Velopack **não** executa migração de banco.
- Fonte de atualização alternativa (pasta local, servidor estático) existe **apenas em builds de desenvolvimento/teste**, controlada por configuração de build ou variável de ambiente. Nunca ativável por usuário final em produção.

**Publicação (regras duras)**
- **Não publique nada sem autorização explícita do usuário**: nada de Release, tag, `vpk upload` ou push de tags.
- Workflows de CI são `workflow_dispatch` (manuais), com parâmetro de canal, e a etapa de publicação exige confirmação explícita. Nunca disparam sozinhos em push ou tag. Permissões mínimas do `GITHUB_TOKEN`.
- Assinatura digital dos executáveis e instaladores deve estar prevista no script de build antes da distribuição pública (ver `docs/assinatura.md`). Ela ajuda a identificar o editor, mas não garante ausência de avisos do SmartScreen.

## Segurança e credenciais

- Tokens, chaves de API, senhas e cookies **nunca** vão para: SQLite, arquivos de configuração, logs, backups, exportações, pacotes de release ou repositório Git.
- **O repositório é público.** Nunca commitar `.env`, bancos, logs, backups, credenciais, certificados ou chaves de assinatura. O `.gitignore` bloqueia esses itens. Antes de qualquer publicação, verificar o working tree e o histórico à procura de segredos.
- Usar o cofre do SO atrás de `ICredentialStore`. Windows: Credential Manager (implementação funcional). Linux e macOS: stubs que lançam `NotSupportedException` com mensagem clara, até serem implementados.
- Base64 **não é** proteção. Nunca usar para esconder segredos.
- Logs não registram tokens, senhas, cookies nem dados privados desnecessários.
- Toda comunicação externa via HTTPS com validação de certificado.
- Dependências novas exigem justificativa (tamanho, manutenção, licença). Prefira a biblioteca padrão do .NET.
- O banco não é criptografado nesta versão (recomendar BitLocker na documentação). SQLCipher pode ser avaliado no futuro.

## Automações

- Padrão: só funcionam com o aplicativo aberto.
- Opcional: modo segundo plano (minimizar para a bandeja, autostart opcional).
- **Sem serviço Windows separado.**
- Nada pesado na thread da UI. Sem polling sem necessidade. Limitar operações simultâneas.
- `HttpClient` reutilizado, com timeout e cancelamento.
- Deve existir proteção contra **publicação duplicada** (idempotência).

## Eficiência de recursos

- Carregar telas sob demanda.
- Paginar tabelas. Nunca carregar todos os produtos ou imagens de uma vez.
- Liberar conexões e recursos quando não forem mais necessários.
- Evitar bibliotecas pesadas e módulos desnecessários.

## Erros do projeto legado que NÃO devem ser reproduzidos

- Paginação incompleta na busca da Shopee.
- Identificação inconsistente de produtos.
- Links de afiliado artificiais.
- Busca apontando para o Mercado Livre em vez da Shopee.
- Esquemas SQLite divergentes e ausência de migrações.
- Exclusão de tabelas (`DROP`).
- Publicações duplicadas.
- Testes insuficientes.
- Base64 tratado como proteção.

## Regras de trabalho

1. **Não apagar, mover, renomear ou editar** arquivos fora do novo projeto sem autorização explícita. A limpeza do legado é feita pelo usuário.
2. **Nunca ler, imprimir ou copiar** `.env`, tokens, cookies, bancos com dados reais ou qualquer segredo. Se encontrar algum, informe apenas o caminho.
3. **Não fazer `git push`, criar tags ou publicar Releases** sem autorização explícita. Commits locais pequenos, um por etapa, com mensagens claras, são permitidos.
4. Uma funcionalidade por vez. Testar cada módulo antes de avançar.
5. Nenhuma alteração estrutural sem analisar dependências.
6. Não remover funcionalidade existente sem autorização.
7. Documentar toda mudança de esquema do banco.
8. **"Pronto" significa testado e medido**, não apenas compilado ou executado sem erro.
9. Consultar a documentação oficial atual (Avalonia, .NET 10, Microsoft.Data.Sqlite, Velopack) em vez de assumir APIs ou versões de memória. Registrar as versões usadas.
10. Em caso de ambiguidade ou conflito com este arquivo, perguntar antes de implementar.
11. Ao relatar testes, separar claramente **o que foi realmente testado** do que ficou sem teste (por exemplo, versões do Windows que não estavam disponíveis).

## Fases do projeto

| Fase | Conteúdo | Estado |
|---|---|---|
| 1 | Auditoria do legado, estrutura do repositório, protótipo técnico e funções do núcleo (banco, backup, exportação/importação, integrações, módulos) | Feita pelo usuário; verificar em `docs/estado-fase1.md` |
| 2 | Velopack: instalador, atualização automática, canais Beta/Stable, scripts de build local, homologação em VM. **Sem publicar nada** | Atual |
| 3 | Assinatura digital e primeira Release pública (somente com autorização do usuário) | Futura |
| 4 | Compatibilidade Linux e macOS | Futura |

O que faltar de funcionalidades, interface ou testes da Fase 1 fica registrado em `docs/estado-fase1.md`. Não avance de fase sem aprovação do usuário. Primeiro um programa funcional e confiável, depois aparência e recursos extras.

## Comandos úteis

Preencher conforme o projeto for criado:

```
dotnet build
dotnet test
dotnet publish src/AfiliadoPro.App -c Release -r win-x64 --self-contained
# empacotamento Velopack: usar os scripts em tools/ (não publicar)
```

## Idioma

Comunicação, documentação e comentários explicativos em **português do Brasil**. Identificadores de código em inglês.
