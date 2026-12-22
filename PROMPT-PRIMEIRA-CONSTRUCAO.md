# Prompt para a primeira construção (colar no Claude Code)

Leia o CLAUDE.md inteiro antes de começar. Ele é a especificação
completa e permanente do projeto; todas as decisões nele já foram
tomadas. Se algo parecer faltar, pergunte antes de inventar.

Quero a **primeira construção**: a base funcionando de ponta a ponta
em modo seguro, para depois eu ir fazendo os ajustes finos com você.
Não tente entregar o projeto inteiro de uma vez. Construa nesta ordem,
testando cada etapa antes de passar para a próxima:

## Etapa 1 — Esqueleto e inicialização
- Estrutura de pastas do CLAUDE.md (src/, CONFIG/, DATABASE/, TEMP/,
  BACKUPS/), com CONFIG/ e DATABASE/ criadas na primeira execução.
- Launchers INICIAR_WINDOWS.bat, iniciar_linux.sh e
  iniciar_mac.command com o fluxo completo: verificar/instalar
  requisitos, perguntar S/N sobre atualização, backup com rotação de
  15, iniciar o app e abrir o navegador. A atualização via GitHub pode
  ficar como função pronta mas desligada até eu ter o repositório.
- Banco SQLite em modo WAL com as tabelas do CLAUDE.md e migrações
  simples versionadas.

## Etapa 2 — Interface local
- Servidor só em 127.0.0.1, sem login, páginas responsivas e simples:
  painel inicial, configurações (chaves mascaradas + mini tutoriais com
  link de cada plataforma), regras de escolha, ritmos por canal,
  textos padrão, sininho de notificações.
- Tudo que for configuração salva em CONFIG/ pelo programa; nada de
  editar arquivo na mão.

## Etapa 3 — Produtos sem publicar nada
- Fila manual de produtos (colar link de qualquer loja) funcionando
  primeiro, porque não depende de aprovação de API.
- Conectores Shopee, Lomadee e Awin atrás de uma interface comum,
  ativados só quando as credenciais existirem em CONFIG/.
- Regras de escolha, cotas por faixa de preço, deduplicação e
  cooldown por canal com a exceção de 30%, com testes automatizados
  dessas regras.

## Etapa 4 — Arte e publicação em modo de teste
- Mini editor visual da arte (modelos Stories vertical e
  Feed/Telegram quadrado) e geração da imagem a partir do modelo.
- Publicação no Telegram (upload direto, botão "Ver oferta") e no
  Instagram via Cloudinary temporário, sempre com revalidação de
  preço/estoque antes, estado pendente→publicado e consulta ao
  content_publishing_limit.
- Comece com a fila de aprovação ligada: nada publica sem eu aprovar
  na interface. O modo 100% automático é uma opção de configuração.

## Etapa 5 — Agendamento e monitor de comentários
- Horários do feed/Stories com a lógica de atrasadas (intervalo de
  10 min, respeitando horários futuros) e fluxo contínuo do Telegram
  com intervalo configurável de 2 a 5 min.
- Monitor de comentários por polling com a fila FIFO de verificação
  por idade do post, limite de requisições por segundo configurável,
  leitura dos headers de uso da Meta com desaceleração automática e
  relatório de filas na interface.
- Resposta completa ao "QUERO": curtir + resposta pública + DM com
  link, respeitando 1 DM por comentário e a janela de 7 dias.
- Renovação automática do token Meta a partir do dia 45, com avisos
  no sininho conforme o CLAUDE.md.

## Etapa 6 — Encerramento seguro e relatórios
- Interceptar o fechamento do terminal, encerramento gracioso com a
  fila rodando no máximo ~5 minutos, salvando o estado e saindo.
- Relatórios de publicações, engajamento e filas.

## Regras de trabalho
- Ao fim de cada etapa, me mostre como testar manualmente e o que
  foi testado automaticamente. Não avance com etapa quebrada.
- Nenhuma credencial real no código, nos testes ou no Git.
- Se uma API externa não estiver acessível para testar, crie um modo
  simulado (mock) claramente identificado, nunca publique de verdade
  sem eu pedir.
- Atualize o CLAUDE.md se alguma decisão mudar durante a construção.

## Acréscimos pedidos depois
- O arquivo de contexto é o CLAUDE.md (não AGENTS.md).
- Criar a pasta ferramentas/ com utilitários .bat/.sh/.command de
  limpeza para build/release (remove DATABASE/, CONFIG/, TEMP/,
  BACKUPS/ e caches, com confirmação), conforme o CLAUDE.md.
- Banco resistente a desligamento inesperado: WAL, transações,
  integrity_check na abertura e recuperação a partir de backup,
  conforme o CLAUDE.md.
- Documentar no projeto (README) o procedimento de migração para uma
  instalação nova copiando CONFIG/ e DATABASE/, conforme o CLAUDE.md.
- Criar o .gitignore completo já no primeiro commit (CONFIG/, DATABASE/,
  TEMP/, BACKUPS/, *.db*, .env, chaves/tokens), conforme o CLAUDE.md.
  O dono testa com a versão beta em uso real, com credenciais de verdade:
  nada pessoal pode vazar para o GitHub.
- Compatibilidade build x release: migrações só aditivas (coluna nova
  anulável/com padrão, tabela nova ignorada pelo código antigo), nunca
  renomear/apagar/mudar significado; schema_version no banco; config
  preserva chaves desconhecidas. Criar ferramentas de cópia dos dados
  do usuário release<->build com backup do destino e aviso para fechar
  o programa antes, conforme o CLAUDE.md.
