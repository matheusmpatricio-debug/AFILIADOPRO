# CLAUDE.md — Automação de Afiliados (Instagram + Telegram)

> Contexto permanente do projeto para agentes de código (Claude Code).
> Leia este arquivo inteiro antes de escrever ou alterar código.
> Todas as decisões abaixo foram tomadas pelo dono do projeto; não as
> reabra sem perguntar. Se algo aqui conflitar com um pedido novo dele,
> o pedido novo vence — e atualize este arquivo.

## O que é o projeto

Programa local em **Python** que automatiza um perfil de afiliado
(Instagram profissional + canal no Telegram):

1. Busca produtos em APIs de afiliado, escolhe pelas regras configuradas.
2. Monta a arte do post a partir de um modelo visual configurável.
3. Publica no Instagram (feed, Stories, Reels) e no Telegram, cada canal
   no seu ritmo.
4. Monitora comentários: quem comenta a palavra-chave (ex.: "QUERO")
   recebe curtida + resposta pública + DM privada com o link de afiliado.
5. Tudo é operado por uma página local no navegador. Ninguém digita
   código nem edita arquivo de configuração na mão durante o uso.

O programa roda no PC pessoal do usuário, **não** 24h. Precisa ser
simples o bastante para uma pessoa que não programa usar uma cópia
trocando só as credenciais e configurações dela.

## Princípios inegociáveis

- **Só APIs oficiais.** Nada de automação de navegador, scraping logado
  ou truque que viole termos das plataformas.
- **Credenciais nunca no código nem no Git.** Ficam na pasta `CONFIG/`,
  coladas pelo usuário na página do navegador (campo mascarado).
- **Atualização nunca toca em `CONFIG/` nem `DATABASE/`.** Release nova
  substitui só código.
- **Nunca duplicar post nem resposta.** Estado gravado antes/depois de
  cada ação externa (pendente → publicado/respondido).
- **Respeitar limites das APIs** com desaceleração automática; nunca
  insistir em retry agressivo.
- Interface simples e responsiva vale mais que interface bonita.

## Estrutura de pastas

```
projeto/
  INICIAR_WINDOWS.bat      # launcher Windows (dois cliques)
  iniciar_linux.sh         # launcher Linux
  iniciar_mac.command      # launcher macOS
  src/                     # código-fonte
  CONFIG/                  # credenciais e configurações (criada na 1ª execução)
  DATABASE/                # SQLite (criada na 1ª execução)
  TEMP/                    # fotos baixadas e artes geradas (descartável)
  BACKUPS/                 # backups de CONFIG + DATABASE (manter 15)
  ferramentas/             # utilitários de manutenção (limpeza p/ release etc.)
  CLAUDE.md
```

- `CONFIG/` e `DATABASE/` são criadas na primeira execução se não existirem.
- Rollback manual = release limpa em outra pasta + copiar `CONFIG/` e
  `DATABASE/` para dentro. Nada no código pode quebrar isso (sem caminhos
  absolutos, sem estado fora dessas pastas).

## Inicialização (launchers)

Um arquivo por sistema, para a pessoa só dar dois cliques. Fluxo:

1. Verificar requisitos instalados/atualizados (Python e dependências);
   instalar/atualizar o que faltar (ambiente virtual do projeto).
   **Python ausente nunca é erro final nem tarefa manual do usuário**
   (decisão de 27/12/2026, depois de o launcher parar em "Python nao
   encontrado"): o inicializador instala tudo sozinho, sem exigir
   administrador e sem depender de PATH atualizado na janela aberta.
   - Versão alvo do projeto: **Python 3.12** em `.venv/` próprio.
     Se `.venv` já existe e o Python dele responde e é compatível,
     usar direto (segunda abertura rápida, sem reinstalar nada).
   - Motor de bootstrap: **uv** (Astral). Se `uv` não existir,
     instalar pela fonte oficial, por usuário: Windows via PowerShell
     `irm https://astral.sh/uv/install.ps1 | iex` (ExecutionPolicy
     Bypass só naquele processo) ou `winget install --id=astral-sh.uv
     -e`; Linux/macOS via `curl -LsSf https://astral.sh/uv/install.sh
     | sh`. Depois chamar o `uv` pelo **caminho absoluto**
     (`%USERPROFILE%\.local\bin\uv.exe` ou `~/.local/bin/uv`), nunca
     confiar que o PATH da janela já enxerga a instalação nova.
   - Com uv: `uv python install 3.12`, criar/reparar `.venv` com esse
     Python e instalar as dependências (`uv sync` se houver
     pyproject/lock; senão `uv pip install -r requirements.txt` no
     venv). Só reinstalar dependências quando o arquivo de
     dependências/lock mudar (guardar hash) ou o venv estiver quebrado.
   - Fallbacks, nesta ordem, se o uv falhar: Python do sistema
     compatível (>= 3.10, testando `py -3`, `python` e `python3` e
     ignorando o atalho falso da Microsoft Store); no Windows,
     `winget install --id Python.Python.3.12 -e --silent
     --accept-source-agreements --accept-package-agreements` e, em
     último caso, instalador oficial do python.org silencioso por
     usuário (`InstallAllUsers=0 PrependPath=1 Include_pip=1`),
     relendo o PATH do registro e procurando o executável nos caminhos
     padrão antes de desistir. Linux/macOS: gerenciador do sistema
     (apt/dnf/pacman/brew) só como fallback — pode pedir senha de
     administrador, e a tela deve avisar isso antes.
   - Primeira instalação precisa de internet: avisar em português
     simples ("instalando o Python automaticamente, pode levar alguns
     minutos"), mostrar progresso e gravar log em
     `logs/inicializacao-<data>.log`. Tentar de novo uma vez em falha
     de rede. Só depois de **todas** as tentativas automáticas
     falharem mostrar erro, com a causa, o caminho do log e o link
     manual como último recurso.
   - Funcionar com espaços/acentos no caminho da pasta e em
     x64/ARM; nunca apagar `CONFIG/`, `DATABASE/` ou `BACKUPS/` ao
     reparar venv/Python.
2. Perguntar se deseja verificar atualizações do código (**S** = sim,
   **N** = não).
3. Se sim: verificar nova release no GitHub (`.zip` só com código),
   **conferir o hash SHA-256** publicado junto da release antes de
   extrair; substituir os arquivos de código. `CONFIG/` e `DATABASE/`
   intactos.
4. Fazer backup de `DATABASE/` + `CONFIG/` em `BACKUPS/`, mantendo os
   **15 mais recentes** (apagar os antigos).
5. Iniciar o app e o monitor de comentários; abrir a página no navegador.

## Interface (navegador local)

- Servidor local escutando **só em 127.0.0.1**, **sem login**.
- Tudo pela página: configurações, produtos, relatórios, chaves de API,
  filtros de busca, histórico de respostas a comentários, filas.
- Chaves coladas em campos mascarados; o programa salva em `CONFIG/`.
  Ninguém edita `.env` na mão.
- Cada cadastro de conta/chave tem, na própria tela, o **link da
  plataforma + mini tutorial simplificado** de como criar a chave.
  Preencher qualquer conta é opcional.
- **Sininho de notificações**: erros e eventos específicos aparecem ali,
  não só no terminal.
- **Botão Sair na barra do topo**: mesmo encerramento seguro do
  Ctrl+C (ver seção de encerramento), fechando o processo e a janela
  do terminal por completo. Confirmação rápida antes de encerrar.
- Responsiva (adaptar à resolução da tela). Simples > bonita.
- **Layout e menus**: seguir o `MAPA-INTERFACE.md` (barra fixa no topo
  em largura total, botão Página inicial, menus com dropdown ao passar
  o mouse — Produtos, Cadastro, Configurações, Relatórios, Ajuda —,
  status/sininho/fila à direita). Construir o esqueleto completo de
  telas desde o início, mesmo vazias. Canais de publicação são
  genéricos (hoje Instagram feed/Stories e Telegram; WhatsApp e
  outras redes entram no futuro como canal novo, sem redesenhar).

### Mini editor visual da arte

Editor HTML visual (arrastar/posicionar), sem digitar código de cor nem
posicionar por pixel:

- Foto de exemplo, valor original, valor com desconto, cor de fundo,
  cor das letras, texto com nome do produto.
- **Dois modelos**: Stories (vertical 9:16) e Feed/Telegram (quadrado).
- O modelo salvo gera a arte de cada produto automaticamente.

## Fontes de produtos (APIs de afiliado)

V1 (automáticas):

| Fonte | Observações |
|---|---|
| **Shopee Open API** (GraphQL) | Busca de ofertas, preço, desconto, imagem, comissão estimada, link curto oficial com sub-IDs, relatórios. Acesso solicitado no portal; App ID + Secret podem levar ~2 semanas. |
| **Lomadee Affiliate API** | 300+ marcas (Magalu, KaBuM!, Americanas etc. — lista ativa só no painel da conta). Brands, produtos, cupons, deep link, link curto, pedidos. Limites: 60 req/min geral, produtos 10 req/min, paginação até 100. |
| **Awin Publisher API** | Links rastreados em lote (até 100), feeds de produtos de anunciantes aprovados, transações. Cada anunciante aprova o publisher; alguns exigem CNPJ. |

Fase 2: AliExpress Affiliate API, TikTok Shop Affiliate Creator API.
Amazon Creators API só depois de 10 vendas qualificadas/30 dias.

Sem API pública de afiliado — **somente fila manual** (usuário gera o
link no painel e cola no programa; o programa monta arte/legenda e
publica): Mercado Livre, Magalu direto, LTK, SHEIN. Nunca automatizar
a geração de link dessas plataformas por meios não oficiais.

Cadastro manual é **colar o link e o sistema puxar o resto**: resolver
o link colado e extrair título, foto, preço atual, preço
original/desconto e loja dos metadados públicos da página do produto,
montando prévia de arte/legenda para o usuário só conferir (campos
preenchidos e editáveis). Manter o link de afiliado original intacto.
Só metadados públicos, sem login nem scraping logado; se a extração
falhar, abrir os campos para completar à mão sem perder o link.

Conversão de link comum em link próprio só é permitida pela API
oficial da fonte configurada (ex.: Shopee, Lomadee ou Awin, quando a
loja/produto for elegível): resolver o link, identificar loja/produto
e gerar um novo link rastreado da conta do usuário, mostrando o link
resultante para conferência. Se o link colado já for de afiliado do
usuário, mantê-lo intacto e não embrulhar de novo. Em plataformas sem
API pública de afiliado (Mercado Livre, Magalu direto, LTK, SHEIN),
**não prometer conversão**: avisar que é preciso colar o link de
afiliado gerado no painel; publicar com link comum só após confirmação
explícita de que ele não pagará comissão. Nunca alterar parâmetros de
link de terceiro por conta própria para simular conversão.

### Regras de escolha de produto (tudo configurável na interface)

- Lojas onde buscar: selecionáveis, ou todas as configuradas.
- Nicho/palavra-chave: opcionais, não obrigatórios.
- Modo automático: considerar nota e confiabilidade do vendedor, além
  de desconto, comissão e preço.
- **Cotas por faixa de preço**, ex.: por dia, 5 itens até R$ 100 e
  1 item entre R$ 100 e R$ 5.000.
- Deduplicar o mesmo produto vindo de buscas/lojas diferentes.
- **Mesmo produto em lojas diferentes = um cooldown só.**
- **Sempre revalidar preço e estoque imediatamente antes de publicar**,
  em todos os canais. Se mudou/saiu de estoque, não posta (e registra).

## Banco de dados

SQLite local em `DATABASE/`, **modo WAL + transações** sempre.

Tabelas mínimas (expandir conforme necessário):

- `products`: identidade por fonte + ID externo (dedup), título, loja,
  primeira/última vez visto, último preço.
- `publications`: produto, canal (`feed`/`stories`/`telegram`/`reels`),
  data/hora, ID retornado pela API, preço na postagem,
  estado (`pendente`/`publicado`/`falhou`).
- `posts`: posts/Reels do Instagram monitorados (ID, permalink,
  produto vinculado ou tipo de destino — `produto`/`telegram` —,
  palavra-chave, texto/link que a DM deve enviar, data de publicação,
  última verificação, último comentário visto).
- `comments`: comentários vistos e estado da resposta
  (curtido/respondido/DM enviada, datas) — nunca responder duas vezes.
- `notifications`: itens do sininho.
- `queue_state`: fila de verificação persistida entre execuções.

### Cooldown de repetição (por canal, configurável)

- Padrões: **feed 90 dias, Stories 30 dias, Telegram 15 dias**
  (Reels segue o feed salvo configuração contrária).
- Histórico é **por canal**: postar no Telegram não bloqueia o feed.
- **Exceção**: repetir antes do prazo só se o preço atual estiver pelo
  menos **30% abaixo** do preço da última postagem naquele canal
  (percentual configurável).
- Cada canal tem ritmo/agenda próprios e puxa da mesma base de produtos.

### Retenção

- Posts e comentários guardados por **5 anos** para relatórios
  (média de comentários por post, produtos com mais engajamento etc.).
  Isso é leve em SQLite; não otimizar apagando histórico.
- `TEMP/`: fotos mantidas por **15 dias ou até 1 GB**, o que vier
  primeiro; ao atingir 1 GB, apagar as mais antigas até ~900 MB.

## Publicação

### Instagram (API oficial da Meta)

- Conta profissional; app Meta **só para a própria conta**
  (Standard Access — sem App Review; isso já funcionou para responder
  comentário + curtir + DM). Publicar o app em modo Live é só
  configurações básicas.
- Fluxo: criar container com mídia em **URL pública HTTPS** → aguardar
  processamento → publicar. Carrossel conta como 1 post.
- **Limite de posts via API**: a documentação da Meta é contraditória
  (50 vs 100 posts/24h móveis). **Nunca fixar o número no código**:
  consultar o endpoint `content_publishing_limit` e obedecer.
  Containers: até 400/24h, expiram em 24h.
- Stories via API **não** têm sticker de link nem marcação de produto:
  link vai na bio/legenda e na DM do "QUERO".
- Reels: container `media_type=REELS`, MP4/MOV H.264/HEVC, AAC,
  23–60 fps, 9:16 recomendado, 3 s–15 min, até 300 MB;
  `cover_url` e `share_to_feed` opcionais; aguardar `FINISHED`.

### Reel manual (página própria na interface)

Reel não nasce de busca automática de produto: o usuário fornece o
vídeo. Página **Cadastro → Reel manual (enviar vídeo)**:

1. Arrastar/selecionar o vídeo, com prévia e validação de formato,
   duração, tamanho e proporção antes de aceitar; capa (frame ou
   imagem), legenda a partir de texto padrão editável, opção
   `share_to_feed` e publicar agora ou agendar.
2. Escolher o destino da palavra-chave:
   - **Com produto**: colar o link do produto. O programa identifica
     a loja, puxa os metadados e, quando a fonte oficial permitir,
     converte para o link de afiliado do usuário (ver regra de
     conversão acima); se já for link dele, mantém intacto; se a
     plataforma não tiver API, pede o link de afiliado gerado no
     painel. Mostrar produto, preço e link final para conferência
     antes de publicar.
   - **Sem produto**: a DM envia o **link público do canal do
     Telegram** configurado (palavra-chave própria configurável,
     ex.: "CANAL", ou a mesma "QUERO").
3. Publicar pela API (conta no limite de posts via API), gravando
   estado pendente→publicado para nunca duplicar em caso de falha ou
   fechamento no meio; falha de processamento pode ser tentada de
   novo sem republicar o que já saiu.
4. Ao confirmar a publicação, gravar ID/permalink e **entrar
   automaticamente no monitor de comentários**, na mesma fila FIFO
   dos posts de feed, com produto/destino, palavra-chave e link da DM
   salvos (snapshot). Reel com produto conta como publicação do canal
   `reels` para cooldown/histórico, sem bloquear feed/Stories/Telegram.
5. Vídeo aguardando publicação fica em `TEMP/` (fora de backup e do
   Git); depois de publicado, retenção configurável e limpeza pela
   mesma regra de TEMP.
6. Também permitir vincular um Reel **já publicado manualmente**:
   colar o permalink, localizar a mídia na própria conta e associar
   produto ou destino Telegram para entrar no monitoramento sem
   republicar nada.
- **Token de longa duração dura 60 dias.** A partir do **dia 45**,
  tentar renovar automaticamente pela API: sucesso = só aviso no
  sininho; falha = notificar a partir de **10 dias restantes**.
  Na tela da chave Meta: link direto para o Meta Developers + caminho
  passo a passo para gerar uma nova chave.

### Mídia pública temporária (Instagram)

- Sem comprar domínio: **Cloudinary (plano gratuito)** como URL pública
  temporária do JPEG/vídeo. Subir, passar a URL para a Meta, manter
  até a publicação confirmar (ou até 24 h) e apagar; limpeza diária.
- Não usar Imgur (termos proíbem uso como CDN/publicidade).

### Telegram (Bot API)

- Bot via BotFather, admin do canal com permissão de postar.
- **Upload direto do arquivo** (multipart), sem link público.
  Foto até 10 MB, legenda até 1.024 caracteres, botão "Ver oferta"
  com o link de afiliado.
- Limites: ~1 msg/s por chat, 20/min em grupo, ~30/s broadcast;
  sem teto diário. Respeitar erro 429 + `retry_after`.

### Ritmo e atrasos (PC não fica ligado 24h)

- **Feed**: horários fixos configuráveis (ex.: 09/11/12/15/18/20h).
  Post atrasado publica ao abrir o programa, com **intervalo de
  10 min entre atrasadas**, respeitando os horários futuros
  (abriu às 19h: posta as atrasadas de 10 em 10 min; a das 20h sai às 20h).
- **Stories**: mesma lógica, mais postagens por dia.
- **Telegram**: sem horário fixo; fluxo contínuo com intervalo
  configurável de **2 a 5 min** entre produtos.
- **Fila de aprovação**: opção nas configurações — 100% automático ou
  enviar para aprovação do usuário antes de publicar.

### Textos

- Texto padrão configurável: por rede social, um geral, ou específico
  do produto; **várias opções por produto/plataforma** para variar.
- Incluir aviso de afiliado nos modelos padrão.

## Monitor de comentários

- **Polling**, não webhook (programa local não tem URL pública).
  Poucos minutos de atraso são aceitáveis; o app muitas vezes só roda
  à noite.
- Consultar **só comentários ainda não respondidos**; comentários
  antigos ou já respondidos não são reconferidos.
- Ação ao detectar a palavra-chave do post/Reel: curtir + responder
  publicamente + **DM privada com o link salvo daquele post**
  (produto ou canal do Telegram; private reply pelo ID do comentário).
- **Regra dura da Meta**: 1 DM por comentário, enviada até **7 dias
  após o comentário** (o prazo conta do comentário, não do post).
  Depois, só continua se a pessoa responder (janela de 24 h).
  Limite: 750 private replies/hora por conta em posts/Reels.
- Histórico de respostas visível na interface.

### Fila de verificação de posts

- Monitorar cada post por no mínimo 120 dias; **parar após 3 anos**.
- Frequência por idade do post: **< 7 dias a cada 10 min**; espaçando
  conforme envelhece; **> 90 dias 1×/dia**; **> 120 dias dia sim,
  dia não** (nunca 1×/semana: perderia a janela de 7 dias da DM).
- **FIFO estrita**: post só entra na fila se não estiver nela; ninguém
  passa na frente de quem já espera, mesmo com frequência maior.
- Uma verificação por vez, ritmada; **limite de requisições por
  segundo configurável** (teto cogitado: 10/s).
- **Limite geral da Meta (BUC)**: chamadas/24h = **4.800 × impressões**
  da conta (impressão = cada exibição de conteúdo, qualquer superfície,
  pessoas repetidas contam). Conta maior = limite maior.
  Ler os headers de uso de cada resposta e **desacelerar
  automaticamente** perto do limite (pausar verificações de posts
  antigos antes de comprometer respostas e postagens); recuar em
  erro de throttle respeitando o tempo indicado.
- **Relatório de filas** na interface: tamanho, ritmo, tempo estimado
  para esvaziar, verificações/dia.
- Stories não entram na fila longa (vivem 1 dia).

## Encerramento seguro

- Clicar no X do CMD/terminal **não** fecha de qualquer jeito:
  interceptar o fechamento (Windows: handler de console; Linux/Mac:
  SIGINT/SIGTERM) e encerrar graciosamente — parar de aceitar tarefas
  novas, terminar a postagem em andamento ou marcá-la pendente,
  fechar o banco, só então sair.
- A fila de verificação roda no máximo **~5 minutos** após o pedido de
  fechar, com logs visíveis ("verificando comentários..."); depois
  **salva a fila pendente** e encerra.
- A proteção real contra corrupção é WAL + transações + estado
  pendente→publicado, não travar a janela. Não tentar impedir
  Gerenciador de Tarefas/queda de energia; o programa deve se
  recuperar sozinho na próxima abertura (conferir pendentes sem
  duplicar post nem resposta).

## Relatórios

- Publicações: o que foi postado, onde, quando, a que preço.
- Engajamento: média de comentários por post, produtos que mais
  geraram comentários/engajamento (base: retenção de 5 anos).
- Filas: ver acima.
- Cliques/vendas/comissão por fonte quando as APIs entregarem.

## Convenções de código

- Python, baixa manutenção no longo prazo acima de esperteza.
- Dependências mínimas e estáveis; tudo instalável pelo launcher.
- Sem caminhos absolutos; tudo relativo à pasta do projeto.
- Logs legíveis no terminal + eventos importantes no sininho.
- Erros de API: registrar, notificar no sininho quando relevante,
  nunca derrubar o programa inteiro por uma fonte fora do ar.
- Testes para regras críticas: cooldown/exceção de 30%, fila FIFO,
  agendamento de atrasadas, deduplicação, não responder duas vezes.

## Fora de escopo (não fazer sem pedido explícito)

- Atender contas de terceiros com o mesmo app Meta (dispararia
  App Review + verificação de empresa).
- Automatizar geração de link de Mercado Livre/LTK/SHEIN/Magalu direto.
- Servidor público/webhook para comentários.
- Login na interface local.

## Ferramentas de manutenção (`ferramentas/`)

Utilitários fora do programa principal, um arquivo por sistema
(`.bat` Windows, `.sh` Linux, `.command` macOS), mesmo o desenvolvimento
sendo no Windows:

- **Limpeza para build/release**: remover tudo que é exclusivo do usuário
  e não deve ir para o GitHub nem para a release — conteúdo de `DATABASE/`,
  `CONFIG/` (credenciais!), `TEMP/`, `BACKUPS/`, caches e arquivos
  temporários. Manter a estrutura de pastas vazia (com `.gitkeep` se
  necessário). Pedir confirmação antes de apagar e mostrar o que será
  removido. Nunca apagar código-fonte.
- `.gitignore` deve cobrir essas pastas desde o primeiro commit; a
  ferramenta de limpeza é a segunda trava antes de montar uma release.
- Antes de publicar uma release: rodar a limpeza, conferir que nenhum
  arquivo de credencial/banco entrou no zip e gerar o SHA-256.

## Resistência do banco a desligamento inesperado

O banco precisa sobreviver a queda de energia, fechamento forçado e
travamento sem corromper e sem duplicar ações:

- SQLite em **WAL** com `synchronous=NORMAL` (ou `FULL` se o desempenho
  permitir), transações em toda escrita relevante e checkpoint do WAL
  no encerramento gracioso.
- **Nunca** escrever no banco fora de transação; nunca manter transação
  aberta durante chamada de rede.
- Estado antes/depois de cada ação externa (pendente → concluído), na
  mesma transação do registro local.
- Na abertura: `PRAGMA integrity_check` rápido; se falhar, avisar no
  sininho/terminal e oferecer restaurar o backup mais recente — nunca
  apagar o banco danificado automaticamente.
- Migrações de schema versionadas, transacionais e com backup
  automático antes de migrar.
- Backup na inicialização (rotação de 15) como última linha de defesa.

## Migração para uma instalação nova (se o código parar de funcionar)

Procedimento documentado para o usuário (e na interface, se possível):

1. Baixar uma release limpa e extrair em uma pasta nova.
2. Da instalação antiga, copiar as pastas **`CONFIG/`** e
   **`DATABASE/`** inteiras para a pasta nova, substituindo as vazias.
   (Opcional: `BACKUPS/` para manter o histórico de backups.)
3. Não copiar `TEMP/` nem o código antigo.
4. Iniciar pelo launcher do sistema: ele verifica requisitos, faz
   backup do que foi migrado e sobe o programa com os dados antigos.
5. Conferir na interface: credenciais presentes (mascaradas), histórico
   de publicações e comentários visível, filas retomadas.
6. Se a versão nova tiver migração de banco, ela roda na primeira
   abertura, com backup automático antes; se algo falhar, voltar é
   repetir o processo com a release anterior e o backup.

## Git: arquivos pessoais fora do repositório (crítico)

O dono usa a versão beta em uso real para testar antes de publicar
releases, então a pasta de trabalho contém credenciais reais e banco
com dados reais. Vazamento disso é inaceitável.

- `.gitignore` na raiz desde o primeiro commit, cobrindo no mínimo:
  `CONFIG/`, `DATABASE/`, `TEMP/`, `BACKUPS/`, `*.db`, `*.db-wal`,
  `*.db-shm`, `*.sqlite*`, `.env`, `*.env`, `credentials*.json`,
  `token*.json`, `*.key`, `*.pem`, além de caches do Python e do sistema.
- Nunca forçar inclusão (`git add -f`) de nada dessas pastas.
- Antes de qualquer commit/push/release, conferir `git status` e o
  conteúdo do zip: nenhum arquivo de credencial ou banco pode entrar.
- Se uma credencial vazar algum dia: revogar/gerar nova imediatamente
  na plataforma — apagar do histórico não basta.

## Build x Release: ida e volta dos dados do usuário

O dono mantém duas instalações: **build** (onde edita/testa) e
**release** (uso diário real). Ele precisa copiar os arquivos de
usuário (`CONFIG/` + `DATABASE/`) da release para a build, testar, e
depois voltar os arquivos atualizados para a release sem corromper —
inclusive se a versão nova tiver adicionado coluna/tabela no banco:
a versão antiga deve simplesmente ignorar o que não conhece.

Regras para isso funcionar:

- **Migrações só aditivas**: nova coluna sempre anulável ou com valor
  padrão; nova tabela é ignorada pelo código antigo. Nunca renomear,
  apagar ou mudar o significado de coluna/tabela existente. Se um dia
  for inevitável, é mudança incompatível e exige aviso explícito.
- Código antigo ignora colunas/tabelas desconhecidas (consultas nomeiam
  as colunas que usam; nunca `SELECT *` assumindo posição).
- `schema_version` gravada no banco; código mais novo migra ao abrir
  (com backup antes); código mais antigo **não** tenta "desmigrar" —
  só ignora o que é novo e continua funcionando.
- Configuração: chaves desconhecidas em `CONFIG/` são preservadas ao
  salvar (nunca apagar o que a versão atual não entende).
- Ferramentas em `ferramentas/` para copiar dados do usuário
  release → build e build → release (.bat/.sh/.command), com
  confirmação, backup automático do destino antes de sobrescrever e
  aviso para fechar o programa antes de copiar (nunca copiar banco
  com o programa aberto).
